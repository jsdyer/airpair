"""Prepare only the public location directory. Observations are never bundled."""
from datetime import datetime, timezone
from pathlib import Path
import json
import re
import sys
from urllib.request import urlopen

URL = "https://api.weather.gc.ca/collections/aqhi-stations/items?f=json&limit=500"
REQUIRED = {"CBUCG", "CAPHL", "JBRIK", "JAZBU", "FEUZB", "FCWYG"}


def parse(directory):
    rows = directory["features"]
    if not rows or len(rows) != directory["numberMatched"]:
        raise ValueError("Review an empty or paginated GeoMet directory")
    result = {}
    for row in rows:
        place = row["properties"]
        code, name = place["location_id"], place["location_name_en"].strip()
        if not re.fullmatch("[A-Z]{5}", code) or row["id"] != code or not name or code in result:
            raise ValueError("Review the changed station format or duplicate code")
        result[code] = name
    if not REQUIRED <= result.keys():
        raise ValueError("Review the worked examples before replacing the list")
    return dict(sorted(result.items(), key=lambda item: item[1].casefold()))


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("Use python3 scripts/aqhi_places.py path-to-new-directory.json")
    with urlopen(URL, timeout=35) as response:
        places = parse(json.load(response))
    record = {"source": URL, "retrieved": datetime.now(timezone.utc).date().isoformat(), "places": places}
    with Path(sys.argv[1]).open("x", encoding="utf-8") as output:
        json.dump(record, output, ensure_ascii=False, indent=2)
        output.write("\n")
    print(len(places), "locations. Review before replacing web/data/aqhi-places.json.")
