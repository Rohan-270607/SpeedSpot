"""Add one crash from a news report to data/crashes.csv, with checks. Never invents data.

Find coordinates (sends only the place text you type to OpenStreetMap's Nominatim; check results on a map!):
    python add_crash.py --search "Melmaruvathur, Tamil Nadu"
Add a crash:
    python add_crash.py --lat 12.4299 --lon 79.8316 --date 2025-03-14 --url https://news.example/report
Check the file: python add_crash.py --check
"""
import argparse
import csv
import datetime as dt
import math
import sys
from pathlib import Path

import requests

import score

FIELDS = ["lat", "lon", "date", "source_url"]
UA = "SpeedSpot-hackathon/0.1 (road-safety proof of concept)"
MAX_ROAD_DIST_M = 500


def search(q):
    r = requests.get("https://nominatim.openstreetmap.org/search",
                     params={"q": q, "format": "jsonv2", "limit": 5, "countrycodes": "in"},
                     headers={"User-Agent": UA}, timeout=30)
    r.raise_for_status()
    hits = r.json()
    if not hits:
        print("No results. Try a simpler place name, or read coordinates off a map by hand.")
    for h in hits:
        print(f"{float(h['lat']):.5f}, {float(h['lon']):.5f}  {h['display_name']}")
    print("\nA town-level result is NOT the crash site. Locate the exact spot on a map before adding it.")


def read(path):
    p = Path(path)
    if not p.exists():
        return []
    with p.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def road_distance(lat, lon, osm):
    data = score.load_osm(osm)
    proj = score.make_proj(data["roads"])
    ways = [[proj.xy(*p) for p in r["coords"]] for r in data["roads"]]
    d, _ = score.nearest_road(proj.xy(lat, lon), ways)
    spots = score.compute_spots(data)[:10]
    near = [s["rank"] for s in spots if math.dist(proj.xy(lat, lon), proj.xy(s["lat"], s["lon"])) <= 300]
    return d, near


def problems(row, rows, osm):
    errs = []
    try:
        lat, lon = float(row["lat"]), float(row["lon"])
        if not (-90 <= lat <= 90 and -180 <= lon <= 180):
            raise ValueError
    except (ValueError, KeyError, TypeError):
        return ["lat/lon missing or not valid numbers"], None
    try:
        d = dt.date.fromisoformat(row["date"])
        if d > dt.date.today():
            errs.append("date is in the future")
    except (ValueError, KeyError):
        errs.append("date must be YYYY-MM-DD")
    if not str(row.get("source_url", "")).startswith(("http://", "https://")):
        errs.append("source_url must be the http(s) link of the news report")
    if any(r["source_url"] == row["source_url"] and r["date"] == row["date"] and
           abs(float(r["lat"]) - lat) < 1e-4 and abs(float(r["lon"]) - lon) < 1e-4 for r in rows):
        errs.append("duplicate of an existing row")
    return errs, (lat, lon)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--search")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--lat")
    ap.add_argument("--lon")
    ap.add_argument("--date")
    ap.add_argument("--url")
    ap.add_argument("--force", action="store_true", help="add even if far from the road")
    ap.add_argument("--csv", default="data/crashes.csv")
    ap.add_argument("--osm", default="data/osm.json")
    a = ap.parse_args()
    if a.search:
        return search(a.search)
    rows = read(a.csv)
    if a.check:
        bad = 0
        for i, r in enumerate(rows, 2):
            errs, pos = problems(r, rows[: i - 2], a.osm)
            if pos:
                d, near = road_distance(*pos, a.osm)
                if d > MAX_ROAD_DIST_M:
                    errs.append(f"{d:.0f} m from the road")
            for e in errs:
                bad += 1
                print(f"line {i}: {e}")
        print(f"{len(rows)} crash rows, {bad} problem(s).")
        return
    if not (a.lat and a.lon and a.date and a.url):
        sys.exit("Give --lat --lon --date --url (or --search / --check). See the file header.")
    row = {"lat": a.lat, "lon": a.lon, "date": a.date, "source_url": a.url}
    errs, pos = problems(row, rows, a.osm)
    if pos:
        d, near = road_distance(*pos, a.osm)
        print(f"{d:.0f} m from the road; within 300 m of top-10 spot(s): {near or 'none'}")
        if d > MAX_ROAD_DIST_M and not a.force:
            errs.append(f"more than {MAX_ROAD_DIST_M} m from the road (wrong coordinates? use --force if sure)")
    if errs:
        sys.exit("Not added: " + "; ".join(errs))
    new = not Path(a.csv).exists() or Path(a.csv).stat().st_size == 0
    with open(a.csv, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        if new:
            w.writeheader()
        w.writerow(row)
    print(f"Added. {len(rows) + 1} crash row(s) now in {a.csv}.")


if __name__ == "__main__":
    main()
