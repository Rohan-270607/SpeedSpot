"""How stable is the ranking? Re-score under many plausible parameter choices and see who stays on top.

Usage: python sensitivity.py [--area chennai|gst] [--top 5] [--out data/sensitivity_chennai.csv]
"""
import argparse
import csv
import itertools
import sys

import score
from areas import AREAS, DEFAULT_AREA

# Each axis is a set of alternatives to the default; every combination is scored.
WEIGHT_SETS = {
    "default": dict(score.WEIGHTS),
    "flat (all 2)": {t: 2 for t in score.WEIGHTS},
    "schools +1": dict(score.WEIGHTS, school=4, college=3),
    "bus stops -1": dict(score.WEIGHTS, bus_stop=1),
    "hospital +1": dict(score.WEIGHTS, hospital=2),
}
PEOPLE_R = (100, 150, 200)
CLUSTER_R = (150, 250, 400)
PROT_R = (50, 100, 150)
PROT_F = (0.5, 0.7)
ASSUMED = {"default (80/65)": {"trunk": 80, "primary": 65}, "lower (70/55)": {"trunk": 70, "primary": 55},
           "higher (90/75)": {"trunk": 90, "primary": 75}}


def variants(extended=False, merge_stops=False):
    for (wn, w), pr, cr, qr, pf, (an, a) in itertools.product(
            WEIGHT_SETS.items(), PEOPLE_R, CLUSTER_R, PROT_R, PROT_F, ASSUMED.items()):
        yield score.make_params(weights=w, people_radius=pr, cluster_radius=cr, protection_radius=qr,
                                protection_factor=pf, assumed_speed=a, extended=extended,
                                merge_stops=merge_stops)


def key(spot):
    """Identify a spot across variants by its first place (spot centres/groupings shift between variants)."""
    return min(p["osm"] for p in spot["places"])


def analyse(data, top=5, extended=False, merge_stops=False):
    base = score.compute_spots(data, score.make_params(extended=extended, merge_stops=merge_stops))
    if not base:
        return None
    base_keys = {key(s): s for s in base}
    runs = 0
    in_top = {k: 0 for k in base_keys}
    rank_sum = {k: 0 for k in base_keys}
    base_top = {key(s) for s in base[:top]}
    overlap = []
    for P in variants(extended, merge_stops):
        sp = score.compute_spots(data, P)
        runs += 1
        rank_of = {}  # OSM id -> rank of the spot that contains it in this variant
        for s in sp:
            for p in s["places"]:
                rank_of.setdefault(p["osm"], s["rank"])
        hits = 0
        for k in base_keys:
            r = rank_of.get(k)  # None if the place dropped out (e.g. a smaller radius)
            if r is not None and r <= top:
                in_top[k] += 1
                hits += k in base_top
            rank_sum[k] += r if r is not None else len(sp) + 1
        overlap.append(hits / max(1, len(base_top)))
    rows = []
    for k, s in base_keys.items():
        rows.append({"base_rank": s["rank"], "places": ", ".join(f"{c}x {score.LABELS[t]}" for t, c in s["counts"].items()),
                     "lat": round(s["lat"], 5), "lon": round(s["lon"], 5), "base_score": s["score"],
                     f"share_of_variants_in_top{top}": round(in_top[k] / runs, 3),
                     "mean_rank": round(rank_sum[k] / runs, 1)})
    rows.sort(key=lambda r: r["base_rank"])
    return {"runs": runs, "rows": rows, "stability": {r["base_rank"]: r[f"share_of_variants_in_top{top}"] for r in rows}, "mean_overlap": sum(overlap) / len(overlap), "top": top}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--area", choices=sorted(AREAS), default=DEFAULT_AREA)
    ap.add_argument("--osm")
    ap.add_argument("--top", type=int, default=5)
    ap.add_argument("--out")
    ap.add_argument("--merge-stops", action="store_true", help="count opposite-direction twin bus stops once")
    ap.add_argument("--extended", action="store_true", help="include kindergarten/settlement (use with osm_extended.json)")
    a = ap.parse_args()
    area = AREAS[a.area]
    a.osm = a.osm or (area["extended"] if a.extended else area["osm"])
    a.out = a.out or area["sensitivity"]
    res = analyse(score.load_osm(a.osm), a.top, a.extended, a.merge_stops)
    if not res:
        sys.exit("No spots to analyse.")
    key_col = f"share_of_variants_in_top{a.top}"
    print(f"{res['runs']} parameter variants (weights x radii x protection x assumed speeds)")
    print(f"Average overlap of the default top {a.top} with each variant's top {a.top}: {res['mean_overlap']:.0%}\n")
    print(f"{'rank':>4} {'places':<22} {'default score':>13} {'in top ' + str(a.top):>9} {'mean rank':>10}")
    for r in res["rows"]:
        print(f"{r['base_rank']:>4} {r['places']:<22} {r['base_score']:>13} {r[key_col]:>9.0%} {r['mean_rank']:>10}")
    stable = [r for r in res["rows"] if r[key_col] >= 0.9]
    print(f"\n{len(stable)} spot(s) stay in the top {a.top} in at least 90% of variants.")
    with open(a.out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(res["rows"][0]))
        w.writeheader()
        w.writerows(res["rows"])
    print(f"Saved {a.out}")


if __name__ == "__main__":
    main()
