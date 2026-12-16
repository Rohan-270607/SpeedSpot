import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import pytest
import score

M = 1 / 110574  # degrees of latitude per metre (road runs along lat=0, so +lat = north of road)


def way(highway="trunk", maxspeed=None, lon0=0.0, lon1=0.05):
    return {"coords": [(0.0, lon0), (0.0, lon1)], "highway": highway, "maxspeed": maxspeed, "ref": "T"}


def feat(t, lon, north_m=0.0):
    return {"type": t, "lat": north_m * M, "lon": lon, "name": "", "osm": "x"}


def spots(features, roads=None):
    return score.compute_spots({"roads": roads or [way()], "features": features})


def test_parse_maxspeed():
    assert score.parse_maxspeed("60") == 60
    assert score.parse_maxspeed("40 mph") == pytest.approx(64.36, abs=0.1)
    assert score.parse_maxspeed("signals") is None
    assert score.parse_maxspeed(None) is None


def test_people_place_beyond_150m_ignored():
    assert spots([feat("school", 0.01, 160)]) == []
    assert len(spots([feat("school", 0.01, 140)])) == 1


def test_exposure_caps_at_two_per_type():
    s = spots([feat("school", 0.010 + i * 0.0002) for i in range(4)])
    assert len(s) == 1 and s[0]["exposure"] == 2 * 3
    assert s[0]["counts"]["school"] == 4


def test_exposure_sums_weights():
    s = spots([feat("school", 0.01), feat("hospital", 0.0101), feat("bus_stop", 0.0102)])
    assert s[0]["exposure"] == 3 + 1 + 2


def test_clustering_250m():
    # 0.002 deg lon ~ 222 m -> same spot; 0.004 ~ 443 m -> separate spots
    assert len(spots([feat("school", 0.010), feat("school", 0.012)])) == 1
    assert len(spots([feat("school", 0.010), feat("school", 0.014)])) == 2


def test_single_linkage_chain():
    s = spots([feat("school", 0.010), feat("bus_stop", 0.012), feat("hospital", 0.014)])
    assert len(s) == 1


def test_speed_tagged_and_assumed():
    t = spots([feat("school", 0.01)], [way(maxspeed="50")])[0]
    assert (t["speed_kmh"], t["speed_basis"], t["speed_factor"]) == (50, "tagged", 0.5)
    a = spots([feat("school", 0.01)], [way("trunk")])[0]
    assert (a["speed_kmh"], a["speed_basis"]) == (80, "assumed")
    p = spots([feat("school", 0.01)], [way("primary")])[0]
    assert (p["speed_kmh"], p["speed_basis"]) == (65, "assumed")


def test_protection_halves_score():
    base = spots([feat("school", 0.01)])[0]
    prot = spots([feat("school", 0.01), feat("crossing", 0.0105, 5)])[0]  # ~55 m away
    assert prot["score"] == pytest.approx(base["score"] / 2)
    assert prot["protection"]["crossing"] != "not mapped"


def test_protection_beyond_100m_does_not_count():
    s = spots([feat("school", 0.01), feat("traffic_calming", 0.012)])[0]  # ~220 m away
    assert s["protection_factor"] == 1.0


def test_not_mapped_wording():
    s = spots([feat("school", 0.01)])[0]
    assert all(v == "not mapped" for v in s["protection"].values())
    text = " ".join(s["checks"]).lower()
    assert "not mapped" in text and "no crossing" not in text


def test_score_formula_and_ranking():
    s = spots([feat("school", 0.01), feat("marketplace", 0.03), feat("bus_stop", 0.03001)],
              [way(maxspeed="80", lon1=0.05)])
    assert [x["rank"] for x in s] == [1, 2]
    assert s[0]["exposure"] == 5 and s[0]["score"] == pytest.approx(5 * 0.8)
    assert s[1]["score"] == pytest.approx(3 * 0.8)


def test_suggestions_follow_contents():
    s = spots([feat("school", 0.01)])[0]
    assert any("School" in c for c in s["checks"]) and not any("Hospital" in c for c in s["checks"])


def test_fake_data_flagged():
    import fake_data
    d = fake_data.load_fake()
    assert d["is_fake"] and score.compute_spots(d)


def test_road_summary_coverage():
    d = {"roads": [way(lon1=0.01)], "features": [feat("school", 0.005)]}  # ~1.1 km road, place mid-way
    r = score.road_summary(d)
    assert r["road_km"] == pytest.approx(1.11, abs=0.06)
    assert r["covered_share"] == pytest.approx(300 / 1110, abs=0.06)


def test_inspection_sheet_marks_fake_and_not_mapped():
    s = spots([feat("school", 0.01)])[0]
    assert "not mapped" in score.inspection_sheet(s)
    assert "FAKE" in score.inspection_sheet(s, is_fake=True)


# ---------- merge option and tie-break ----------
def stop(lon, north_m, name, i):
    return {"type": "bus_stop", "lat": north_m * M, "lon": lon, "name": name, "osm": f"node/{i}"}


def test_stop_name_key_ignores_direction_note():
    assert score.stop_name_key("Maruvathur bus stop ( towards Chennai)") == score.stop_name_key("Maruvathur Bus Stop")
    assert score.stop_name_key("") == ""


def run(feats, **over):
    return score.compute_spots({"roads": [way()], "features": feats}, score.make_params(**over))


def test_merge_off_by_default_counts_both_stops():
    f = [stop(0.0100, 10, "Alpha bus stop", 1), stop(0.0105, -10, "Alpha bus stop (towards X)", 2)]
    assert run(f)[0]["exposure"] == 4


def test_merge_counts_named_twin_once_and_still_lists_it():
    f = [stop(0.0100, 10, "Alpha bus stop", 1), stop(0.0105, -10, "Alpha bus stop (towards X)", 2)]
    s = run(f, merge_stops=True)[0]
    assert s["exposure"] == 2
    assert len(s["places"]) == 2 and sum(bool(p.get("merged")) for p in s["places"]) == 1


def test_merge_needs_same_name_and_closeness():
    other = [stop(0.0100, 10, "Alpha bus stop", 1), stop(0.0105, -10, "Beta bus stop", 2)]
    assert run(other, merge_stops=True)[0]["exposure"] == 4  # different names
    unnamed = [stop(0.0100, 10, "", 1), stop(0.0105, -10, "", 2)]
    assert run(unnamed, merge_stops=True)[0]["exposure"] == 4  # unnamed are never merged
    far = [stop(0.0100, 10, "Alpha", 1), stop(0.0100 + 120 / 111320, -10, "Alpha", 2)]
    assert run(far, merge_stops=True)[0]["exposure"] == 4  # 120 m apart


def test_ties_break_by_exposure_then_distance_to_road():
    # equal score (both one school = 3 x 0.8); the closer-to-road school ranks first regardless of input order
    far, near = feat("school", 0.0100, 120), feat("school", 0.0300, 20)
    for order in ([far, near], [near, far]):
        r = run(order)
        assert r[0]["score"] == r[1]["score"]
        assert r[0]["min_road_dist_m"] < r[1]["min_road_dist_m"]


# ---------- tie groups, corridor profile, dossier ----------
def test_tie_groups_finds_equal_score_runs():
    sp = [{"rank": 1, "score": 3.0}, {"rank": 2, "score": 2.0}, {"rank": 3, "score": 2.0}, {"rank": 4, "score": 1.0}]
    assert score.tie_groups(sp) == [(2, 3, 2.0)]
    assert score.tie_groups(sp[:2]) == []


def test_corridor_profile_positions_and_coverage():
    data = {"roads": [way()], "features": [feat("school", 0.0100), feat("hospital", 0.0400)]}
    sp = score.compute_spots(data)
    cp = score.corridor_profile(data, sp)
    assert 5.4 < cp["length_km"] < 5.7  # 0.05 degrees of longitude at the equator
    by = {s["rank"]: s["km"] for s in cp["spots"]}
    assert abs(by[1] - 1.11) < 0.05 and abs(by[2] - 4.45) < 0.05  # west to east
    assert len(cp["covered"]) == 2 and all(0.25 < b - a < 0.35 for a, b in cp["covered"])  # +/-150 m each


def test_dossier_is_honest_and_escaped():
    import dossier
    f = [dict(feat("school", 0.0100), name="<b>X</b> School")]
    data = {"roads": [way()], "features": f, "meta": {}, "is_fake": False}
    s = score.compute_spots(data)[0]
    h = dossier.build(s, data)
    assert "not mapped" in h and "&lt;b&gt;X&lt;/b&gt;" in h and "<b>X</b> School" not in h
    assert "no crossing" not in h.lower() and "<svg" in h
    data["is_fake"] = True
    assert "FAKE DEMO DATA" in dossier.build(s, data)
