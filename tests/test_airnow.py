from contextlib import redirect_stdout
from datetime import datetime, timedelta, timezone
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.parse import parse_qs, urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'scripts'))
import airnow as an

NOW = datetime(2026, 12, 20, 1, tzinfo=timezone.utc)
CREDENTIAL = 'demo-private'
HEADER = 'City|State|Zipcode|Latitude|Longitude\r\n'
ROWS = ''.join(f'Area {n%40}|WA|{98500+n}|47|-122\r\n' for n in range(500))
EXTRA = 'Bellingham|WA|98225|48|-122\nSeattle|WA|98101|47|-122\nSpokane|WA|99201|47|-117\nAAA|OR|97000|40|-119\n'
SOURCE = (HEADER + ROWS + EXTRA).encode()
REPLY = json.dumps([dict(reportingAreaName='Bellingham', parameterName='PM2.5',
                         dateObserved='2026-12-19', nowcastAQI=22, other=CREDENTIAL)]).encode()


def stub(url, limit):
    return SOURCE if url == an.DIRECTORY else REPLY


class AirNowChecks(unittest.TestCase):
    def test_daily_file_and_probe_are_separate_and_privacy_safe(self):
        urls = []
        def get(url, limit):
            urls.append(url)
            return stub(url, limit)
        with tempfile.TemporaryDirectory() as d:
            web = Path(d)
            (web/'data').mkdir()
            receipts = web/'api-health.json'
            old = dict(key='MOENV_API_KEY', status='ok', checkedAt='2026-12-19T01:00:00Z')
            receipts.write_text(json.dumps([old]))
            with redirect_stdout(io.StringIO()) as out:
                self.assertTrue(an.refresh(web,CREDENTIAL,NOW,get))
            self.assertEqual(len(urls), 2)
            self.assertEqual(urls[0], an.DIRECTORY)
            self.assertTrue(urls[1].startswith(an.API))
            self.assertEqual(parse_qs(urlsplit(urls[1]).query),
                             dict(api_key=[CREDENTIAL], format=['application/json'],zipCode=['98225']))
            data = (web/'data/airnow.json').read_text()
            self.assertEqual(json.loads(data)['sample']['count'],503)
            self.assertNotIn('97000',data)
            self.assertNotIn('nowcastAQI',data)
            self.assertNotIn(CREDENTIAL, out.getvalue()+data+receipts.read_text())
            self.assertEqual(json.loads(receipts.read_bytes())[0],old)
            self.assertEqual(json.loads(receipts.read_bytes())[1]['status'],'ok')

    def test_malformed_incomplete_and_duplicate_directories(self):
        for raw in [SOURCE[:100],SOURCE.replace(b'City',b'label'),SOURCE+EXTRA.encode(),
                    SOURCE.replace(b'Bellingham',b'<script>'),SOURCE.replace(b'|98225|',b'|97000|')]:
            with self.assertRaises(an.Issue):
                an.directory(raw,503)
        with self.assertRaises(an.Issue):
            an.directory(SOURCE,700)

    def test_independent_fallbacks(self):
        prior=an.collect({},CREDENTIAL,NOW,stub)
        now=NOW+timedelta(days=1)
        current=an.collect(prior,CREDENTIAL,now,lambda u,l: b'broken' if u==an.DIRECTORY else REPLY)
        self.assertEqual(current['sample'],prior['sample'])
        self.assertEqual((current['directoryStatus'],current['status']), ('invalid','ok'))
        for key,raw,expected in [('',REPLY,'missing'),(CREDENTIAL,b'[]','invalid'),
                (CREDENTIAL,b'<message>Request not authenticated.</message>','rejected'),
                (CREDENTIAL,b'{"message":"Rate limit exceeded"}','quota'),
                (CREDENTIAL,REPLY.replace(b'Bellingham',b'Seattle'),'invalid')]:
            doc=an.collect(prior,key,now,lambda u,l: SOURCE if u==an.DIRECTORY else raw)
            self.assertEqual(doc['status'],expected)
            self.assertEqual(doc['lastSuccessAt'],prior['lastSuccessAt'])
            self.assertEqual(doc['sample']['checkedAt'],doc['checkedAt'])

    def test_rejections_and_redirection(self):
        self.assertIsNone(an.NoRedirect().redirect_request(None))
        with patch.object(an,'build_opener') as op:
            for code,state in [(401,'rejected'),(403,'rejected'),(429,'quota'),(302,'invalid'),(500,'upstream')]:
                op.return_value.open.side_effect=HTTPError(CREDENTIAL,code,CREDENTIAL,{},None)
                with self.assertRaisesRegex(an.Issue,'^'+state+'$'):
                    an.retrieve(an.API+'?api_key='+CREDENTIAL,100)
            op.return_value.open.side_effect=TimeoutError(CREDENTIAL)
            with self.assertRaisesRegex(an.Issue,'^upstream$'):
                an.retrieve(an.API,100)

    def test_published_health(self):
        path=an.WEB/'data/airnow.json'
        if not path.exists():
            self.skipTest('Awaiting first main-branch check')
        doc=json.loads(path.read_bytes())
        self.assertEqual(set(doc),{'status','checkedAt','lastSuccessAt','sample','directoryStatus'})
        self.assertIn(doc['directoryStatus'],an.CODES)
        self.assertIn(doc['status'],an.CODES)
        if doc['sample']:
            sample=doc['sample']
            self.assertEqual(set(sample),{'areas','checkedAt','count'})
            self.assertEqual(len(sample['areas']),sample['count'])
            self.assertTrue(all(an.valid_area(a) for a in sample['areas'].values()))
        receipt=json.loads((an.WEB/'api-health.json').read_bytes())
        self.assertEqual([r for r in receipt if r['key']==an.KEY],[dict(key=an.KEY,
            status=doc['status'],checkedAt=doc['checkedAt'],lastSuccessAt=doc['lastSuccessAt'])])
