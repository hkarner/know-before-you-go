"""Build public approximate California ZIP search points from a Census Gazetteer."""
import argparse
import csv
import io
import json
from pathlib import Path
from zipfile import ZipFile

SOURCE = "https://www2.census.gov/geo/docs/maps-data/data/gazetteer/2026_Gazetteer/2026_Gaz_zcta_national.zip"

def parse(text):
    lines = text.splitlines()
    delim = "|" if "|" in lines[0] else "\t"
    points = {}
    for row in csv.DictReader(lines, delimiter=delim, skipinitialspace=True):
        row = {key.strip(): (value or "").strip() for key, value in row.items() if key is not None}
        code = row["GEOID"]
        if not (len(code) == 5 and code.isdigit() and "90000" <= code <= "96199"):
            continue
        lat, lon = float(row["INTPTLAT"]), float(row["INTPTLONG"])
        if 32 <= lat <= 42.2 and -125 <= lon <= -114:
            if code in points:
                raise ValueError("duplicate ZCTA")
            points[code] = [round(lat,5), round(lon,5)]
    return points

def build(input_zip, output):
    with ZipFile(input_zip) as z:
        names = [n for n in z.namelist() if n.lower().endswith(".txt")]
        if len(names) != 1:
            raise ValueError("Unexpected Census archive layout")
        points = parse(z.read(names[0]).decode("utf-8-sig"))
    if not 1500 <= len(points) <= 3000 or not {"93117","90277","94044","95060","92109","94538"}.issubset(points):
        raise ValueError("Unexpected California Census ZIP coverage")
    result = {"source":"US Census Bureau ZCTA Gazetteer","year":2026,"source_url":SOURCE,"centers":points}
    path = Path(output)
    path.parent.mkdir(parents=True,exist_ok=True)
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(result,separators=(",",":"),sort_keys=True)+"\n")
    temp.replace(path)
    print(f"Validated {len(points)} California ZCTA representative points")
if __name__ == "__main__":
    p=argparse.ArgumentParser()
    p.add_argument("input_zip")
    p.add_argument("--output",default="preview/zip-centers.json")
    a=p.parse_args()
    build(a.input_zip,a.output)
