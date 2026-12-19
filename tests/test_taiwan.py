from contextlib import redirect_stdout
from datetime import datetime
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
from urllib.error import HTTPError

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import taiwan as tw

START = datetime(2026, 12, 16, tzinfo=tw.UTC)
NOW = START + 84 * tw.HOUR
TEST_KEY = 'synthetic-credential'


def fixture(name='中山', key=TEST_KEY):
    idx = [st[0] for st in tw.STATIONS.values()].index(name)
    county = list(tw.STATIONS.values())[idx][1]
    return [dict(siteid=str(10 + idx), sitename=name, county=county,
                 datacreationdate=(START + i * tw.HOUR).astimezone(tw.TW).strftime('%Y-%m-%d %H:%M'),
                 aqi=150, **{'pm2.5': str(i), 'pm2.5_avg': '101', 'untrusted': key}) for i in range(71, -1, -1)]


class TaiwanTest(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.web = Path(d.name)
        self.file = self.web / 'data/taiwan.json'
        self.file.parent.mkdir()
        pairs = json.loads((tw.WEB / 'data/pairs.json').read_text())
        pairs['asOf'] = tw.stamp(NOW)
        w = pairs['stations']['langley']['windows'][0]
        w.update(startUtc=tw.stamp(START - 96 * tw.HOUR), endUtcExclusive=tw.stamp(START + 72 * tw.HOUR),
                 monitor={'PM25_T640': [5.0] * 166 + [None, 0]})
        (self.web / 'data/pairs.json').write_text(json.dumps(pairs))

    def health(self):
        return json.loads((self.web / 'api-health.json').read_text())[0]

    def test_table_formats_and_sanitized_errors(self):
        row = fixture()[0]
        for body in [[row], {'records':[row]}, {'result':{'records':[row]}}]:
            self.assertEqual(tw.unpack(json.dumps(body).encode()), [row])
        self.assertEqual(tw.unpack('SiteName,SiteId\n中山,12\n'.encode('utf-8-sig')),
                         [{'SiteName':'中山','SiteId':'12'}])
        for message, expected in [('Invalid API key', 'rejected'), ('Quota', 'quota'), ('sort', 'invalid')]:
            with self.assertRaises(tw.Issue) as failure:
                tw.unpack(json.dumps({'error':message + TEST_KEY}).encode())
            self.assertEqual(failure.exception.status, expected)
            self.assertNotIn(TEST_KEY, failure.exception.reason)

    def test_utc_alignment_zeroes_and_conflicts(self):
        records = fixture()
        self.assertEqual(records[-1]['datacreationdate'], '2026-12-16 08:00')
        records.append({**records[0], 'pm2.5': 37})
        for i, bad in enumerate(('ND', '3#', '-999', 'NaN', 'inf', True), 1):
            records[i]['pm2.5'] = bad
        series = tw.readings('taipei', records, START)['values']
        self.assertEqual(series[:3], [0, 1, 2])
        self.assertEqual(series[-7:], [None] * 7)

    def test_avoids_wrong_station_and_aqi_fallback(self):
        for edit in ({'county':'wrong'}, {'siteid': '11'}, {'datacreationdate': '2026-12-17 05:45'}):
            with self.assertRaises(tw.Issue):
                rows = fixture()
                rows[0].update(edit)
                tw.readings('taipei', rows, START)
        rows[0] = fixture()[0]
        del rows[0]['pm2.5']
        with self.assertRaises(tw.Issue):
            tw.readings('taipei', rows, START)

    def test_safe_failure_receipt_without_replacing_last_good_data(self):
        out = io.StringIO()
        with redirect_stdout(out):
            with patch.object(tw, 'download', side_effect=fixture):
                self.assertEqual(tw.refresh(self.web, TEST_KEY, NOW), 'ok')
            before = self.file.read_text()
            self.assertEqual(json.loads(before)['matchedStationHours'], 213)
            with patch.object(tw, 'download', side_effect=ValueError(TEST_KEY)):
                self.assertEqual(tw.refresh(self.web, TEST_KEY, NOW + tw.HOUR), 'invalid')
            self.assertEqual(self.health(), dict(key=tw.KEY, status='invalid', checkedAt=tw.stamp(NOW + tw.HOUR),
                                                 lastSuccessAt=tw.stamp(NOW)))
            self.assertEqual(self.file.read_text(), before)
            self.assertNotIn(TEST_KEY, before + out.getvalue() + str(self.health()))

    def test_missing_quota_and_rejection(self):
        self.assertEqual(tw.refresh(self.web, '', NOW), 'missing')
        self.assertIsNone(self.health()['lastSuccessAt'])
        with patch.object(tw, 'build_opener') as opener:
            for code, expected in [(302, 'invalid'), (401,'rejected'), (403,'rejected'), (429,'quota')]:
                opener.return_value.open.side_effect = HTTPError(TEST_KEY, code, TEST_KEY, {}, None)
                self.assertEqual(tw.refresh(self.web, TEST_KEY, NOW), expected)
                self.assertFalse(self.file.exists())

    def test_old_or_unusable_comparison_preserves_absence(self):
        with patch.object(tw, 'download', side_effect=fixture) as get:
            self.assertEqual(tw.refresh(self.web, TEST_KEY, NOW + 48 * tw.HOUR), 'invalid')
            get.assert_not_called()
        with patch.object(tw, 'download', side_effect=lambda name, key: fixture(name)[:5]):
            self.assertEqual(tw.refresh(self.web, TEST_KEY, NOW), 'invalid')
        self.assertFalse(self.file.exists())

    def test_published_edition(self):
        path = tw.WEB / 'data/taiwan.json'
        if not path.exists():
            self.skipTest('Waiting for first validated Taiwan snapshot')
        data = json.loads(path.read_text())
        receipts = json.loads((tw.WEB / 'api-health.json').read_text())
        self.assertEqual(data['checkedAt'], next(r['lastSuccessAt'] for r in receipts if r['key'] == tw.KEY))
        self.assertEqual([s['id'] for s in data['stations']], list(tw.STATIONS))
        self.assertEqual(len(data['langley']['values']), 72)
        self.assertEqual(datetime.fromisoformat(data['endUtcExclusive']) - datetime.fromisoformat(data['startUtc']), tw.HOUR * 72)
        for site in data['stations']:
            self.assertEqual(len(site['values']), 72)
            self.assertEqual(site['matched'], sum(a is not None and b is not None for a,b in
                                                   zip(data['langley']['values'], site['values'])))
        self.assertEqual(data['matchedStationHours'], sum(s['matched'] for s in data['stations']))
