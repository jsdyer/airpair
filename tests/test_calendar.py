import io
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from calendar_archive import DEST, station_days, match, distance_bearing

class ArchiveTest(unittest.TestCase):
    def test_station_method(self):
        head="Pollutant//,"+","*7+",".join(f"H{i:02d}" for i in range(1,25))+"\n"
        def row(method,values):
            return f"PM2.5,{method},000001,Calgary,AB,50,-112,2024-01-01,"+",".join(map(str,values))+"\n"
        site=station_days(io.StringIO(head+row(100,[50]*10+[-999]*14)+row(200,[0]*18+[-999]*6)),2024)["000001"]
        self.assertEqual(site["method"],"200")
        self.assertEqual(site["days"]["2024-01-01"],[18,0,0,1])

    def test_midnight_radius_and_nearest(self):
        rows = b"rep_date,satellite,sensor,source,lat,lon,frp\n"
        for lat in (50.1,50.3,50.8,51):
            rows+=f"2023-07-02 01:15:00,Test,VIIRS,NASA,{lat},-115,50\n".encode()
        station=dict(lat=50,lon=-115,offset=420,fires={})
        match(io.BytesIO(rows),{"test":station},2023)
        counts=station["fires"]["2023-07-01"]
        self.assertEqual(counts[:3],[1,2,3])
        self.assertEqual(counts[3][:2],[11.12,0])
        self.assertAlmostEqual(distance_bearing(0,0,0,1)[1],90)

    def test_saved_monitor_and_example(self):
        data=json.loads((DEST/"index.json").read_text())
        for year,edition in data.items():
            self.assertTrue(all((DEST/year/(s['id']+'.json')).is_file() for s in edition['sites']))
            self.assertIn(year+"-12-31",edition['partial'])
        lake=json.loads((DEST/"2023/030120.json").read_text())
        self.assertEqual(lake['days']['2023-05-30'][2:],[71,19])
        self.assertNotIn("2023-05-30",lake["fires"])
        self.assertEqual(lake["fires"]["2023-05-29"][:3], [0,76,76])
        self.assertEqual(len(lake['wind']['hours']),365)
