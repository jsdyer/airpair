"""Check one public reporting-area lookup and save the separate WA ZIP directory.

No request URL, response body, observation, forecast or exception text is logged.
"""
import csv
from datetime import datetime, timezone
from http.client import HTTPException
import io
import json
import os
from pathlib import Path
import re
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import HTTPRedirectHandler, Request, build_opener

WEB = Path(__file__).resolve().parents[1] / 'web'
KEY = 'AIRNOW_API_KEY'
API = 'https://www.airnowapi.org/aq/observation/current/ziplatlong/'
DIRECTORY = 'https://files.airnowtech.org/airnow/today/cityzipcodes.csv'
PROBE = '98225'  # Bellingham. Fixed public example, never a visitor selection.
CODES = {'ok', 'missing', 'quota', 'rejected', 'upstream', 'invalid'}


class Issue(Exception):
    pass


def require(ok):
    if not ok:
        raise Issue('invalid')


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def retrieve(url, limit):
    request = Request(url, headers={'User-Agent': 'AirPair/1.0 (+https://coolcode.ca/airpair/airnow/)'})
    try:
        with build_opener(NoRedirect()).open(request, timeout=30) as response:
            require(response.status == 200)
            body = response.read(limit + 1)
            require(0 < len(body) <= limit)
            return body
    except HTTPError as exc:
        if exc.code == 429:
            raise Issue('quota') from None
        if exc.code in (401, 403) and url.startswith(API):
            raise Issue('rejected') from None
        raise Issue('upstream' if exc.code >= 500 or url == DIRECTORY else 'invalid') from None
    except (HTTPException, OSError):
        raise Issue('upstream') from None


def valid_area(name):
    return isinstance(name, str) and re.fullmatch(r"[A-Za-z][A-Za-z0-9 .()&/'-]{0,99}", name)


def directory(raw, prior_size):
    records = csv.reader(io.StringIO(raw.decode('utf-8-sig')), delimiter='|', strict=True)
    require(next(records) == ['City', 'State', 'Zipcode', 'Latitude', 'Longitude'])
    areas = {}
    for row in records:
        if not row:
            continue
        require(len(row) == 5)
        name, state, code, _, _ = row
        if state == 'WA':
            require(re.fullmatch(r'9[89][0-9]{3}', code) and valid_area(name) and code not in areas)
            areas[code] = name
    # Reject incomplete downloads and major changes for review.
    require(max(400, prior_size * .9) <= len(areas) <= 2000 and len(set(areas.values())) >= 30)
    require(PROBE in areas and '98101' in areas and '99201' in areas)
    return dict(sorted(areas.items()))


def verify_probe(raw, expected):
    # Do not return any response fields. The API only verifies a directory entry.
    if not raw.lstrip().startswith(b'['):
        if re.search(rb'quota|rate limit|maximum.*requests|too many requests', raw, re.I):
            raise Issue('quota')
        if re.search(rb'not authenticated|unauthorized|invalid.{0,16}key|forbidden', raw, re.I):
            raise Issue('rejected')
        raise Issue('invalid')
    rows = json.loads(raw)
    require(isinstance(rows, list) and 1 <= len(rows) <= 100)
    require(all(isinstance(row, dict) and valid_area(row.get('reportingAreaName'))
                and row.get('parameterName') and row.get('dateObserved') for row in rows))
    require(any(row['reportingAreaName'].casefold() == expected.casefold() for row in rows))


def outcome(action):
    try:
        return 'ok', action()
    except Issue as exc:
        return (str(exc) if str(exc) in CODES else 'invalid'), None
    except Exception:
        return 'invalid', None


def collect(previous, key, now, get=retrieve):
    stamp = now.astimezone(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
    sample = previous.get('sample')
    last = previous.get('lastSuccessAt')
    if previous:
        require(previous['checkedAt'] < stamp)
    def load():
        areas = directory(get(DIRECTORY, 4_000_000), sample['count'] if sample else 0)
        require(not key or key not in json.dumps(areas))
        return dict(checkedAt=stamp, count=len(areas), areas=areas)
    directory_status, updated = outcome(load)
    sample = updated or sample

    def check():
        if not key:
            raise Issue('missing')
        query = urlencode(dict(format='application/json', zipCode=PROBE, api_key=key))
        verify_probe(get(API + '?' + query, 100_000), sample['areas'][PROBE] if sample else 'Bellingham')
    status, _ = outcome(check)
    return dict(checkedAt=stamp, status=status, lastSuccessAt=stamp if status == 'ok' else last,
                directoryStatus=directory_status, sample=sample)


def save(path, value):
    tmp = path.with_suffix('.tmp')
    tmp.write_text(json.dumps(value, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
    tmp.replace(path)


def refresh(web, key, now, get=retrieve):
    output = web / 'data/airnow.json'
    receipts = web / 'api-health.json'
    previous = json.loads(output.read_bytes()) if output.exists() else {}
    doc = collect(previous, key.strip(), now, get)
    existing = json.loads(receipts.read_bytes()) if receipts.exists() else []
    health = {field: doc[field] for field in ('status', 'checkedAt', 'lastSuccessAt')}
    save(output, doc)
    save(receipts, [row for row in existing if row['key'] != KEY] + [dict(key=KEY, **health)])
    print('AirNow API', doc['status'], '· Directory', doc['directoryStatus'])
    return doc['status'] == doc['directoryStatus'] == 'ok'


if __name__ == '__main__':
    raise SystemExit(not refresh(WEB, os.getenv(KEY, ''), datetime.now(timezone.utc)))
