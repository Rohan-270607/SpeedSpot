"""Compare real crash locations with the top-10 spots, against a length-based random baseline.

data/crashes.csv columns: lat,lon,date,source_url[,place,precision,date_basis]  (precision: exact|landmark|village|town; never invent rows).
"""
import argparse
import csv
import math
import sys

import score
from areas import AREAS, DEFAULT_AREA

RADIUS_M = 300
# Search radius by how precisely a news report places the crash (exact point / named flyover or junction / named village / named town).
TIER_RADIUS = {"exact": RADIUS_M, "landmark": 500, "village": 1500, "town": 3000}  # landmark: a named flyover, junction or toll plaza


def wilson(k, n, z=1.96):
    """95% Wilson confidence interval for a share k/n."""
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (c - h) / d, (c + h) / d


def binom_p_at_least(k, n, p):
    """P(X >= k) for X ~ Binomial(n, p): chance of this many hits if spots were placed at random."""
    return sum(math.comb(n, i) * p**i * (1 - p) ** (n - i) for i in range(k, n + 1))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--area", choices=sorted(AREAS), default=DEFAULT_AREA)
    ap.add_argument("--osm")
    ap.add_argument("--crashes")
    ap.add_argument("--top", type=int, default=10)
    a = ap.parse_args()
    a.osm = a.osm or AREAS[a.area]["osm"]
    a.crashes = a.crashes or AREAS[a.area]["crashes"]

    data = score.load_osm(a.osm)
    top = score.compute_spots(data)[: a.top]
    if not top:
        sys.exit("No spots to validate against.")
    proj = score.make_proj(data["roads"])
    spot_xy = [proj.xy(s["lat"], s["lon"]) for s in top]
    pts = score.road_sample_points(data["roads"], proj)

    def near(p, radius):
        return any(math.dist(p, q) <= radius for q in spot_xy)

    def baseline_at(radius):
        return sum(near(p, radius) for p in pts) / len(pts)

    rows = []  # (lat, lon, url, precision)
    with open(a.crashes, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            prec = (r.get("precision") or "exact").strip().lower()
            if prec not in TIER_RADIUS:
                print(f"skipping row with unknown precision {prec!r}: {r}")
                continue
            try:
                rows.append((float(r["lat"]), float(r["lon"]), r.get("source_url", ""), prec))
            except (KeyError, ValueError):
                print(f"skipping malformed row: {r}")
    print(f"Top {len(top)} spots")
    print(f"Random baseline (share of road length within {RADIUS_M} m of those spots): {baseline_at(RADIUS_M):.1%}")
    if not rows:
        print(f"\nTODO: {a.crashes} has no rows. Fill it from news reports (lat,lon,date,source_url), "
              "then re-run. No crash result can be reported until then.")
        return
    road_xy = [[proj.xy(*p) for p in r["coords"]] for r in data["roads"]]
    off_road = [r for r in rows if score.nearest_road(proj.xy(r[0], r[1]), road_xy)[0] > 500]
    if off_road:
        print(f"Warning: {len(off_road)} crash(es) are over 500 m from the road. Check their coordinates "
              "(python add_crash.py --check).")
    for prec, radius in TIER_RADIUS.items():
        tier = [r for r in rows if r[3] == prec]
        if not tier:
            continue
        baseline = baseline_at(radius)
        hits = sum(near(proj.xy(r[0], r[1]), radius) for r in tier)
        share = hits / len(tier)
        lo_ci, hi_ci = wilson(hits, len(tier))
        label = "Crashes" if prec == "exact" else f"Crashes located only to a {prec}"
        print(f"\n[{prec} locations, radius {radius} m] baseline {baseline:.1%} of road length")
        print(f"{label}: {len(tier)}; within {radius} m of a top spot: {hits} ({share:.1%}, 95% CI {lo_ci:.1%} to {hi_ci:.1%})")
        if baseline:
            print(f"Lift vs baseline: {share / baseline:.2f}x")
            print(f"If spots were placed at random ({baseline:.1%} of road length), P(at least {hits} hits) = "
                  f"{binom_p_at_least(hits, len(tier), baseline):.3f}")
        distinct = len({(round(r[0], 4), round(r[1], 4)) for r in tier})
        if distinct < len(tier):
            print(f"Only {distinct} distinct locations among these {len(tier)} crashes: several share one point, "
                  "so the hit count mostly reflects where those few places sit, not independent tests.")
        if len(tier) < 30:
            print(f"Caution: only {len(tier)} crashes; one crash moves the share by {1 / len(tier):.0%}. "
                  "Treat as anecdotal, not evidence.")
        if prec != "exact":
            print(f"Coarse check: these crashes are placed at the named {prec}, snapped to the nearest point of the "
                  f"highway, so a {radius} m radius is used and the baseline is much higher than at {RADIUS_M} m.")
    print("\nNote: news-reported crashes skew to fatal/major ones and busy places; this checks the ranking against "
          "reported crashes, not against all crashes.")
    if any(not r[2] for r in rows):
        print("Note: some rows have only an outlet name (source), no article link. TODO: add the links.")


if __name__ == "__main__":
    main()
