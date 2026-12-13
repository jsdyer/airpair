"""Pair annual ECCC observations with Fire M3 detections. All dates are station standard days."""
from collections import Counter, defaultdict
from datetime import date, timedelta
from pathlib import Path
import csv
import json
import math
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[1]
DEST = ROOT / "web/data/smoke"
# UTC minus local standard time, in minutes. Review local exceptions on each new edition.
OFFSETS = dict(YU=420, YT=420, NT=420, BC=480, AB=420, SK=360, MB=360, ON=300,
               QC=300, NS=240, NB=240, PE=240, NL=210)
EXCEPTIONS = {"Cranbrook":420, "Golden":420, "Fort St. John":420, "Sparwood":420, "Labrador City":240}
RADII = (25, 50, 100)
EARTH = 6371.0088

def station_days(file, year):
    stations, counts, series = {}, Counter(), defaultdict(dict)
    reader = csv.reader(file)
    if not any(row and row[0].startswith("Pollutant//") and row[8].startswith("H01") and row[31].startswith("H24") for row in reader):
        raise ValueError("Missing NAPS hourly header")
    for pollutant, method, site, town, province, lat, lon, day, *cells in reader:
        if pollutant != "PM2.5" or len(cells) != 24 or not day.startswith(str(year)+"-"):
            raise ValueError("Unexpected NAPS record")
        station = dict(id=site, city=town, province=province, lat=float(lat), lon=float(lon),
                       offset=EXCEPTIONS.get(town, OFFSETS[province]))
        if stations.setdefault(site, station) != station:
            raise ValueError("Station moved, review before merging")
        key = (site,method)
        if day in series[key]:
            raise ValueError("Duplicate method/day")
        valid = [(float(value), -hour) for hour,value in enumerate(cells,1) if value not in ("-999", "")]
        if any(not math.isfinite(v) for v,h in valid):
            raise ValueError("Bad PM2.5")
        counts[key] += len(valid)
        if valid:
            peak, last = max(valid)
            series[key][day] = [len(valid), round(sum(v for v,h in valid)/len(valid), 1), peak, -last]
    result = {}
    for (site, method), total in counts.most_common():
        if total and site not in result:
            result[site] = dict(**stations[site], method=method, days=series[site,method], fires={})
    return result

def distance_bearing(a,b,c,d):
    """Great-circle km and initial compass bearing from monitor to detection."""
    x,y,z = math.radians(a), math.radians(c), math.radians(d-b)
    h = math.sin((x-y)/2)**2 + math.cos(x)*math.cos(y)*math.sin(z/2)**2
    dist = 2*EARTH*math.asin(math.sqrt(h))
    bearing = math.degrees(math.atan2(math.sin(z)*math.cos(y), math.cos(x)*math.sin(y)-math.sin(x)*math.cos(y)*math.cos(z)))%360
    return dist, bearing

def match(file, stations, year):
    if not file.readline().startswith(b'rep_date,satellite,sensor,source,lat,lon,'):
        raise ValueError("Bad hotspot header")
    index = defaultdict(list)
    for s in stations.values():
        a,b = s['lat'],s['lon']
        # Superset of the spherical cap at Canadian latitudes
        dy = max(RADII)/110
        dx = dy / math.cos(math.radians(a + dy))
        for i in range(math.floor(a-dy),math.floor(a+dy)+1):
            for j in range(math.floor(b-dx), math.floor(b+dx)+1):
                index[i,j].append((s,a,b,dx,dy))
    dates = set()
    for row in file:
        ts, sat, sensor, _, lat, lon, rest = row.split(b',',6)
        c,d = float(lat),float(lon)
        dates.add(ts[:10])
        for s,a,b,dx,dy in index.get((math.floor(c),math.floor(d)),()):
            if abs(a-c)>dy or abs(b-d)>dx: continue
            km, bearing = distance_bearing(a,b,c,d)
            if km > RADII[-1]: continue
            clock = int(ts[11:13])*60 + int(ts[14:16])-s['offset']
            day = ts[:10].decode()
            if clock < 0:
                day = (date.fromisoformat(day)-timedelta(days=1)).isoformat()
                if not day.startswith(str(year)): continue
            fires = s['fires'].setdefault(day,[0,0,0,None])
            for i,radius in enumerate(RADII):
                if km <= radius: fires[i] += 1
            if fires[3] is None or km < fires[3][0]:
                fires[3] = [km,round(bearing)%360,ts[:16].decode(),sensor.decode(),c,d]
    for s in stations.values():
        for counts in s['fires'].values():
            counts[3][0] = round(counts[3][0],2)
    return sorted(x.decode() for x in dates)

def process(cache,year):
    with (cache/f"pm{year}").open(encoding="utf-8-sig") as data:
        sites = station_days(data,year)
    print(year,len(sites),"stations",flush=True)
    with zipfile.ZipFile(cache/f"{year}.zip") as archive, archive.open(f"{year}_hotspots.csv") as source:
        dates = match(source, sites, year)
    print(year,len(dates),"dates",flush=True)
    if len(sites)<100 or len(dates)<330 or not any(s["fires"] for s in sites.values()):
        raise ValueError("Incomplete archive")
    (cache/f"paired{year}.json").write_text(json.dumps([dates,sites], separators=(',',':')))

if __name__=="__main__":
    process(Path(sys.argv[1]),int(sys.argv[2]))
