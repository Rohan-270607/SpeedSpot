"""Add one crash from a news report to the area's crashes file (data/crashes_chennai.csv; --area gst for the older GST file), with checks. Never invents data.

Find coordinates (sends only the place text you type to OpenStreetMap's Nominatim; check results on a map!):
    python add_crash.py --search "Melmaruvathur, Tamil Nadu"
Add a crash:
    python add_crash.py --lat 12.4299 --lon 79.8316 --date 2025-03-14 --url https://news.example/report
If the report names only a village or town, say so (and snap the point onto the highway):
    python add_crash.py --lat 12.40768 --lon 79.81724 --date 2025-03-14 --url https://news.example/report \\
        --place "near Acharapakkam" --precision village --snap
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
from areas import AREAS, DEFAULT_AREA
from validate import TIER_RADIUS

FIELDS = ["lat", "lon", "date", "source_url", "place", "precision", "date_basis", "source"]  # source: outlet name, used when only the outlet is known
PRECISIONS = tuple(TIER_RADIUS)
DATE_BASES = ("crash", "article")
UA = "SpeedSpot-hackathon/0.1 (road-safety proof of concept)"
MAX_ROAD_DIST_M = 500  # for exact locations; place-level rows get their search radius plus this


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


def snap(lat, lon, osm):
    """Move a point to the nearest point on the mapped highway (used for place-level locations)."""
    data = score.load_osm(osm)
    proj = score.make_proj(data["roads"])
    p = proj.xy(lat, lon)
    best = (float("inf"), p)
    for r in data["roads"]:
        xy = [proj.xy(*c) for c in r["coords"]]
        for (ax, ay), (bx, by) in zip(xy, xy[1:]):
            dx, dy = bx - ax, by - ay
            L = dx * dx + dy * dy
            t = 0.0 if L == 0 else max(0.0, min(1.0, ((p[0] - ax) * dx + (p[1] - ay) * dy) / L))
            q = (ax + t * dx, ay + t * dy)
            d = math.dist(p, q)
            if d < best[0]:
                best = (d, q)
    return proj.latlon(*best[1])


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
    if (row.get("precision") or "exact") not in PRECISIONS:
        errs.append(f"precision must be one of {', '.join(PRECISIONS)}")
    if (row.get("date_basis") or "crash") not in DATE_BASES:
        errs.append(f"date_basis must be one of {', '.join(DATE_BASES)}")
    if not str(row.get("source_url", "")).startswith(("http://", "https://")) and not str(row.get("source", "")).strip():
        errs.append("source_url must be the http(s) link of the news report (or give the outlet name in source)")
    if row.get("source_url") and any(r["source_url"] == row["source_url"] and r["date"] == row["date"] and
           abs(float(r["lat"]) - lat) < 1e-4 and abs(float(r["lon"]) - lon) < 1e-4 for r in rows):
        errs.append("duplicate of an existing row")
    return errs, (lat, lon)


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    ap = argparse.ArgumentParser()
    ap.add_argument("--search")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--lat")
    ap.add_argument("--lon")
    ap.add_argument("--date")
    ap.add_argument("--url")
    ap.add_argument("--place", default="", help="the place name as the report words it")
    ap.add_argument("--precision", default="exact", help="exact | landmark | village | town: how precisely the report places the crash (landmark = a named flyover, junction or toll plaza)")
    ap.add_argument("--date-basis", default="crash", help="crash: the crash date is stated or certain; article: only the article date is known")
    ap.add_argument("--snap", action="store_true", help="move the point to the nearest point on the highway (for village/town rows)")
    ap.add_argument("--force", action="store_true", help="add even if far from the road")
    ap.add_argument("--area", choices=sorted(AREAS), default=DEFAULT_AREA)
    ap.add_argument("--csv")
    ap.add_argument("--osm")
    a = ap.parse_args()
    a.csv = a.csv or AREAS[a.area]["crashes"]
    a.osm = a.osm or AREAS[a.area]["osm"]
    if a.search:
        return search(a.search)
    rows = read(a.csv)
    if a.check:
        bad = 0
        for i, r in enumerate(rows, 2):
            errs, pos = problems(r, rows[: i - 2], a.osm)
            if pos:
                d, near = road_distance(*pos, a.osm)
                prec = (r.get("precision") or "exact")
                if prec in PRECISIONS and d > MAX_ROAD_DIST_M + TIER_RADIUS[prec] - TIER_RADIUS["exact"]:
                    errs.append(f"{d:.0f} m from the road")
            for e in errs:
                bad += 1
                print(f"line {i}: {e}")
        print(f"{len(rows)} crash rows, {bad} problem(s).")
        return
    if not (a.lat and a.lon and a.date and a.url):
        sys.exit("Give --lat --lon --date --url (or --search / --check). See the file header.")
    row = {"lat": a.lat, "lon": a.lon, "date": a.date, "source_url": a.url, "place": a.place,
           "precision": a.precision, "date_basis": a.date_basis}
    errs, pos = problems(row, rows, a.osm)
    if pos and a.snap:
        slat, slon = snap(*pos, a.osm)
        print(f"Snapped to the highway: {pos[0]:.5f},{pos[1]:.5f} -> {slat:.5f},{slon:.5f}")
        row["lat"], row["lon"] = f"{slat:.5f}", f"{slon:.5f}"
        errs, pos = problems(row, rows, a.osm)
    if pos:
        d, near = road_distance(*pos, a.osm)
        print(f"{d:.0f} m from the road; within 300 m of top-10 spot(s): {near or 'none'}")
        limit = MAX_ROAD_DIST_M + (0 if a.precision not in PRECISIONS else TIER_RADIUS[a.precision] - TIER_RADIUS["exact"])
        if d > limit and not a.force:
            errs.append(f"more than {limit} m from the road (wrong coordinates? use --force if sure)")
    if errs:
        sys.exit("Not added: " + "; ".join(errs))
    with open(a.csv, "w", newline="", encoding="utf-8") as f:  # rewrite so an older 4-column file gains the new columns
        w = csv.DictWriter(f, fieldnames=FIELDS, extrasaction="ignore", restval="")
        w.writeheader()
        w.writerows(rows)
        w.writerow(row)
    print(f"Added. {len(rows) + 1} crash row(s) now in {a.csv}.")


if __name__ == "__main__":
    main()
