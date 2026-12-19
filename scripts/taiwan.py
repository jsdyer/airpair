"""Add a dated three-day Taiwan comparison to Air Pair. Only safe fields leave this process."""
import csv
import io
import json
import math
import os
import re
import time
from datetime import datetime, timedelta, timezone
from http.client import HTTPException
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import quote, urlencode
from urllib.request import build_opener, HTTPRedirectHandler, Request

WEB = Path(__file__).resolve().parents[1] / 'web'
KEY = 'MOENV_API_KEY'
API = 'https://data.moenv.gov.tw/api/v2/aqx_p_488'
TW = timezone(timedelta(hours=8))
UTC = timezone.utc
HOUR = timedelta(hours=1)
# Lookup by name, verify county, preserve numeric SiteId. Never forward arbitrary response text.
STATIONS = {
    'taipei': ('中山', '臺北市', 'Zhongshan · Taipei'),
    'hualien': ('花蓮', '花蓮縣', 'Hualien · Hualien County'),
    'kaohsiung': ('左營', '高雄市', 'Zuoying · Kaohsiung'),
}


class Issue(Exception):
    """Fixed status codes and local reason strings. Never include a URL or server message."""

    def __init__(self, status, reason):
        self.status, self.reason = status, reason


def require(ok, reason):
    if not ok:
        raise Issue('invalid', reason)


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def unpack(raw):
    """Accept table-only JSON editions and the documented records envelope."""
    if raw.decode('utf-8-sig').lstrip().lower().startswith(('sitename,', '"sitename",')):
        return list(csv.DictReader(io.StringIO(raw.decode('utf-8-sig')), strict=True))
    try:
        data = json.loads(raw)
    except ValueError:
        raise Issue('invalid', 'Expected a tabular response') from None
    if isinstance(data, list):
        return data
    if isinstance(data, dict):
        for wrapper in ('records', 'data', 'result'):
            records = data.get(wrapper)
            if isinstance(records, dict):
                records = records.get('records')
            if isinstance(records, list):
                return records
    # Service errors may be delivered with HTTP 200. Only local strings reach stdout.
    message = str(data).lower()
    if re.search(r'(quota|rate limit|超過.*次數|流量)', message):
        raise Issue('quota', 'Rate limit')
    if re.search(r'(unauthorized|forbidden|invalid.*key|key.*(invalid|錯誤|無效)|金鑰|未授權|認證失敗)', message):
        raise Issue('rejected', 'Access refused')
    if re.search(r'filter|sort|欄位|參數|篩選|排序|格式', message):
        raise Issue('invalid', 'Query parameter error')
    if re.search(r'ip address|來源|防火牆|地區|境外', message):
        raise Issue('invalid', 'Provider access policy')
    if re.search(r'查無|找不到|no data|無資料', message):
        raise Issue('invalid', 'No station results')
    if re.search(r'服務|系統|維護|異常|internal|maintenance', message):
        raise Issue('upstream', 'Service error envelope')
    raise Issue('invalid', 'Unrecognized response structure')


def download(name, key, *, fallback=False):
    # MOENV examples use literal filter delimiters and %20 for spaces.
    params = dict(format='csv' if fallback else 'json', offset=0, limit=192,
                  api_key=key, filters=f'SiteName,EQ,{name}')
    if not fallback:
        params['sort'] = 'DataCreationDate desc'
    query = urlencode(params, quote_via=quote, safe=',')
    request = Request(API + '?' + query, headers={'Accept': 'text/csv' if fallback else 'application/json',
                      'User-Agent': 'AirPair/1.0 (+https://coolcode.ca/airpair/)'})
    opener = build_opener(NoRedirect())
    for delay in (0, 4, 12):
        if delay:
            time.sleep(delay)
        try:
            with opener.open(request, timeout=35) as response:
                require(response.status == 200, 'Unexpected response status')
                raw = response.read(1_000_001)
                require(len(raw) <= 1_000_000, 'Oversized response')
                try:
                    return unpack(raw)
                except Issue as exc:
                    if exc.status != 'invalid' or fallback:
                        raise
                    print('Taiwan comparison:', exc.reason, 'Trying the unsorted CSV export')
                    return download(name, key, fallback=True)
        except HTTPError as exc:
            if exc.code in (401, 403):
                raise Issue('rejected', 'Access refused') from None
            if exc.code == 429:
                raise Issue('quota', 'Rate limit') from None
            if exc.code < 500:
                raise Issue('invalid', 'Unexpected request or redirect') from None
        except (OSError, HTTPException):
            pass
    raise Issue('upstream', 'Service unavailable')


def stamp(moment):
    return moment.isoformat(timespec='seconds').replace('+00:00', 'Z')


def concentration(raw):
    if raw is None or isinstance(raw, bool):
        return None
    try:
        value = float(raw)
    except (ValueError, TypeError):
        return None
    return value if math.isfinite(value) and 0 <= value <= 2000 else None


def readings(slug, records, start):
    name, county, label = STATIONS[slug]
    require(0 < len(records) <= 192, 'Unexpected station row count')
    site_ids, samples = set(), {}
    for record in records:
        row = {field.lower(): value for field, value in record.items()}
        require(row.get('sitename') == name and str(row.get('county')).replace('台', '臺') == county,
                'Unexpected station or county')
        code = str(row.get('siteid'))
        require(re.fullmatch(r'[0-9]{1,6}', code), 'Unexpected station identifier')
        site_ids.add(code)
        require('pm2.5' in row, 'Missing hourly PM2.5 field')
        dt = str(row.get('datacreationdate')).replace('/', '-')
        require(re.fullmatch(r'\d{4}-\d\d-\d\d[ T]\d\d:00(:00)?', dt),
                'Unexpected Taiwan hour label')
        hour = datetime.fromisoformat(dt).replace(tzinfo=TW).astimezone(UTC)
        reading = concentration(row['pm2.5'])
        # Conflicting duplicates stay missing even if a third row repeats one reading.
        samples[hour] = reading if samples.get(hour, reading) == reading else None
    require(len(site_ids) == 1, 'Ambiguous station identifier')
    return dict(id=slug, name=label, local=name, stationId=site_ids.pop(),
                values=[samples.get(start + i * HOUR) for i in range(72)])


def compare(pairs, key, now):
    if not key.strip():
        raise Issue('missing', 'Missing API key')
    if not re.fullmatch(r'[!-~]{8,256}', key):
        raise Issue('rejected', 'Unexpected API key format')
    langley = pairs['stations']['langley']
    week = langley['windows'][0]
    raw = week['monitor']['PM25_T640']
    require(langley['stationId'] == 'E209178' and langley['offset'] == -8
            and pairs['unit'] == 'µg/m³' and len(raw) == 168, 'Unexpected BC series')
    end = datetime.fromisoformat(week['endUtcExclusive'])
    require(end.utcoffset() == timedelta() and not any((end.hour, end.minute, end.second, end.microsecond))
            and end - datetime.fromisoformat(week['startUtc']) == timedelta(days=7), 'Unexpected BC hours')
    require(0 <= (now - end).total_seconds() < 48 * 3600, 'BC window is out of date')
    start = end - 72 * HOUR
    bc = [concentration(value) for value in raw[-72:]]
    sites = []
    for slug, (name, _, _) in STATIONS.items():
        site = readings(slug, download(name, key), start)
        site['matched'] = sum(a is not None and b is not None for a, b in zip(bc, site['values'], strict=True))
        sites.append(site)
    require(len({s['stationId'] for s in sites}) == len(sites), 'Duplicate station identifier')
    total = sum(s['matched'] for s in sites)
    require(any(s['matched'] >= 18 for s in sites), 'No usable overlap in the last three UTC days')
    return dict(checkedAt=stamp(now), bcRetrievedAt=pairs['asOf'], startUtc=stamp(start),
                endUtcExclusive=stamp(end), unit='µg/m³', matchedStationHours=total,
                langley=dict(stationId='E209178', instrument='PM25_T640', values=bc), stations=sites,
                source=dict(taiwan='Ministry of Environment, Taiwan · Air quality index (AQI)(historical data) · AQX_P_488',
                            taiwanUrl='https://data.moenv.gov.tw/en/dataset/detail/AQX_P_488',
                            taiwanLicence='https://data.gov.tw/en/license',
                            bc='Metro Vancouver · Province of British Columbia · Langley Central',
                            bcUrl='https://www.env.gov.bc.ca/epd/bcairquality/data/station.html?id=E209178',
                            bcLicence='https://www2.gov.bc.ca/gov/content/data/open-data/open-government-licence-bc'))


def save(path, data):
    temp = path.with_suffix('.tmp')
    temp.write_text(json.dumps(data, ensure_ascii=False, allow_nan=False, indent=2) + '\n', encoding='utf8')
    temp.replace(path)


def refresh(web, key, now):
    status_file = web / 'api-health.json'
    output = web / 'data/taiwan.json'
    previous = json.loads(output.read_text()) if output.exists() else {}
    last = previous.get('checkedAt')
    try:
        data = compare(json.loads((web / 'data/pairs.json').read_text()), key, now)
        if last:
            require(data['endUtcExclusive'] >= previous['endUtcExclusive'], 'Comparison would go backwards')
        require(key not in json.dumps(data, ensure_ascii=False), 'Unexpected reflected credential')
        save(output, data)
        last = stamp(now)
        status = 'ok'
        print('Taiwan comparison matched hours:', data['matchedStationHours'])
    except Issue as issue:
        status = issue.status
        print('Taiwan comparison:', issue.reason)
    except Exception:
        status = 'invalid'
        print('Taiwan comparison: validation or processing failed')
    rows = json.loads(status_file.read_text()) if status_file.exists() else []
    save(status_file, [row for row in rows if row['key'] != KEY] + [
        dict(key=KEY, status=status, checkedAt=stamp(now), lastSuccessAt=last)])
    return status


if __name__ == '__main__':
    raise SystemExit(refresh(WEB, os.getenv(KEY, ''), datetime.now(UTC)) != 'ok')
