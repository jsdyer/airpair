"""Exercise the built starter at a project subpath in Chromium."""
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import json
import os
from datetime import datetime, timezone, timedelta
from urllib.parse import parse_qs, urlsplit
import shutil
import tempfile
import threading
from playwright.sync_api import sync_playwright, expect

ROOT = Path(__file__).resolve().parents[1]


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def aqhi_checks(page, requests):
    """Run at narrow width with fully offline government fixtures."""
    assert requests == []
    page.locator('.aq-links a[href="#aqhi=FEUZB,FCWYG"]').click()
    expect(page.locator('#aq-first')).to_have_value('FEUZB')
    expect(page.locator('#aq-second')).to_have_value('FCWYG')
    assert requests == []
    page.locator('#aq-check').click()
    expect(page.locator('.aq-card')).to_have_count(2)
    assert len(requests) == 4
    expect(page.locator('#aq-status')).to_contain_text('same hour', ignore_case=True)
    expect(page.locator('.aq-chart span')).to_have_count(24)
    page.locator('.aq-card summary').first.click()
    expect(page.locator('.aq-list').first).to_be_visible()
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    page.locator('#aq-second').select_option('FEUZB')
    expect(page.locator('#aq-check')).to_be_disabled()
    expect(page.locator('.aq-card')).to_have_count(0)
    page.locator('#aq-second').select_option('')
    assert page.url.endswith('#aqhi=FEUZB')
    page.evaluate("location.hash='#aqhi=XXXXX'")
    expect(page.locator('#aq-status')).to_contain_text('Unknown')
    expect(page.locator('#aq-check')).to_be_disabled()
    page.locator('#aq-first').select_option('GBEIN')
    assert page.url.endswith('#aqhi=GBEIN')
    assert len(requests) == 4
    page.locator('#aq-check').click()
    expect(page.locator('.aq-card')).to_have_count(1)
    expect(page.locator('#aq-results')).to_contain_text('request failed')
    expect(page.locator('#aq-results')).to_contain_text('Older report')
    expect(page.locator('#aq-results')).not_to_contain_text('Observed AQHI')
    assert len(requests) == 6


def geo_response(route, requests):
    url = urlsplit(route.request.url)
    code = parse_qs(url.query)['location_id'][0]
    requests.append(code)
    assert 'referer' not in route.request.headers
    headers = {'access-control-allow-origin': '*'}
    base = datetime.now(timezone.utc).replace(minute=0,second=0,microsecond=0)

    def stamp(hours):
        return (base+timedelta(hours=hours)).strftime('%Y-%m-%dT%H:%M:%SZ')

    if 'forecasts' in url.path:
        if code == 'GBEIN':
            return route.fulfill(status=503,headers=headers)
        rows = [dict(aqhi_type='AQHI-Forecast',location_id=code,publication_datetime=stamp(-1),
                     forecast_datetime=stamp(i),aqhi=2+i%3) for i in range(1,14)]
    else:
        rows = [dict(aqhi_type='AQHI-Observation',location_id=code,latest=True,
                     observation_datetime=stamp(-4 if code=='GBEIN' else 0),aqhi=2.78)]
    route.fulfill(json={'features':[{'properties':row} for row in rows]},headers=headers)


def airnow_checks(page):
    now = datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
    areas = {'98230':'Bellingham','98225':'Bellingham','98101':'Seattle-Bellevue-Kent Valley'}
    fixture = dict(status='ok',lastSuccessAt=now,checkedAt=now,directoryStatus='ok',
                   sample=dict(checkedAt=now,areas=areas,count=len(areas)))
    page.route('**/data/airnow.json', lambda route: route.fulfill(json=fixture))
    page.get_by_role('link',name='Washington AirNow').click()
    expect(page.locator('#an-area')).to_have_text('Bellingham')
    expect(page.locator('#bc-example')).to_contain_text('µg/m³')
    expect(page.locator('#an-status')).to_contain_text('3 ZIP codes')
    page.locator('#an-neighbours summary').click()
    expect(page.locator('#an-codes')).to_have_text('98225 · 98230')
    requests = []
    page.on('request', lambda req: requests.append(req.url))
    for width in (320,390,1280):
        page.set_viewport_size({'width':width, 'height':880})
        page.locator('#an-zip').fill('98101')
        expect(page.locator('#an-area')).to_have_text(areas['98101'])
        assert page.locator('#an-open').get_attribute('href') == 'https://www.airnow.gov/?city=Seattle-Bellevue-Kent%20Valley&state=WA&country=USA'
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        page.locator('#an-zip').fill('00000')
        expect(page.locator('#an-open')).to_be_hidden()
        page.get_by_role('button',name='Blaine').click()
        expect(page.locator('#an-area')).to_have_text('Bellingham')
    assert not any('98101' in url or '98230' in url or 'airnow.gov' in url for url in requests)
    fixture.update(status='rejected',lastSuccessAt=None)
    page.reload()
    expect(page.locator('#an-status')).to_contain_text('API check failed')
    expect(page.locator('#an-open')).to_be_visible()
    page.route('**/data/airnow.json',lambda route: route.fulfill(status=503))
    page.reload()
    expect(page.locator('#an-area')).to_have_text('Directory unavailable')
    expect(page.locator('#an-zip')).to_be_disabled()
    expect(page.locator('#an-open')).to_be_hidden()


def main():
    screenshots = ROOT / "browser-checks"
    screenshots.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory() as temporary:
        shutil.copytree(ROOT / "dist", Path(temporary) / "example-tool")
        server = ThreadingHTTPServer(("127.0.0.1", 0), partial(QuietHandler, directory=temporary))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            with sync_playwright() as p:
                browser = p.chromium.launch(executable_path=os.environ.get("TEST_CHROMIUM"))
                page = browser.new_page(viewport={"width": 1280, "height": 1000})
                errors = []
                geomet = []
                page.route('https://api.weather.gc.ca/**',lambda route:geo_response(route,geomet))
                page.on("pageerror", lambda error: errors.append(str(error)))
                page.goto(f"http://127.0.0.1:{server.server_port}/example-tool/")
                page.locator("#metrics").get_by_text("Paired hours").wait_for()
                assert page.locator("#reading-rows tr").count() == 168
                page.locator("#station").select_option("lake-major")
                page.locator("#period").select_option("1")
                assert "2023-05-27" in page.locator("#week").inner_text()
                assert "85.4" in page.locator("#peak-reading").inner_text()
                assert "1 hour later" in page.locator("#peak-reading").inner_text()
                assert '85.4' in page.locator('#hour-data').inner_text()
                monitor_hour = int(page.locator('#hour-pick').input_value())
                page.locator('#model-max').click()
                assert int(page.locator('#hour-pick').input_value()) == monitor_hour + 1
                page.locator('#monitor-max').click()
                assert int(page.locator('#hour-pick').input_value()) == monitor_hour
                page.locator('#chart').click(position={'x':43, 'y':60})
                assert page.locator('#hour-pick').input_value()=='0'
                page.locator('#hour-pick').press("ArrowRight")
                page.locator('#show-row').click()
                assert page.locator('#reading-rows tr.inspected').inner_text().startswith('2023-05-27 01:00')
                page.locator('#hourly summary').click()
                page.locator("#cutoff").select_option("25")
                assert "25 µg/m³" in page.locator("#agreement").inner_text()
                assert page.locator("#daily-rows tr").count() == 7
                page.locator("#hourly summary").click()
                assert "AST" in page.locator("#local-heading").inner_text()
                page.locator("#provider").select_option("openweather")
                assert page.locator("#inactive").is_visible() or page.locator("#daily").is_visible()
                assert page.locator("#traces").is_hidden() == page.locator("#inactive").is_visible()
                page.locator("#provider").select_option("cams")
                page.locator("#hourly summary").click()
                page.locator('#broader details summary').click()
                for side,values in [('a','0\n2026-11-01T09:00:00Z,'),('b','10\n2026-11-01T09:00:00Z,5')]:
                    page.locator('#observation-'+side).set_input_files({'name':side+'.csv','mimeType':'text/csv','buffer':('time,value\n2026-11-01T08:00:00Z,'+values).encode()})
                page.locator('#observation-form button').click()
                expect(page.locator('#broader-result')).to_contain_text('1 matched hours')
                assert 'Neither file was uploaded' in page.locator('#broader-status').inner_text()
                with page.expect_download() as event: page.locator('#broader-download').click()
                assert event.value.suggested_filename=='airpair-comparison.json'
                page.screenshot(path=str(screenshots / "desktop.png"), full_page=True)
                page.set_viewport_size({"width": 390, "height": 844})
                assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
                page.screenshot(path=str(screenshots / "mobile.png"), full_page=True)
                aqhi_checks(page, geomet)
                page.locator("#smoke-link").click()
                expect(page.locator('#aqhi')).to_be_hidden()
                expect(page.locator("#sm-date")).to_contain_text("May 30, 2023", timeout=20000)
                expect(page.locator("#sm-peak-time")).to_contain_text("71 µg/m³")
                assert page.locator("#sm-calendar button").count() == 31
                page.locator("#sm-radius").select_option("25")
                page.locator("#sm-calendar button").first.click()
                expect(page.locator("#sm-date")).to_contain_text("May 1, 2023")
                assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
                page.screenshot(path=str(screenshots / "calendar-mobile.png"),full_page=True)
                page.locator("#sm-same").click()
                expect(page.locator("#sm-date")).to_contain_text("May 1, 2024", timeout=20000)
                page.locator("#sm-month").select_option("2")
                assert page.locator("#sm-calendar button").count() == 29
                page.locator("#sm-peak").click()
                page.set_viewport_size({"width":1280,"height":950})
                page.screenshot(path=str(screenshots / "calendar-desktop.png"),full_page=True)
                page.locator("#pairs-link").click()
                expect(page.locator("#comparison-panel")).to_be_visible()
                page.get_by_role("link", name="Taiwan & Langley").click()
                if (ROOT / "dist/data/taiwan.json").exists():
                    expect(page.locator("#tw-heading")).to_contain_text("Zhongshan")
                    assert page.locator("#tw-rows tr").count() == 72
                    page.locator("#tw-site").select_option("kaohsiung")
                    expect(page.locator("#tw-heading")).to_contain_text("Zuoying")
                    assert page.locator("#tw-chart path").count() == 2
                    page.locator("#tw-day").select_option("2")
                    assert page.locator("#tw-rows tr").count() == 24
                    page.locator("#tw-hour").press("Home")
                    expect(page.locator("#utc-time")).to_contain_text("00:00 UTC")
                    expect(page.locator("#tw-time")).to_contain_text("08:00 Taiwan")
                    expect(page.locator("#bc-time")).to_contain_text("16:00 PST")
                    page.screenshot(path=str(screenshots / "taiwan-desktop.png"), full_page=True)
                    page.set_viewport_size({"width": 360, "height": 820})
                    page.locator("details summary").click()
                    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
                    page.screenshot(path=str(screenshots / "taiwan-mobile.png"), full_page=True)
                    # A fresh download can still end early. Use a stable gap
                    # regardless of whether the live stations have caught up.
                    fixture = json.loads((ROOT / "dist/data/taiwan.json").read_text())
                    fixture["langley"]["values"] = [4] * 72
                    for index, station in enumerate(fixture["stations"]):
                        station["matched"] = 55 if index == 0 else 72
                        station["values"] = [0] * station["matched"] + [None] * (72 - station["matched"])
                    fixture["matchedStationHours"] = sum(station["matched"] for station in fixture["stations"])
                    page.route("**/data/taiwan.json", lambda route: route.fulfill(json=fixture))
                    page.reload()
                    expect(page.locator("#tw-coverage")).to_contain_text("The final 17 hours are missing.")
                    expect(page.locator("#tw-count")).to_have_text("55 of 72")
                    page.locator("#tw-day").select_option("0")
                    expect(page.locator("#tw-coverage")).to_be_hidden()
                    page.locator("#tw-day").select_option("2")
                    expect(page.locator("#tw-coverage")).to_contain_text("17 hours")
                    page.locator("#tw-site").select_option("hualien")
                    expect(page.locator("#tw-coverage")).to_be_hidden()
                    page.unroute("**/data/taiwan.json")
                    page.route("**/api-health.json", lambda route: route.fulfill(json=[{
                        "key":"MOENV_API_KEY", "status":"rejected", "checkedAt":"2099-12-19T12:00:00Z"}]))
                    page.reload()
                    expect(page.locator("#status")).to_contain_text("failed")
                    expect(page.locator("#tw-panel")).to_be_visible()
                page.route("**/data/taiwan.json", lambda route: route.fulfill(status=503))
                page.reload()
                expect(page.locator("#status")).to_contain_text("unavailable")
                expect(page.locator("#tw-panel")).to_be_hidden()
                airnow_checks(page)
                assert not errors, errors
                browser.close()
            print("Browser checks passed: AQHI, both stations, hours, provider separation and mobile layout")
        finally:
            server.shutdown()


if __name__ == "__main__":
    main()
