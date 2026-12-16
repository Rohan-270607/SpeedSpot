"""Compare real crash locations with the top-10 spots, against a length-based random baseline.

data/crashes.csv columns: lat,lon,date,source_url  (TODO: fill from news reports; never invent rows).
"""
import argparse
import csv
import math
import sys

import score

RADIUS_M = 300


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
    ap.add_argument("--osm", default="data/osm.json")
    ap.add_argument("--crashes", default="data/crashes.csv")
    ap.add_argument("--top", type=int, default=10)
    a = ap.parse_args()

    data = score.load_osm(a.osm)
    top = score.compute_spots(data)[: a.top]
    if not top:
        sys.exit("No spots to validate against.")
    proj = score.make_proj(data["roads"])
    spot_xy = [proj.xy(s["lat"], s["lon"]) for s in top]
    near = lambda p: any(math.dist(p, q) <= RADIUS_M for q in spot_xy)

    pts = score.road_sample_points(data["roads"], proj)
    baseline = sum(near(p) for p in pts) / len(pts)

    rows = []
    with open(a.crashes, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            try:
                rows.append((float(r["lat"]), float(r["lon"]), r.get("source_url", "")))
            except (KeyError, ValueError):
                print(f"skipping malformed row: {r}")
    print(f"Top {len(top)} spots, radius {RADIUS_M} m")
    print(f"Random baseline (share of road length within {RADIUS_M} m of those spots): {baseline:.1%}")
    if not rows:
        print("\nTODO: data/crashes.csv has no rows. Fill it from news reports (lat,lon,date,source_url), "
              "then re-run. No crash result can be reported until then.")
        return
    road_xy = [[proj.xy(*p) for p in r["coords"]] for r in data["roads"]]
    off_road = [r for r in rows if score.nearest_road(proj.xy(r[0], r[1]), road_xy)[0] > 500]
    if off_road:
        print(f"Warning: {len(off_road)} crash(es) are over 500 m from the road. Check their coordinates "
              "(python add_crash.py --check).")
    hits = sum(near(proj.xy(la, lo)) for la, lo, _ in rows)
    share = hits / len(rows)
    lo_ci, hi_ci = wilson(hits, len(rows))
    print(f"Crashes: {len(rows)}; within {RADIUS_M} m of a top spot: {hits} ({share:.1%}, 95% CI {lo_ci:.1%} to {hi_ci:.1%})")
    if baseline:
        print(f"Lift vs baseline: {share / baseline:.2f}x")
        print(f"If spots were placed at random ({baseline:.1%} of road length), P(at least {hits} hits) = "
              f"{binom_p_at_least(hits, len(rows), baseline):.3f}")
    if len(rows) < 30:
        print(f"Caution: only {len(rows)} crashes; one crash moves the share by {1 / len(rows):.0%}. "
              "Treat as anecdotal, not evidence.")
    print("Note: news-reported crashes skew to fatal/major ones and busy places; this checks the ranking against "
          "reported crashes, not against all crashes.")
    if any(not u for *_, u in rows):
        print("Warning: some rows have no source_url.")


if __name__ == "__main__":
    main()
