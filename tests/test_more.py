import csv
import math
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import pytest

import add_crash
import fake_data
import score
import sensitivity
import validate  # noqa: F401  (import check)
from test_score import feat, spots, way, M


def test_classify_core_and_extended():
    assert score.classify({"amenity": "school"}) == "school"
    assert score.classify({"highway": "bus_stop"}) == "bus_stop"
    assert score.classify({"traffic_calming": "bump"}) == "traffic_calming"
    assert score.classify({"amenity": "kindergarten"}) == "kindergarten"
    assert score.classify({"place": "village"}) == "settlement"
    assert score.classify({"shop": "bakery"}) is None


def test_extended_types_ignored_unless_enabled():
    d = {"roads": [way()], "features": [feat("kindergarten", 0.01), feat("settlement", 0.03)]}
    assert score.compute_spots(d) == []
    ext = score.compute_spots(d, score.make_params(extended=True))
    assert len(ext) == 2 and {s["exposure"] for s in ext} == {3, 2}


def test_params_change_results():
    d = {"roads": [way()], "features": [feat("school", 0.01), feat("school", 0.0125)]}  # ~277 m apart
    assert len(score.compute_spots(d)) == 2
    assert len(score.compute_spots(d, score.make_params(cluster_radius=400))) == 1
    assert score.compute_spots(d, score.make_params(weights={"school": 5}))[0]["exposure"] == 5
    # defaults are not mutated by overrides
    assert score.WEIGHTS["school"] == 3


def test_divided_road_counted_once():
    a = {"coords": [(0.0, 0.0), (0.0, 0.02)], "highway": "trunk", "maxspeed": None, "ref": "T"}
    b = {"coords": [(0.0002, 0.0), (0.0002, 0.02)], "highway": "trunk", "maxspeed": None, "ref": "T"}  # ~22 m apart
    proj = score.make_proj([a, b])
    both = len(score.road_sample_points([a, b], proj, 50))
    one = len(score.road_sample_points([a], proj, 50))
    raw = len(score.road_sample_points([a, b], proj, 50, dedupe=False))
    assert raw == 2 * one and one <= both <= one + 2


def test_sensitivity_runs_and_is_stable_for_obvious_winner():
    d = {"roads": [way(lon1=0.1)],
         "features": [feat("school", 0.01), feat("school", 0.0101), feat("marketplace", 0.0102),
                      feat("bus_stop", 0.05), feat("hospital", 0.08)]}
    for i, f in enumerate(d["features"]):
        f["osm"] = f"node/{i}"  # sensitivity identifies spots by OSM id, so ids must be unique
    r = sensitivity.analyse(d, top=2)
    assert r["runs"] == 810 and r["rows"][0]["base_rank"] == 1
    assert r["stability"][1] == 1.0


def test_field_checks(tmp_path):
    p = tmp_path / "f.csv"
    p.write_text("osm,checked_on,observer,crossing_on_site,footpath_on_site,notes\nnode/9,2026-01-01,Tester,yes,no,ok\n")
    chk = score.load_field_checks(str(p))
    s = {"places": [{"osm": "node/9"}]}
    assert score.field_check_for(s, chk)["crossing_on_site"] == "yes"
    assert score.field_check_for({"places": [{"osm": "node/1"}]}, chk) is None
    assert score.load_field_checks(str(tmp_path / "missing.csv")) == {}


def test_real_files_have_no_invented_crashes():
    rows = list(csv.DictReader(open(ROOT / "data" / "crashes.csv", encoding="utf-8")))
    for r in rows:  # any row present must be complete and sourced
        assert r["source_url"].startswith("http") and r["date"]


def test_wilson_and_binomial():
    lo, hi = validate.wilson(5, 10)
    assert lo < 0.5 < hi and 0.23 < lo < 0.25 and 0.75 < hi < 0.77
    assert validate.binom_p_at_least(0, 10, 0.3) == pytest.approx(1.0)
    assert validate.binom_p_at_least(10, 10, 0.5) == pytest.approx(0.5 ** 10)


def test_add_crash_validation():
    rows = [{"lat": "12.43", "lon": "79.83", "date": "2025-01-01", "source_url": "https://x.test/a"}]
    osm = str(ROOT / "data" / "osm.json")
    ok = {"lat": "12.5", "lon": "79.9", "date": "2025-02-01", "source_url": "https://x.test/b"}
    assert add_crash.problems(ok, rows, osm)[0] == []
    assert any("YYYY" in e for e in add_crash.problems(dict(ok, date="01/02/2025"), rows, osm)[0])
    assert any("http" in e for e in add_crash.problems(dict(ok, source_url="rumour"), rows, osm)[0])
    assert any("future" in e for e in add_crash.problems(dict(ok, date="2999-01-01"), rows, osm)[0])
    assert any("duplicate" in e for e in add_crash.problems(rows[0], rows, osm)[0])
    assert add_crash.problems({"lat": "abc", "lon": "1"}, rows, osm)[1] is None


def test_validate_end_to_end(tmp_path):
    """Crash rows put exactly on the top spot must count as hits (synthetic file, never saved in data/)."""
    d = score.load_osm(ROOT / "data" / "osm.json")
    top = score.compute_spots(d)[0]
    f = tmp_path / "c.csv"
    f.write_text(f"lat,lon,date,source_url\n{top['lat']},{top['lon']},2025-01-01,https://example.test/fake-test-row\n")
    out = subprocess.run([sys.executable, str(ROOT / "validate.py"), "--area", "gst", "--crashes", str(f)], cwd=ROOT,
                         capture_output=True, text=True).stdout
    assert "Crashes: 1; within 300 m of a top spot: 1" in out and "Caution" in out


def test_app_smoke_real_fake_and_extended():
    from streamlit.testing.v1 import AppTest
    at = AppTest.from_file(str(ROOT / "app.py"), default_timeout=90).run()
    assert not at.exception
    assert not at.warning  # real data, no fake/extended warning
    at.sidebar.toggle[0].set_value(True).run()
    assert not at.exception and any("FAKE" in w.value for w in at.warning)


def test_place_level_rows_use_wider_radius_and_snap(tmp_path):
    d = score.load_osm(ROOT / "data" / "osm.json")
    top = score.compute_spots(d)[0]
    osm = str(ROOT / "data" / "osm.json")
    # a point about 1.1 km off the top spot: a miss at 300 m (exact) but a hit at 1500 m (village)
    f = tmp_path / "c.csv"
    f.write_text("lat,lon,date,source_url,place,precision,date_basis\n"
                 f"{top['lat'] + 0.01},{top['lon']},2025-01-01,https://example.test/fake-a,x,exact,crash\n"
                 f"{top['lat'] + 0.01},{top['lon']},2025-01-01,https://example.test/fake-b,y,village,crash\n")
    out = subprocess.run([sys.executable, str(ROOT / "validate.py"), "--area", "gst", "--crashes", str(f)], cwd=ROOT,
                         capture_output=True, text=True).stdout
    assert "Crashes: 1; within 300 m of a top spot: 0" in out
    assert "to a village: 1; within 1500 m of a top spot: 1" in out
    lat, lon = add_crash.snap(top["lat"] + 0.02, top["lon"] + 0.02, osm)
    proj = score.make_proj(d["roads"])
    ways = [[proj.xy(*p) for p in r["coords"]] for r in d["roads"]]
    assert score.nearest_road(proj.xy(lat, lon), ways)[0] < 2


def test_add_crash_precision_checks():
    osm = str(ROOT / "data" / "osm.json")
    ok = {"lat": "12.5", "lon": "79.9", "date": "2025-02-01", "source_url": "https://x.test/b"}
    assert any("precision" in e for e in add_crash.problems(dict(ok, precision="roughly"), [], osm)[0])
    assert any("date_basis" in e for e in add_crash.problems(dict(ok, date_basis="guess"), [], osm)[0])
    assert add_crash.problems(dict(ok, precision="village", date_basis="article"), [], osm)[0] == []


def test_real_crash_rows_are_labelled_and_sourced():
    rows = list(csv.DictReader(open(ROOT / "data" / "crashes.csv", encoding="utf-8")))
    for r in rows:
        assert r["precision"] in validate.TIER_RADIUS and r["date_basis"] in ("crash", "article")
        assert r["place"] and r["source_url"].startswith("http")


# ---- stretch-level check (segments.py) ----
import segments  # noqa: E402


class _Net:
    refs = {"A": 20.0}

    def locate(self, lat, lon):
        return "A", lat  # in these tests "lat" is simply the position along the highway


def test_spearman_and_midranks():
    assert segments.midranks([10, 20, 20, 30]) == [1.0, 2.5, 2.5, 4.0]
    assert segments.spearman([1, 2, 3, 4], [10, 20, 30, 40]) == pytest.approx(1.0)
    assert segments.spearman([1, 2, 3, 4], [4, 3, 2, 1]) == pytest.approx(-1.0)
    assert segments.spearman([1, 1, 1], [1, 2, 3]) is None  # no variation


def test_stretch_check_detects_agreement_and_chance():
    spots = [{"ref": "A", "rank": 1, "score": 3.0, "km": 2.0}, {"ref": "A", "rank": 2, "score": 2.0, "km": 12.0}]
    near = segments.stretch_check(_Net(), spots, [("A", 1.5), ("A", 2.5), ("A", 12.5), ("A", 11.0)], 5, perms=500)
    assert near["bins"] == 4 and near["bins_with_spot"] == 2 and near["in_spot_bins"] == 4
    assert near["rho"] > 0.5
    far = segments.stretch_check(_Net(), spots, [("A", 7.0), ("A", 8.0), ("A", 17.0), ("A", 18.0)], 5, perms=500)
    assert far["in_spot_bins"] == 0 and far["rho"] < 0


def test_stretches_are_per_highway():
    class Two:
        refs = {"A": 10.0, "B": 10.0}
    spots = [{"ref": "A", "rank": 1, "score": 1.0, "km": 1.0}]
    r = segments.stretch_check(Two(), spots, [("B", 1.0), ("B", 2.0), ("A", 1.5)], 5, perms=100)
    assert r["bins"] == 4 and r["in_spot_bins"] == 1  # a crash at km 1 of B is not in A's spot stretch


def test_near_share_and_blackspot_rows():
    spots = [{"ref": "A", "rank": 1, "score": 1.0, "km": 5.0}]
    assert segments.near_share(_Net(), spots, near_km=2.0) == pytest.approx(4.1 / 20.1, abs=0.03)
    rows = segments.blackspot_rows(_Net(), spots, [{"name": "x", "lat": 6.0, "lon": 0, "precision": "village"}],
                                   [("A", 5.5), ("A", 15.0)], near_km=3)
    assert rows[0]["nearest_rank"] == 1 and rows[0]["nearest_km_away"] == pytest.approx(1.0) and rows[0]["crashes_within"] == 1


def test_network_covers_each_highway_and_segments_cli():
    d = score.load_osm(ROOT / "data" / "osm.json")
    net = segments.Network(d)
    assert set(net.refs) == {"NH 32"} and 50 < net.refs["NH 32"] < 90
    assert net.locate(12.68, 79.98)[1] < net.locate(12.23, 79.65)[1]  # Chengalpattu is the north end, Tindivanam the south
    out = subprocess.run([sys.executable, str(ROOT / "segments.py"), "--area", "gst", "--perms", "200"], cwd=ROOT,
                         capture_output=True, text=True)
    assert out.returncode == 0 and "black spots" in out.stdout and "Caution: four stretch sizes" in out.stdout


def test_blackspots_are_sourced():
    rows = list(csv.DictReader(open(ROOT / "data" / "blackspots.csv", encoding="utf-8")))
    assert rows and all(r["source_url"].startswith("http") and r["precision"] in validate.TIER_RADIUS for r in rows)


# ---- study areas (Chennai network) ----
import areas  # noqa: E402


def test_areas_point_at_existing_or_documented_files():
    assert areas.DEFAULT_AREA in areas.AREAS
    for key, a in areas.AREAS.items():
        assert len(a["bbox"]) == 4 and a["bbox"][0] < a["bbox"][2] and a["bbox"][1] < a["bbox"][3]
        assert a["osm"].startswith("data/") and a["crashes"].startswith("data/")
        assert (ROOT / a["crashes"]).exists()  # the crash file always exists (possibly header-only)


def test_road_label_and_network_profile_on_chennai_data():
    assert score.road_label("NH48") == "NH 48" and score.road_label("nh 48;NH 44") == "NH 48"
    assert score.road_label(None) == "Unnamed road"
    p = ROOT / "data" / "osm_chennai.json"
    if not p.exists():
        pytest.skip("Chennai snapshot not fetched")
    d = score.load_osm(p)
    spots = score.compute_spots(d)
    net = score.network_profile(d, spots)
    assert len(net) >= 3
    assert sum(len(c["spots"]) for c in net) == len(spots)  # every spot sits on exactly one highway
    assert all(c["ref"].startswith("NH ") and c["length_km"] > 5 for c in net)
    assert min(sp["rank"] for sp in net[0]["spots"]) == 1  # sorted by best rank


def test_app_area_switch_smoke():
    from streamlit.testing.v1 import AppTest
    at = AppTest.from_file(str(ROOT / "app.py"), default_timeout=120).run()
    assert not at.exception
    sel = [s for s in at.sidebar.selectbox if s.label == "Study area"]
    if sel and len(sel[0].options) > 1:
        other = [o for o in sel[0].options if o != sel[0].value][0]
        sel[0].set_value(other).run()
        assert not at.exception


def test_grid_nearest_road_matches_exhaustive_search():
    import random
    rng = random.Random(7)
    ways = [[(rng.uniform(-5000, 5000), rng.uniform(-5000, 5000)) for _ in range(rng.randint(2, 6))] for _ in range(40)]
    ways.append(list(ways[0]))  # a duplicate way: equal distances must resolve to the lower index, as before

    def brute(p):
        best = (float("inf"), -1)
        for i, pts in enumerate(ways):
            for a, b in zip(pts, pts[1:]):
                d = score._seg_dist(p, a, b)
                if d < best[0]:
                    best = (d, i)
        return best
    for _ in range(300):
        p = (rng.uniform(-9000, 9000), rng.uniform(-9000, 9000))
        assert score.nearest_road(p, ways) == pytest.approx(brute(p))
    assert score.nearest_road((0, 0), []) == (float("inf"), -1)


def test_chennai_crash_rows_are_sourced_and_labelled():
    rows = list(csv.DictReader(open(ROOT / "data" / "crashes_chennai.csv", encoding="utf-8")))
    for r in rows:
        assert r["source_url"].startswith("http") or r.get("source", "").strip()  # a link, or at least the outlet
        assert r["precision"] in validate.TIER_RADIUS and r["date_basis"] in ("crash", "article") and r["place"]
        assert (ROOT / "data" / "crashes_chennai.csv").exists()
