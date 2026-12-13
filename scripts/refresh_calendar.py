"""Add complete national calendar editions as annual files become available."""
import json
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
import re
import shutil
import sys
import tempfile
from urllib.error import HTTPError
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen

from calendar_archive import DEST, RADII, process

NAPS = "/air/monitor/national-air-pollution-surveillance-naps-program/Data-Donnees"
HOT = "https://cwfis.cfs.nrcan.gc.ca/downloads/hotspots/archive/"
WIND = "https://archive-api.open-meteo.com/v1/archive?"
EXAMPLES = ("030120","101301","100703","129003")

def monitor_url(year):
    path = f"{NAPS}/{year}/ContinuousData-DonneesContinu/HourlyData-DonneesHoraires/PM25_{year}.csv"
    return "https://data-donnees.az.ec.gc.ca/api/file?path=" + quote(path,safe='')

def download(url, file, limit):
    if file.exists(): return
    print("Checking",file.name,flush=True)
    request = Request(url,headers={"User-Agent":"Mozilla/5.0 (compatible; CoolCode Air Pair; +https://coolcode.ca/airpair/)"})
    partial = file.with_suffix(".partial")
    with urlopen(request,timeout=90) as response, partial.open('wb') as stream:
        while chunk:=response.read(1024*512):
            stream.write(chunk)
            if stream.tell()>limit: raise ValueError("Unexpected archive size")
    partial.replace(file)

def day_list(year):
    start = date(year,1,1)
    return [(start+timedelta(days=d)).isoformat() for d in range((date(year+1,1,1)-start).days)]

def saved_wind(cache, year, station):
    target=cache/("wind"+station['id']+".json")
    query=urlencode({'latitude':station['lat'],'longitude':station['lon'],'start_date':f'{year}-01-01',
                      'end_date':f'{year}-12-31','hourly':'wind_speed_10m,wind_direction_10m','timezone':'GMT','models':'era5'})
    download(WIND+query,target,2000000)
    raw=json.loads(target.read_text())
    if raw['utc_offset_seconds']!=0 or raw['hourly_units']['wind_speed_10m']!='km/h' or raw['hourly_units']['wind_direction_10m']!='°':
        raise ValueError("Unexpected wind units")
    h=raw['hourly']
    by_hour=dict(zip(h['time'],zip(h['wind_speed_10m'],h['wind_direction_10m'],strict=True),strict=True))
    hour=12+(station['offset']+30)//60
    return dict(lat=raw['latitude'],lon=raw['longitude'],hours={day:by_hour[f'{day}T{hour}:00'] for day in day_list(year)})

def write(file, value):
    file.write_text(json.dumps(value,ensure_ascii=False,separators=(',',':'),allow_nan=False)+'\n',encoding="utf-8")

def build_year(year, cache, output=DEST):
    paired=cache/f"paired{year}.json"
    if not paired.exists():
        download(monitor_url(year),cache/f'pm{year}',60000000)
        download(f'{HOT}{year}_hotspots.zip',cache/f'{year}.zip',500000000)
        process(cache,year)
    dates, sites=json.loads(paired.read_text())
    missing=sorted(set(day_list(year))-set(dates))
    # Missing source dates leave the preceding standard-time day incomplete too.
    partial=sorted({d for d in day_list(year) if d not in dates or (date.fromisoformat(d)+timedelta(days=1)).isoformat() not in dates})
    if len(missing)>20 or len(sites)<100:raise ValueError("Unexpected annual coverage")
    with tempfile.TemporaryDirectory() as temporary:
        staging=Path(temporary)
        records=[]
        for sid,s in sorted(sites.items()):
            if not re.fullmatch(r'\d{6}',sid):raise ValueError("Invalid identifier")
            days=s.pop('days')
            fires=s.pop('fires')
            details=dict(days=days,fires=fires)
            if sid in EXAMPLES:
                details['wind']=saved_wind(cache,year,s)
            records.append(s)
            write(staging/f'{sid}.json',details)
        output.mkdir(parents=True,exist_ok=True)
        metadata=output/'index.json'
        index=json.loads(metadata.read_text()) if metadata.exists() else {}
        index[str(year)]=dict(checked=datetime.now(timezone.utc).date().isoformat(),sites=records,partial=partial,radii=RADII)
        shutil.copytree(staging,output/str(year),dirs_exist_ok=True)
        write(metadata,index)
        print(year,len(records),'monitors, incomplete detection dates', partial)

def update():
    today=datetime.now(timezone.utc).date()
    if len(sys.argv)>1:
        with tempfile.TemporaryDirectory() as tmp:
            build_year(int(sys.argv[1]),Path(sys.argv[2]) if len(sys.argv)>2 else Path(tmp))
    elif today.day==1:
        year=max(map(int,json.loads((DEST/'index.json').read_text())))+1
        if year>=today.year: return
        with tempfile.TemporaryDirectory() as tmp:
            try: build_year(year,Path(tmp))
            except HTTPError as exc:
                if exc.code!=404: raise
                print("Annual source not available for", year)
if __name__=='__main__':update()
