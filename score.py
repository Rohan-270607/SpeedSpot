"""SpeedSpot scoring: rank places where fast traffic meets people with little mapped protection."""
import json
import math
import re

PEOPLE_RADIUS_M = 150      # a people-place counts only if this close to the road
CLUSTER_RADIUS_M = 250     # people-places closer than this form one spot (single linkage)
PROTECTION_RADIUS_M = 100  # crossing / signal / calming this close to the spot halves the score
PROTECTION_FACTOR = 0.5
WEIGHTS = {"school": 3, "marketplace": 3, "college": 2, "bus_stop": 2, "hospital": 1}
MAX_PER_TYPE = 2
ASSUMED_SPEED = {"trunk": 80, "primary": 65}
# EXTENDED mode (off by default): extra people-places beyond the brief. Weights are our judgement, not calibrated.
EXTENDED_WEIGHTS = {"kindergarten": 3, "settlement": 2}
DEFAULT_PARAMS = {"people_radius": PEOPLE_RADIUS_M, "cluster_radius": CLUSTER_RADIUS_M,
                  "protection_radius": PROTECTION_RADIUS_M, "protection_factor": PROTECTION_FACTOR,
                  "weights": WEIGHTS, "max_per_type": MAX_PER_TYPE, "assumed_speed": ASSUMED_SPEED,
                  "extended": False,
                  # OPTION (off = the brief's scoring): count a bus stop once when its opposite-direction twin
                  # (same name, within merge_stop_m, 80 m: opposite stops are often staggered) is also mapped, as happens on divided roads.
                  "merge_stops": False, "merge_stop_m": 80}


def stop_name_key(name):
    """'Maruvathur bus stop ( towards Chennai)' and 'Maruvathur bus stop' -> same key. '' (unnamed) -> ''."""
    n = re.sub(r"\(.*?\)", " ", (name or "").lower())
    n = re.sub(r"\btowards?\b.*$", " ", n)
    return re.sub(r"[^a-z0-9]+", " ", n).strip()


def make_params(**over):
    """Default scoring parameters with overrides (used by the app and the sensitivity check)."""
    p = dict(DEFAULT_PARAMS, **over)
    p["weights"] = dict(p["weights"])
    if p["extended"]:
        p["weights"].update(EXTENDED_WEIGHTS)
    return p
PROTECTION_TYPES = ("crossing", "traffic_signals", "traffic_calming")
LABELS = {"school": "School", "college": "College", "marketplace": "Marketplace", "hospital": "Hospital",
          "bus_stop": "Bus stop", "kindergarten": "Kindergarten", "settlement": "Village / hamlet", "crossing": "Pedestrian crossing", "traffic_signals": "Traffic signals",
          "traffic_calming": "Traffic calming"}

# ---------- geometry (local flat projection, metres; fine for a ~50 km corridor) ----------


class Proj:
    def __init__(self, lat0, lon0):
        self.lat0, self.lon0 = lat0, lon0
        self.kx = 111320.0 * math.cos(math.radians(lat0))
        self.ky = 110574.0

    def xy(self, lat, lon):
        return ((lon - self.lon0) * self.kx, (lat - self.lat0) * self.ky)

    def latlon(self, x, y):
        return (self.lat0 + y / self.ky, self.lon0 + x / self.kx)


def _seg_dist(p, a, b):
    ax, ay = a
    bx, by = b
    dx, dy = bx - ax, by - ay
    L = dx * dx + dy * dy
    t = 0.0 if L == 0 else max(0.0, min(1.0, ((p[0] - ax) * dx + (p[1] - ay) * dy) / L))
    return math.hypot(p[0] - (ax + t * dx), p[1] - (ay + t * dy))


def nearest_road(p, ways_xy):
    """Return (distance_m, way_index) of the closest road segment to point p (x, y)."""
    best = (float("inf"), -1)
    for i, pts in enumerate(ways_xy):
        for a, b in zip(pts, pts[1:]):
            d = _seg_dist(p, a, b)
            if d < best[0]:
                best = (d, i)
    return best


def parse_maxspeed(v):
    """'60' -> 60, '40 mph' -> 64.4 km/h. Anything else (e.g. 'signals', 'IN:urban') -> None."""
    if not v:
        return None
    m = re.fullmatch(r"\s*(\d+(?:\.\d+)?)\s*(mph|km/h|kmh)?\s*", str(v))
    if not m:
        return None
    val = float(m.group(1)) * (1.609 if m.group(2) == "mph" else 1)
    return val if val > 0 else None

# ---------- loading ----------


def load_osm(path_or_dict):
    raw = path_or_dict if isinstance(path_or_dict, dict) else json.load(open(path_or_dict, encoding="utf-8"))
    roads = []
    for e in raw["roads"].get("elements", []):
        if e.get("type") == "way" and e.get("geometry"):
            t = e.get("tags", {})
            roads.append({"coords": [(g["lat"], g["lon"]) for g in e["geometry"]],
                          "highway": t.get("highway"), "maxspeed": t.get("maxspeed"), "ref": t.get("ref")})
    feats = []
    for e in raw["features"].get("elements", []):
        t = e.get("tags", {})
        ftype = classify(t)
        pos = e if "lat" in e else e.get("center")
        if ftype and pos:
            feats.append({"type": ftype, "lat": pos["lat"], "lon": pos["lon"],
                          "name": t.get("name") or t.get("name:en") or "", "osm": f'{e["type"]}/{e["id"]}'})
    return {"roads": roads, "features": feats, "meta": raw.get("meta", {}), "is_fake": bool(raw.get("meta", {}).get("is_fake"))}


def classify(tags):
    a, h = tags.get("amenity"), tags.get("highway")
    if a in ("school", "college", "marketplace", "hospital", "bus_station"):
        return a
    if a == "kindergarten":
        return "kindergarten"
    if h in ("bus_stop", "crossing", "traffic_signals"):
        return h
    if "traffic_calming" in tags:
        return "traffic_calming"
    if tags.get("place") in ("village", "hamlet"):
        return "settlement"
    return None

# ---------- suggestions ----------

CHECKS = {
    "school": ("Visit at school start/end time: do children cross the highway on foot? Is there a footpath?",
               "Zebra or raised crossing, school-zone signs and a lower speed limit, footpath/guard rail."),
    "college": ("Observe student crossing points and two-wheeler/bus stop activity at class timings.",
                "Marked crossing with advance signs, footpath, speed-calming before the gate."),
    "marketplace": ("Check roadside parking, hawkers and pedestrians spilling onto the carriageway.",
                    "Designated parking and vending zones, footpath, speed breakers/rumble strips."),
    "hospital": ("Check how patients and visitors cross; check ambulance access to the gate.",
                 "Signed pedestrian crossing, signal or median refuge, keep gate frontage clear."),
    "bus_stop": ("Check whether buses stop on the carriageway and where passengers cross to board.",
                 "Bus bay off the carriageway, shelter, a crossing close to the stop."),
    "kindergarten": ("Visit at drop-off/pick-up: how do small children and parents reach the gate from the road?",
                     "Set-back drop-off area, fenced footpath, crossing with a lower speed limit."),
    "settlement": ("Check where villagers cross the highway (shops, wells, fields, bus stop) and whether there is a footpath.",
                   "Village-entry signs and calming (rumble strips, speed limit), a crossing at the main footpath."),
}


def suggestions(counts, protection, speed_kmh):  # noqa: E501
    checks, fixes = [], []
    for t in ("school", "kindergarten", "college", "marketplace", "hospital", "bus_stop", "settlement"):
        if counts.get(t):
            c, f = CHECKS[t]
            checks.append(f"{LABELS[t]}: {c}")
            fixes.append(f"{LABELS[t]}: {f}")
    nm = [LABELS[t] for t in PROTECTION_TYPES if protection[t] == "not mapped"]
    if nm:
        checks.append("On site, confirm whether these exist (they are NOT MAPPED in OpenStreetMap, which is "
                      "not the same as absent): " + ", ".join(nm) + ".")
    if protection["traffic_calming"] == "not mapped" and speed_kmh >= 60:
        fixes.append("Advance warning signs, rumble strips and speed-limit enforcement before the spot.")
    if all(protection[t] == "not mapped" for t in PROTECTION_TYPES):
        fixes.append("Also add any crossings/signals you find to OpenStreetMap so the next ranking improves.")
    return checks, fixes

# ---------- main ----------


def _prepare(data):
    """Projection, road geometry and each feature's distance to the road. Computed once per dataset (it does not
    depend on the scoring parameters), which makes re-scoring under many parameter sets fast."""
    c = data.get("_cache")
    if c is None:
        roads = data["roads"]
        proj = make_proj(roads)
        ways_xy = [[proj.xy(*p) for p in r["coords"]] for r in roads]
        feats = []
        for f in data["features"]:
            xy = proj.xy(f["lat"], f["lon"])
            d, _ = nearest_road(xy, ways_xy) if f["type"] not in PROTECTION_TYPES else (None, None)
            feats.append(dict(f, xy=xy, road_dist=d))
        c = data["_cache"] = (proj, ways_xy, feats)
    return c


def compute_spots(data, params=None):
    P = params or make_params()
    W = P["weights"]
    roads = data["roads"]
    if not roads:
        return []
    proj, ways_xy, feats = _prepare(data)
    people, prot = [], []
    for f in feats:
        if f["type"] in W:
            if f["road_dist"] <= P["people_radius"]:
                people.append(f)
        elif f["type"] in PROTECTION_TYPES:
            prot.append(f)

    # optional: fold an opposite-direction twin of a named bus stop into its first copy (counted once, still listed)
    if P.get("merge_stops"):
        kept = []
        for f in people:
            key = stop_name_key(f["name"]) if f["type"] == "bus_stop" else ""
            twin = next((k for k in kept if key and k["type"] == "bus_stop" and stop_name_key(k["name"]) == key
                         and math.dist(k["xy"], f["xy"]) <= P["merge_stop_m"]), None)
            if twin:
                twin.setdefault("twins", []).append(f)
            else:
                kept.append(dict(f))
        people = kept

    # single-linkage clustering of people-places within CLUSTER_RADIUS_M
    parent = list(range(len(people)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    for i in range(len(people)):
        for j in range(i + 1, len(people)):
            if math.dist(people[i]["xy"], people[j]["xy"]) <= P["cluster_radius"]:
                parent[find(i)] = find(j)
    groups = {}
    for i, p in enumerate(people):
        groups.setdefault(find(i), []).append(p)

    spots = []
    for members in groups.values():
        cx = sum(m["xy"][0] for m in members) / len(members)
        cy = sum(m["xy"][1] for m in members) / len(members)
        counts = {}
        for m in members:
            counts[m["type"]] = counts.get(m["type"], 0) + 1
        exposure = sum(W[t] * min(n, P["max_per_type"]) for t, n in counts.items())

        memo = data.setdefault("_centroid_road", {})
        ck = (round(cx), round(cy))
        if ck not in memo:
            memo[ck] = nearest_road((cx, cy), ways_xy)[1]
        road = roads[memo[ck]]
        tagged = parse_maxspeed(road["maxspeed"])
        if tagged is not None:
            speed, basis = tagged, "tagged"
        else:
            speed, basis = P["assumed_speed"].get(road["highway"], 65), "assumed"
        speed_factor = speed / 100

        protection = {}
        for t in PROTECTION_TYPES:
            near = [p for p in prot if p["type"] == t and math.dist(p["xy"], (cx, cy)) <= P["protection_radius"]]
            protection[t] = f"{len(near)} within {P['protection_radius']} m" if near else "not mapped"
        protected = any(v != "not mapped" for v in protection.values())
        pf = P["protection_factor"] if protected else 1.0

        lat, lon = proj.latlon(cx, cy)
        checks, fixes = suggestions(counts, protection, speed)
        spots.append({
            "lat": lat, "lon": lon, "score": round(exposure * speed_factor * pf, 3), "exposure": exposure,
            "speed_kmh": round(speed), "speed_basis": basis, "speed_factor": round(speed_factor, 2),
            "protection_factor": pf, "protection": protection, "counts": counts,
            "min_road_dist_m": round(min([m["road_dist"] for m in members] + [t["road_dist"] for m in members for t in m.get("twins", [])]), 1),
            "places": [{"type": m["type"], "name": m["name"], "lat": m["lat"], "lon": m["lon"], "osm": m["osm"]}
                       for m in members]
                      + [{"type": t["type"], "name": t["name"], "lat": t["lat"], "lon": t["lon"], "osm": t["osm"],
                          "merged": True} for m in members for t in m.get("twins", [])],
            "checks": checks, "fixes": fixes})
    # ties: higher exposure first, then the spot whose nearest place is closest to the carriageway (a judgement,
    # not a calibrated rule), then position, so equal scores never fall back on arbitrary input order
    spots.sort(key=lambda s: (-s["score"], -s["exposure"], s["min_road_dist_m"], s["lat"], s["lon"]))
    for i, s in enumerate(spots, 1):
        s["rank"] = i
    return spots


def road_sample_points(roads, proj, step_m=50, dedupe=True):
    """Points spaced ~step_m along the roads (x, y in metres), for length-based shares.

    NH 32 is partly mapped as two parallel carriageways. With dedupe=True a point is dropped when a point
    from a *different* way is already within step_m, so a divided road is counted once, not twice.
    """
    pts, grid = [], {}
    for wi, r in enumerate(roads):
        xy = [proj.xy(*p) for p in r["coords"]]
        for a, b in zip(xy, xy[1:]):
            n = max(1, int(math.dist(a, b) // step_m))
            for k in range(n):
                p = (a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n)
                if dedupe:
                    cx, cy = int(p[0] // step_m), int(p[1] // step_m)
                    if any(w != wi and math.dist(p, q) <= step_m
                           for dx in (-1, 0, 1) for dy in (-1, 0, 1) for w, q in grid.get((cx + dx, cy + dy), ())):
                        continue
                    grid.setdefault((cx, cy), []).append((wi, p))
                pts.append(p)
    return pts


def make_proj(roads):
    allpts = [p for r in roads for p in r["coords"]]
    return Proj(sum(p[0] for p in allpts) / len(allpts), sum(p[1] for p in allpts) / len(allpts))


def road_summary(data, step_m=50, params=None):
    """Road length (km, divided road counted once) and the share of it with a mapped people-place nearby."""
    P = params or make_params()
    roads = data["roads"]
    if not roads:
        return {"road_km": 0.0, "covered_share": 0.0}
    proj = make_proj(roads)
    pts = road_sample_points(roads, proj, step_m)
    people = [proj.xy(f["lat"], f["lon"]) for f in data["features"] if f["type"] in P["weights"]]
    covered = sum(any(math.dist(p, q) <= P["people_radius"] for q in people) for p in pts)
    return {"road_km": len(pts) * step_m / 1000, "covered_share": covered / len(pts) if pts else 0.0}


def load_field_checks(path="data/field_checks.csv"):
    """On-site observations, keyed by the OSM id of any place in the spot (columns: osm, checked_on, observer,
    crossing_on_site, footpath_on_site, notes; yes/no/unknown). Returns {osm_id: row}. Empty if no file/rows."""
    import csv
    import os
    if not os.path.exists(path):
        return {}
    with open(path, newline="", encoding="utf-8") as f:
        return {r["osm"].strip(): r for r in csv.DictReader(f) if r.get("osm", "").strip()}


def field_check_for(spot, checks):
    for p in spot["places"]:
        if p["osm"] in checks:
            return checks[p["osm"]]
    return None


def inspection_sheet(s, is_fake=False):
    """Plain-text site sheet for one spot, for printing or sharing with an inspection team."""
    lines = []
    if is_fake:
        lines += ["*** FAKE DEMO DATA - NOT A REAL LOCATION ***", ""]
    lines += [f"SpeedSpot inspection sheet - spot #{s['rank']}",
              f"Location: {s['lat']:.5f}, {s['lon']:.5f}",
              f"Map: https://www.openstreetmap.org/?mlat={s['lat']:.5f}&mlon={s['lon']:.5f}#map=18/{s['lat']:.5f}/{s['lon']:.5f}",
              f"Score {s['score']} = exposure {s['exposure']} x speed {s['speed_factor']} "
              f"({s['speed_kmh']} km/h, {s['speed_basis']}) x protection {s['protection_factor']}",
              "", "Mapped people-places:"]
    lines += [f"  - {LABELS[p['type']]}: {p['name'] or '(unnamed)'} [osm {p['osm']}]" for p in s["places"]]
    lines += ["", "Mapped protection within 100 m (not mapped != absent):"]
    lines += [f"  - {LABELS[t]}: {s['protection'][t]}" for t in PROTECTION_TYPES]
    lines += ["", "Site checks:"] + [f"  [ ] {c}" for c in s["checks"]]
    lines += ["", "Possible fixes:"] + [f"  - {f}" for f in s["fixes"]]
    lines += ["", "Observed on site (date, inspector, notes):", "", "",
              "Data: (c) OpenStreetMap contributors, ODbL. Suggestions are prompts, not engineering designs."]
    return "\n".join(lines)


# ---------- tie groups and corridor profile (for the UI) ----------
def tie_groups(spots):
    """Runs of consecutive spots with exactly equal score: [(first_rank, last_rank, score)]. Their order inside the
    group comes from a judgement-based tie-break, so they should be inspected as a group."""
    out, i = [], 0
    while i < len(spots):
        j = i
        while j + 1 < len(spots) and spots[j + 1]["score"] == spots[i]["score"]:
            j += 1
        if j > i:
            out.append((spots[i]["rank"], spots[j]["rank"], spots[i]["score"]))
        i = j + 1
    return out


def corridor_profile(data, spots, params=None):
    """Position of each spot along the corridor (km, straight-line axis; the start is the north end, or the west end
    for an east-west road) and the stretches where a people-place is mapped within the people radius.
    Used for the corridor strip; it is a schematic, not a road chainage."""
    P = params or make_params()
    if not data["roads"] or not spots:
        return None
    proj, ways_xy, feats = _prepare(data)
    pts = [p for w in ways_xy for p in w]
    n = len(pts)
    mx, my = sum(p[0] for p in pts) / n, sum(p[1] for p in pts) / n
    sxx = sum((p[0] - mx) ** 2 for p in pts)
    syy = sum((p[1] - my) ** 2 for p in pts)
    sxy = sum((p[0] - mx) * (p[1] - my) for p in pts)
    ang = 0.5 * math.atan2(2 * sxy, sxx - syy)
    u = (math.cos(ang), math.sin(ang))
    if u[1] > 1e-9 or (abs(u[1]) <= 1e-9 and u[0] < 0):
        u = (-u[0], -u[1])  # increasing t runs north to south (or west to east)
    t_of = lambda p: p[0] * u[0] + p[1] * u[1]
    ts = [t_of(p) for p in pts]
    t0, t1 = min(ts), max(ts)
    km = lambda t: (t - t0) / 1000
    W = P["weights"]
    iv = sorted((max(0.0, km(t_of(f["xy"]) - P["people_radius"])), min((t1 - t0) / 1000, km(t_of(f["xy"]) + P["people_radius"])))
                for f in feats if f["type"] in W and f["road_dist"] <= P["people_radius"])
    merged = []
    for a, b in iv:
        if merged and a <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], b)
        else:
            merged.append([a, b])
    return {"length_km": (t1 - t0) / 1000, "covered": merged,
            "spots": [{"rank": s["rank"], "score": s["score"], "km": km(t_of(proj.xy(s["lat"], s["lon"])))} for s in spots]}
