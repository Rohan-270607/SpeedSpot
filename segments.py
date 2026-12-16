"""Stretch-level crash check and NHAI black-spot cross-check.

Crash reports name a village or town, not a point, so a hit-or-miss test around each spot needs a huge radius.
Here the highway is cut into stretches (default 2, 3, 4, 5 km along its straight-line axis) and we ask whether
stretches that contain a ranked spot also hold more of the reported crashes than chance would put there.

Run: python segments.py [--area chennai|gst]   (reads that area's OSM snapshot, crashes and black spots)
Distances are along a straight-line axis (a schematic of the road, not chainage), so treat them as approximate.
"""
import argparse
import csv
import math
import random
import sys

import score
from areas import AREAS, DEFAULT_AREA

BIN_SIZES_KM = (2, 3, 4, 5)
NEAR_KM = 3.0


def read_points(path, keep=None):
    """Rows with lat/lon -> list of dicts. keep(row) can filter."""
    out = []
    try:
        f = open(path, newline="", encoding="utf-8")
    except FileNotFoundError:
        return out
    with f:
        for r in csv.DictReader(f):
            try:
                r["lat"], r["lon"] = float(r["lat"]), float(r["lon"])
            except (KeyError, ValueError):
                continue
            r["precision"] = (r.get("precision") or "exact").strip().lower()
            if keep is None or keep(r):
                out.append(r)
    return out


def midranks(v):
    order = sorted(range(len(v)), key=lambda i: v[i])
    ranks = [0.0] * len(v)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and v[order[j + 1]] == v[order[i]]:
            j += 1
        for k in range(i, j + 1):
            ranks[order[k]] = (i + j) / 2 + 1
        i = j + 1
    return ranks


def spearman(x, y):
    """Spearman rank correlation with mid-ranks for ties; None when either side has no variation."""
    if len(set(x)) < 2 or len(set(y)) < 2:
        return None
    rx, ry = midranks(x), midranks(y)
    mx, my = sum(rx) / len(rx), sum(ry) / len(ry)
    num = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    den = math.sqrt(sum((a - mx) ** 2 for a in rx) * sum((b - my) ** 2 for b in ry))
    return num / den if den else None


def binom_p_at_least(k, n, p):
    return sum(math.comb(n, i) * p**i * (1 - p) ** (n - i) for i in range(k, n + 1))


class Network:
    """The highways of a study area, each cut along its own straight-line axis. locate() gives (highway, km)."""

    def __init__(self, data):
        self.proj = score.make_proj(data["roads"])
        self.ways = [[self.proj.xy(*c) for c in r["coords"]] for r in data["roads"]]
        groups = {}
        for i, r in enumerate(data["roads"]):
            groups.setdefault(score.road_label(r.get("ref")), []).append(i)
        self.way_ref = {i: ref for ref, idx in groups.items() for i in idx}
        self.axes, self.refs = {}, {}
        for ref, idx in groups.items():
            t_of, t0, t1 = score.corridor_axis([self.ways[i] for i in idx])
            self.axes[ref] = (t_of, t0)
            self.refs[ref] = (t1 - t0) / 1000

    @property
    def length_km(self):
        return sum(self.refs.values())

    def locate(self, lat, lon):
        p = self.proj.xy(lat, lon)
        ref = self.way_ref[score.nearest_road(p, self.ways)[1]]
        t_of, t0 = self.axes[ref]
        return ref, (t_of(p) - t0) / 1000


def stretch_check(net, spots, crashes, bin_km, perms=10000, seed=0):
    """Crashes per stretch vs ranked-spot score per stretch. spots: [{'ref','km','score'}]; crashes: [(ref, km)].
    Every highway is cut from its own start into bin_km stretches; all stretches are pooled."""
    index, nb = {}, 0
    for ref, length in net.refs.items():
        index[ref] = (nb, max(1, math.ceil(length / bin_km)))
        nb += index[ref][1]
    bin_of = lambda ref, km: index[ref][0] + min(index[ref][1] - 1, max(0, int(km // bin_km)))
    counts = [0] * nb
    for ref, km in crashes:
        counts[bin_of(ref, km)] += 1
    sc = [0.0] * nb
    for s in spots:
        sc[bin_of(s["ref"], s["km"])] += s["score"]
    has = [v > 0 for v in sc]
    k_spot, n = sum(has), len(crashes)
    in_spot = sum(c for c, h in zip(counts, has) if h)
    expected = n * k_spot / nb
    p_in = binom_p_at_least(in_spot, n, k_spot / nb) if n and 0 < k_spot < nb else None
    rho = spearman(counts, sc)
    p_perm = None
    if rho is not None:
        rng = random.Random(seed)
        hits = 0
        shuf = counts[:]
        for _ in range(perms):
            rng.shuffle(shuf)
            r = spearman(shuf, sc)
            if r is not None and r >= rho - 1e-12:
                hits += 1
        p_perm = hits / perms
    return {"bin_km": bin_km, "bins": nb, "bins_with_spot": k_spot, "crashes": n, "in_spot_bins": in_spot,
            "expected_in_spot_bins": expected, "p_in_spot": p_in, "rho": rho, "p_perm": p_perm}


def near_share(net, spots, near_km=NEAR_KM, step=0.1):
    """Share of all highway length within near_km of a ranked spot on the same highway (the chance level)."""
    total = hit = 0
    for ref, length in net.refs.items():
        ks = [s["km"] for s in spots if s["ref"] == ref]
        for i in range(int(length / step) + 1):
            total += 1
            hit += any(abs(i * step - k) <= near_km for k in ks)
    return hit / total if total else 0.0


def blackspot_rows(net, spots, blackspots, crashes, near_km=NEAR_KM):
    rows = []
    for b in blackspots:
        ref, k = net.locate(b["lat"], b["lon"])
        same = [s for s in spots if s["ref"] == ref]
        nearest = min(same, key=lambda s: abs(s["km"] - k)) if same else None
        rows.append({"name": b["name"], "ref": ref, "km": k, "precision": b["precision"],
                     "nearest_rank": nearest["rank"] if nearest else None,
                     "nearest_km_away": abs(nearest["km"] - k) if nearest else None,
                     "crashes_within": sum(r == ref and abs(c - k) <= near_km for r, c in crashes)})
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--area", choices=sorted(AREAS), default=DEFAULT_AREA)
    ap.add_argument("--osm")
    ap.add_argument("--crashes")
    ap.add_argument("--blackspots")
    ap.add_argument("--perms", type=int, default=10000)
    a = ap.parse_args()
    area = AREAS[a.area]
    a.osm, a.crashes, a.blackspots = a.osm or area["osm"], a.crashes or area["crashes"], a.blackspots or area["blackspots"]
    data = score.load_osm(a.osm)
    spots_all = score.compute_spots(data)
    if not spots_all:
        sys.exit("No spots.")
    net = Network(data)
    spots = [dict(sp, ref=c["ref"]) for c in score.network_profile(data, spots_all) for sp in c["spots"]]
    crashes = read_points(a.crashes)
    print(f"{area['label']}: {len(net.refs)} highway(s), {net.length_km:.0f} km (straight-line axes); "
          f"{len(spots)} ranked spots, {len(crashes)} crash rows.")
    if len(crashes) < 3:
        print("\nTODO: fewer than 3 crash rows, so no stretch check. Add rows with add_crash.py "
              "(see the README, 'Collecting crash data').")
    else:
        once = {}
        for c in crashes:
            once.setdefault((round(c["lat"], 4), round(c["lon"], 4)), c)
        sets = [("all crashes", crashes),
                ("all crashes, each distinct place counted once", list(once.values())),
                ("exact-, landmark- and village-level only", [c for c in crashes if c["precision"] != "town"])]
        for label, rows in sets:
            if len(rows) < 3:
                continue
            loc = [net.locate(r["lat"], r["lon"]) for r in rows]
            distinct = len({(round(r["lat"], 4), round(r["lon"], 4)) for r in rows})
            print(f"\n{label}: {len(rows)} crashes at {distinct} distinct points")
            print("  stretch  bins  with-spot  crashes-in-spot-stretches (chance)  P(chance)  rank-corr  P(perm)")
            for bk in BIN_SIZES_KM:
                r = stretch_check(net, spots, loc, bk, a.perms)
                fmt = lambda v, f: "n/a" if v is None else f.format(v)
                print(f"  {bk:>4} km  {r['bins']:>4}  {r['bins_with_spot']:>9}  {r['in_spot_bins']:>10} ({r['expected_in_spot_bins']:.1f})"
                      f"{'':>14}{fmt(r['p_in_spot'], '{:.2f}'):>8}{fmt(r['rho'], '{:+.2f}'):>10}{fmt(r['p_perm'], '{:.2f}'):>9}")
        print("\nCaution: four stretch sizes were tried, so a single small P is not a finding; P is not corrected for that. "
              "Crashes at one named place share one point, and town-level points sit at town centres, which is also where "
              "mapped hospitals and bus stops are, so some agreement is built in. Compare the 'distinct place' rows before trusting any P.")
        print("\nRead: 'crashes in spot stretches' vs the number expected if crashes were spread evenly over stretches; "
              "P(chance) is the chance of at least that many. Rank-corr compares crashes per stretch with spot score per "
              "stretch; P(perm) shuffles the crash counts. Small P with a positive correlation would support the ranking.")
    bs = read_points(a.blackspots)
    if bs:
        loc = [net.locate(c["lat"], c["lon"]) for c in crashes]
        chance = near_share(net, spots)
        print(f"\nNamed black spots, and the nearest ranked spot on the same highway. By chance, "
              f"{chance:.0%} of the road lies within {NEAR_KM:.0f} km of a ranked spot.")
        for r in blackspot_rows(net, spots, bs, loc):
            print(f"  {r['name']}: {r['ref']} km {r['km']:.0f}, nearest ranked spot #{r['nearest_rank']} "
                  f"{r['nearest_km_away']:.1f} km away; {r['crashes_within']} reported crashes within {NEAR_KM:.0f} km")
        print("Black-spot positions are to village/town level only, so distances are approximate.")


if __name__ == "__main__":
    main()
