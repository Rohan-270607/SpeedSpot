"""Fetch road + nearby features from OpenStreetMap (Overpass API) and save raw JSON.

Usage: python fetch.py [--area chennai|gst] [--bbox S W N E] [--ref "NH ?32"] [--out data/osm.json]
"""
import argparse
import json
import re
import sys
import time
from collections import Counter
from pathlib import Path

import requests

from areas import AREAS, DEFAULT_AREA
from score import classify

ENDPOINTS = [
    "https://overpass-api.de/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
    "https://overpass.private.coffee/api/interpreter",
]
USER_AGENT = "SpeedSpot-hackathon/0.1 (road-safety proof of concept; OSM data via Overpass)"
RADIUS_M = 200


def road_clause(bbox, ref):
    s, w, n, e = bbox
    return f'way["highway"~"^(trunk|primary)$"]["ref"~"{ref}"]({s},{w},{n},{e})'


def roads_query(bbox, ref):
    return f"[out:json][timeout:120];{road_clause(bbox, ref)};out tags geom;"


def features_query(bbox, ref, radius=RADIUS_M, extended=False):
    around = f"(around.r:{radius})"
    return (
        f"[out:json][timeout:180];{road_clause(bbox, ref)}->.r;("
        f'nwr["amenity"~"^(school|college|marketplace|hospital|bus_station)$"]{around};'
        f'nwr["highway"~"^(bus_stop|crossing|traffic_signals)$"]{around};'
        f'nwr["traffic_calming"]{around};'
        + (f'nwr["amenity"="kindergarten"]{around};nwr["place"~"^(village|hamlet)$"]{around};' if extended else "")
        + ");out center tags;"
    )


def post(query):
    last = None
    for url in ENDPOINTS:
        for attempt in range(3):
            try:
                r = requests.post(url, data={"data": query}, headers={"User-Agent": USER_AGENT}, timeout=240)
            except requests.RequestException as exc:
                last = f"{url}: network error: {exc}"
                time.sleep(3)
                continue
            if r.status_code == 200:
                try:
                    return r.json()
                except ValueError:
                    text = re.sub(r"<[^>]+>", " ", r.text)
                    m = re.search(r"(Error\s*:.*|runtime error.*)", text)
                    last = f"{url}: server returned an error page: {(m.group(1) if m else text)[:200].strip()}"
                    time.sleep(5)
                    break
            last = f"{url}: HTTP {r.status_code}: {r.text[:200].strip()!r}"
            if r.status_code in (429, 502, 503, 504):
                time.sleep(15 * (attempt + 1))  # busy server: wait, retry, then try next endpoint
                continue
            break
    sys.exit(f"Overpass request failed. Last error -> {last}")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--area", choices=sorted(AREAS), default=DEFAULT_AREA, help="study area (see areas.py)")
    p.add_argument("--bbox", nargs=4, type=float, metavar=("S", "W", "N", "E"), help="override the area's box")
    p.add_argument("--ref", help="override the area's regex for the road's ref tag")
    p.add_argument("--extended", action="store_true",
                   help="also fetch kindergartens and villages/hamlets (experimental; saved to data/osm_extended.json)")
    p.add_argument("--out", default=None)
    a = p.parse_args()
    area = AREAS[a.area]
    bbox = tuple(a.bbox) if a.bbox else area["bbox"]
    a.ref = a.ref or area["ref"]
    a.out = a.out or (area["extended"] if a.extended else area["osm"])

    print("Fetching road ways ...")
    roads = post(roads_query(bbox, a.ref))
    ways = [e for e in roads.get("elements", []) if e.get("type") == "way"]
    if not ways:
        sys.exit("No road ways found for this bbox/ref. Check --bbox and --ref.")
    print("Fetching nearby features ...", flush=True)
    for attempt in range(3):  # the public servers fail now and then
        try:
            feats = post(features_query(bbox, a.ref, extended=a.extended))
            break
        except SystemExit as exc:
            if attempt == 2:
                raise
            print(f"  retrying after: {str(exc)[:120]}", flush=True)
            time.sleep(20)

    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({
        "meta": {"area": a.area, "area_label": area["label"], "bbox": bbox, "ref": a.ref, "radius_m": RADIUS_M, "extended": a.extended,
                 "fetched_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                 "osm_base": feats.get("osm3s", {}).get("timestamp_osm_base"),
                 "attribution": "© OpenStreetMap contributors, ODbL"},
        "roads": roads, "features": feats}, ensure_ascii=False), encoding="utf-8")

    nodes = sum(len(w.get("geometry", [])) for w in ways)
    print(f"\nRoad ways: {len(ways)} ({nodes} points)  by highway: {dict(Counter(w['tags'].get('highway') for w in ways))}")
    print(f"maxspeed tagged on {sum('maxspeed' in w['tags'] for w in ways)}/{len(ways)} ways")
    counts = Counter(classify(e.get("tags", {})) for e in feats.get("elements", []))
    print(f"\nFeatures within {RADIUS_M} m of the road:")
    for t in ["school", "college", "marketplace", "hospital", "bus_station", "bus_stop",
              "crossing", "traffic_signals", "traffic_calming"] + (["kindergarten", "settlement"] if a.extended else []):
        print(f"  {t:16s}{counts.get(t, 0)}")
    print(f"\nSaved {out}")


if __name__ == "__main__":
    main()
