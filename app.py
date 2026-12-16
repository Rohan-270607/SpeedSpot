"""SpeedSpot Streamlit app: ranked highway spots where fast traffic meets people."""
import base64
import csv
import html
import io
from pathlib import Path

import folium
import streamlit as st

import fake_data
from areas import AREAS, DEFAULT_AREA
import score
import dossier
import sensitivity

ROOT = Path(__file__).parent
FIELD = ROOT / "data" / "field_checks.csv"
PROT_STYLE = {"crossing": ("#1F7A6D", "Crossing"), "traffic_signals": ("#1F7A6D", "Signals"),
              "traffic_calming": ("#1F7A6D", "Calming")}
RED, INK, MUTE, RULE = "#B23A1E", "#1B1C1A", "#474744", "#D4D1CA"
NAVY, TEAL, OCHRE, SKY = "#1F3A5F", "#1F7A6D", "#B7791F", "#E8EEF4"
E = html.escape

st.set_page_config(page_title="SpeedSpot · inspection priorities", page_icon=":material/speed:", layout="wide")

CSS = """<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600&family=Source+Serif+4:wght@600&display=swap');
html, body, .stApp, .stMarkdown, button, input {font-family:'Inter',system-ui,sans-serif;}
[data-testid="stIconMaterial"], .material-symbols-rounded {font-family:'Material Symbols Rounded' !important;}
.block-container {padding-top:1.4rem; max-width:1500px;}
h1,h2,h3,h4,h5 {font-family:'Source Serif 4',Georgia,serif !important; font-weight:600 !important; letter-spacing:-.2px;}
[data-testid="stSidebar"] {border-right:1px solid #D4D1CA;}
[data-testid="stHeader"] {background:transparent;}
.masthead {display:flex; align-items:baseline; justify-content:space-between; gap:16px; flex-wrap:wrap;
  border-bottom:1px solid #D4D1CA; padding-bottom:8px;}
.masthead h1 {font-family:'Source Serif 4',Georgia,serif; font-size:28px; line-height:34px; margin:0; padding:0; font-weight:600; letter-spacing:-.3px;}
.masthead .tag {font-size:13px; color:#474744; margin-left:14px;}
.masthead .meta {font-size:12px; font-weight:500; color:#474744; letter-spacing:.2px; text-align:right;}
.summary {background:#F2F0ED; border-bottom:1px solid #D4D1CA; padding:9px 14px; margin:0 0 14px; font-size:14px;
  font-variant-numeric:tabular-nums; border-top:0;}
.warnbox {border:1px solid #1B1C1A; padding:9px 14px; margin:0 0 14px; font-size:13px; background:#FFEDE9;}
.warnbox b {color:#621000;}
.note {border-left:3px solid #1B1C1A; background:#F2F0ED; padding:9px 14px; margin:0 0 14px; font-size:13px; color:#1B1C1A;}
.lab {font-size:11px; font-weight:600; text-transform:uppercase; letter-spacing:.6px; color:#5E5E5C; margin:16px 0 4px;}
.rklist {list-style:none; margin:0; padding:0; border-top:1px solid #D4D1CA; border-bottom:1px solid #D4D1CA;
  font-variant-numeric:tabular-nums;}
.rklist li {display:flex; justify-content:space-between; gap:8px; padding:5px 10px; border-bottom:1px solid #E4E2DE; font-size:13px;}
.rklist li:last-child {border-bottom:0;}
.rklist li.on {background:#F2F0ED; font-weight:600;}
.rklist .n {color:#B23A1E; font-weight:600; display:inline-block; width:24px;}
.sheet h3 {font-size:20px; line-height:26px; margin:0 0 10px; padding:0;}
.sheet h3 .rk {color:#B23A1E; margin-right:6px;}
.sheet .coord {font-size:12px; color:#5E5E5C; margin:-6px 0 10px; font-variant-numeric:tabular-nums;}
table.kv {width:100%; border-collapse:collapse; border-top:1px solid #D4D1CA; border-bottom:1px solid #D4D1CA;
  font-variant-numeric:tabular-nums; font-size:13px;}
table.kv th {text-align:left; font-weight:400; color:#474744; padding:5px 8px 5px 0; border-bottom:1px solid #E4E2DE;}
table.kv td {text-align:right; padding:5px 0 5px 8px; border-bottom:1px solid #E4E2DE; font-weight:500;}
table.kv tr:last-child th, table.kv tr:last-child td {border-bottom:0;}
.nm {font-style:italic; color:#474744; font-weight:400;}
.sheet ul {margin:0; padding-left:18px; font-size:13px;} .sheet li {padding:1px 0;}
.sheet a, .foot a, .links a {color:#1B1C1A; text-decoration:underline; text-underline-offset:2px;}
.links {font-size:13px;}
.sheet p {font-size:13px; margin:2px 0;}
table.rk {width:100%; border-collapse:collapse; font-size:13px; font-variant-numeric:tabular-nums;}
table.rk th {text-align:left; font-size:11px; font-weight:600; text-transform:uppercase; letter-spacing:.5px; color:#474744;
  background:#F2F0ED; border-top:1px solid #1B1C1A; border-bottom:1px solid #1B1C1A; padding:8px 8px;}
table.rk td {border-bottom:1px solid #D4D1CA; padding:8px; vertical-align:top;}
table.rk td.rank {color:#B23A1E; font-weight:600; width:48px;}
table.rk .small {font-size:12px; color:#5E5E5C;}
.foot {font-size:12px; color:#5E5E5C; margin-top:28px; border-top:1px solid #D4D1CA; padding-top:10px;}
[data-baseweb="tab-list"] {gap:24px; border-bottom:1px solid #D4D1CA;}
[data-baseweb="tab"] {padding-left:0; padding-right:0; font-weight:600;}
[data-testid="stSegmentedControl"] button {border-radius:0 !important;}
.stButton button, .stDownloadButton button {border-radius:0; border:1px solid #1B1C1A; background:#1B1C1A; color:#fff; font-weight:600;}
.stDownloadButton button:hover, .stButton button:hover {background:#474744; border-color:#474744; color:#fff;}
.masthead {background:#1F3A5F; color:#FAF8F4; padding:14px 20px; border-bottom:3px solid #B23A1E; border-top:0; margin-bottom:0;}
.masthead h1 {color:#FAF8F4;} .masthead .tag {color:#C9D4E3;} .masthead .meta {color:#C9D4E3;}
.summary {background:#E8EEF4; border-left:4px solid #1F3A5F; border-bottom:0; margin-top:10px;}
.summary b.r {color:#B23A1E;} .summary b.o {color:#B7791F;} .summary b.n {color:#1F3A5F;}
.note {background:#FBF1DC; border-left:3px solid #B7791F;}
.lab {color:#1F3A5F;}
.rklist {border-top:1px solid #1F3A5F;} .rklist li.on {background:#E8EEF4;}
.rklist li.tie {border-left:3px solid #B7791F;} .rklist .eq {color:#B7791F; font-weight:600; margin-left:4px;}
.nm {color:#B7791F; font-style:italic;} .ok {color:#1F7A6D; font-weight:600;}
.sheet a, .foot a, .links a {color:#1F3A5F;}
table.rk th {background:#E8EEF4; border-top:1px solid #1F3A5F; border-bottom:1px solid #1F3A5F; color:#1F3A5F;}
.stDownloadButton button, .stButton button {background:#1F3A5F; border-color:#1F3A5F;}
.stDownloadButton button:hover, .stButton button:hover {background:#B23A1E; border-color:#B23A1E;}
[data-baseweb="tab"][aria-selected="true"] {color:#1F3A5F;}
.bars {margin:6px 0 2px;} .bar {display:grid; grid-template-columns:92px 1fr auto; align-items:center; gap:8px; font-size:12px; padding:2px 0;}
.bar .trk {height:9px; background:#E4E2DE;} .bar .fill {height:100%;}
.bar .v {font-variant-numeric:tabular-nums; font-weight:600; min-width:64px; text-align:right;}
.conf {display:grid; grid-template-columns:repeat(3,1fr); gap:0; border:1px solid #D4D1CA; margin:10px 0 4px;}
.conf div {padding:6px 8px; font-size:12px; border-right:1px solid #D4D1CA; border-top:3px solid #B7791F;}
.conf div:last-child {border-right:0;} .conf b {display:block; font-size:11px; text-transform:uppercase; letter-spacing:.5px; color:#474744;}
.conf .g {border-top-color:#1F7A6D;} .conf .a {border-top-color:#B7791F;} .conf .rd {border-top-color:#B23A1E;}
.tienote {font-size:12px; color:#7a5413; background:#FBF1DC; border-left:3px solid #B7791F; padding:5px 9px; margin:6px 0;}
.strip {margin:4px 0 10px;} .strip svg {width:100%; height:auto; display:block;}
.strip .cap {font-size:12px; color:#474744;}
.masthead {display:block; padding:18px 22px 0; border-bottom:3px solid #B23A1E;}
.mh-top {display:flex; justify-content:space-between; align-items:flex-end; gap:18px; flex-wrap:wrap;}
.masthead .kicker {font-size:11px; font-weight:600; letter-spacing:.8px; text-transform:uppercase; color:#C9D4E3; margin-bottom:4px;}
.masthead h1 {font-size:34px; line-height:38px; margin:0; padding:0;}
.masthead .tag {margin:4px 0 0; font-size:14px; color:#DDE4EE;}
.masthead .meta {font-size:12px; line-height:1.6; text-align:right; color:#C9D4E3;}
.masthead .meta b {color:#FAF8F4; font-weight:600;}
.figs {display:grid; grid-template-columns:repeat(4,minmax(0,1fr)); margin-top:16px; border-top:1px solid rgba(250,248,244,.22);}
.figs > div {padding:10px 16px 12px 0; display:flex; align-items:baseline; gap:10px;}
.figs > div + div {padding-left:16px; border-left:1px solid rgba(250,248,244,.22);}
.figs .num {font-family:'Source Serif 4',Georgia,serif; font-size:30px; line-height:1; font-weight:600; color:#FAF8F4; font-variant-numeric:tabular-nums;}
.figs .num.red {color:#F2A08C;} .figs .num.amb {color:#F2C46B;}
.figs .lbl {font-size:12px; line-height:1.3; color:#C9D4E3;}
.note {margin-top:12px;}
@media (min-width: 901px) {[data-testid="stSidebar"][aria-expanded="true"] {min-width:290px;}}
.sb-brand {font-family:'Source Serif 4',Georgia,serif; font-size:22px; font-weight:600; color:#1F3A5F; border-bottom:3px solid #B23A1E; padding-bottom:6px;}
.sb-brand span {display:block; font-family:Inter,sans-serif; font-size:11px; font-weight:600; letter-spacing:.8px; text-transform:uppercase; color:#5E5E5C; margin-top:2px;}
.sb-h {font-size:11px; font-weight:600; letter-spacing:.8px; text-transform:uppercase; color:#1F3A5F; margin:14px 0 2px; padding-top:10px; border-top:1px solid #D4D1CA;}
.sb-text {font-size:13px; line-height:1.5;} .sb-text p {margin:8px 0 0;}
.sb-foot {font-size:11px; color:#5E5E5C; line-height:1.5; margin-top:12px;}
[data-testid="stExpander"] details {border-radius:0; border-color:#D4D1CA;}
.tblwrap {overflow-x:auto;}
.method h4 {font-family:'Source Serif 4',Georgia,serif; font-size:18px; color:#1F3A5F; margin:0 0 8px; padding:0;}
.method ol, .method ul {padding-left:20px; margin:0; font-size:14px; line-height:1.6;} .method li {margin-bottom:6px;}
.method p {font-size:14px; line-height:1.6;}
.method code, .sb-text code {background:#ECEFF3; padding:0 4px; font-size:12px;}
.mgrid {display:grid; grid-template-columns:1fr 1fr; gap:36px;}
.sbar {display:inline-block; height:8px; background:#E4E2DE; width:90px; vertical-align:middle; margin-right:8px;}
.sbar i {display:block; height:100%;}
.foot {display:flex; justify-content:space-between; gap:16px; flex-wrap:wrap;}
@media (max-width: 900px) {
  .masthead {padding:14px 14px 0;} .masthead h1 {font-size:28px; line-height:32px;}
  .masthead .meta {text-align:left;}
  .figs {grid-template-columns:repeat(2,minmax(0,1fr));}
  .figs > div:nth-child(3) {border-left:0; padding-left:0;}
  .figs > div:nth-child(n+3) {border-top:1px solid rgba(250,248,244,.22);}
  .figs .num {font-size:24px;}
  .mgrid {grid-template-columns:1fr; gap:18px;}
  .strip .cap {font-size:11px;}
  .block-container {padding-top:3rem;}
  .strip {overflow-x:auto;} .strip img {min-width:720px;}
  table.rk {font-size:12px;} table.rk td, table.rk th {padding:6px 5px;}
  [data-baseweb="tab-list"] {gap:14px;}
}
@media print {
  [data-testid="stSidebar"], [data-testid="stHeader"], [data-testid="stToolbar"], [data-testid="stDecoration"],
  .stDownloadButton, .stButton, [data-testid="stExpander"], [data-testid="stSegmentedControl"],
  [data-testid="stSidebarCollapsedControl"] {display:none !important;}
  .stApp, body {background:#fff !important;}
  .block-container {max-width:100% !important; padding:0 !important;}
  .masthead, .figs, .rklist li.on, table.rk th {-webkit-print-color-adjust:exact; print-color-adjust:exact;}
  table.rk tr, .sheet {break-inside:avoid;}
}
</style>"""
st.html(CSS)


@st.cache_data
def load(use_fake, path, extended, merge, mtime):
    data = fake_data.load_fake() if use_fake else score.load_osm(path)
    P = score.make_params(extended=extended, merge_stops=merge)
    return (data, score.compute_spots(data, P), score.road_summary(data, params=P),
            sensitivity.analyse(data, 5, extended, merge))


@st.cache_data
def field_checks(mtime):
    return score.load_field_checks(str(FIELD))


def place_summary(s):
    return " · ".join(f"{score.LABELS[t]}{f' ×{c}' if c > 1 else ''}" for t, c in s["counts"].items())


SHORT = {"crossing": "Crossing", "traffic_signals": "Signals", "traffic_calming": "Calming"}


def prot_text(v, short=False):
    """'not mapped' stays visibly different from a mapped feature; never reads as 'none'."""
    if v == "not mapped":
        return '<span class="nm">not mapped</span>'
    return f'<span class="ok">{E(v.split(" within")[0] + " mapped" if short else v)}</span>'


def corridor_svg(cp, sel, names):
    """Schematic strip of the whole corridor: teal = a mapped people-place within 150 m; numbers = spots."""
    L, X0, W = cp["length_km"] or 1, 28, 944
    x = lambda km: X0 + W * km / L
    o = [f'<svg viewBox="0 0 1000 114" xmlns="http://www.w3.org/2000/svg" font-family="Inter,Arial,sans-serif">',
         f'<rect x="{X0}" y="62" width="{W}" height="8" fill="#D4D1CA"/>']
    for a_, b_ in cp["covered"]:
        o.append(f'<rect x="{x(a_):.1f}" y="60" width="{max(4, x(b_) - x(a_)):.1f}" height="12" fill="{TEAL}"/>')
    step = next(t for t in (1, 2, 5, 10, 20, 50) if L / t <= 8)  # about 8 ticks at most, whatever the highway length
    for km in range(0, int(L) + 1, step):
        o.append(f'<line x1="{x(km):.1f}" y1="72" x2="{x(km):.1f}" y2="78" stroke="#5E5E5C"/>'
                 f'<text x="{x(km):.1f}" y="92" font-size="11" fill="#5E5E5C" text-anchor="middle">{km}</text>')
    o.append(f'<text x="{X0}" y="111" font-size="11" fill="{NAVY}" font-weight="600">{E(names[0])}</text>'
             f'<text x="{X0 + W}" y="111" font-size="11" fill="{NAVY}" font-weight="600" text-anchor="end">{E(names[1])}</text>')
    last = {0: -99, 1: -99}
    for sp in sorted(cp["spots"], key=lambda t: t["km"]):
        px = x(sp["km"])
        row = 0 if px - last[0] > 24 else 1 if px - last[1] > 24 else 0
        last[row] = px
        y = 8 + 26 * row
        if sp["rank"] == sel:
            fill, stroke, txt = RED, RED, "#fff"
        elif sp["rank"] <= 5:
            fill, stroke, txt = "#FAF8F4", RED, RED
        else:
            fill, stroke, txt = INK, INK, "#fff"
        o.append(f'<line x1="{px:.1f}" y1="{y + 20}" x2="{px:.1f}" y2="62" stroke="{stroke}" stroke-width="1"/>'
                 f'<rect x="{px - 11:.1f}" y="{y}" width="22" height="20" fill="{fill}" stroke="{stroke}" stroke-width="1.5"/>'
                 f'<text x="{px:.1f}" y="{y + 14}" font-size="12" font-weight="600" fill="{txt}" text-anchor="middle">{sp["rank"]}</text>')
    o.append('</svg>')
    img = base64.b64encode("".join(o).encode("utf-8")).decode()
    return (f'<div class="strip"><img alt="Corridor strip: ranked spots along the highway" '
            f'src="data:image/svg+xml;base64,{img}" style="width:100%;display:block"/><div class="cap">{E(cp.get("ref", "Corridor"))}, km from the {E(cp.get("start_word", "north end"))}. <span style="color:#1F7A6D"><b>Teal</b></span>: '
             'a people-place is mapped within 150 m. Grey: nothing mapped, not necessarily nothing there.</div></div>')


def osm_url(lat, lon, z=18):
    return f"https://www.openstreetmap.org/?mlat={lat:.5f}&mlon={lon:.5f}#map={z}/{lat:.5f}/{lon:.5f}"


# ---------------- sidebar ----------------
with st.sidebar:
    st.html('<div class="sb-brand">SpeedSpot<span>Inspection priorities</span></div><div class="sb-h">Data</div>')
    have = [k for k in AREAS if (ROOT / AREAS[k]["osm"]).exists()]
    area_key = DEFAULT_AREA if DEFAULT_AREA in have else (have[0] if have else DEFAULT_AREA)
    if len(have) > 1:
        area_key = st.selectbox("Study area", have, index=have.index(area_key), format_func=lambda k: AREAS[k]["menu"])
    AREA = AREAS[area_key]
    DATA, DATA_EXT = ROOT / AREA["osm"], ROOT / AREA["extended"]
    use_fake = st.toggle("Use FAKE demo data", value=not DATA.exists(),
                         help="A made-up road at 0°N 0°E for demos and tests. Not real.")
    extended = False
    if not use_fake and DATA_EXT.exists():
        extended = st.toggle("Extended data (experimental)", value=False,
                             help="Also counts kindergartens (weight 3) and villages/hamlets (weight 2). These "
                                  "weights are our judgement and go beyond the brief. Off = the specified scoring.")
    st.html('<div class="sb-h">Scoring option</div>')
    merge = st.toggle("Count opposite-direction bus stops once", value=False,
                      help="Option beyond the brief. On a divided road each direction has its own stop; when two "
                           "stops share a name and are within 80 m, count them as one. Off = the specified scoring.")
active = DATA_EXT if extended else DATA
if not use_fake and not active.exists():
    st.error(f"{AREA['osm']} not found. Run `python fetch.py --area {area_key}` first, or switch on FAKE demo data.")
    st.stop()
data, spots, summary, robust = load(use_fake, str(active), extended, merge, active.stat().st_mtime if active.exists() else 0)
checks = field_checks(FIELD.stat().st_mtime if FIELD.exists() else 0)
stab = (robust or {}).get("stability", {})
meta = data.get("meta", {})

with st.sidebar:
    st.html('<div class="sb-h">Display</div>')
    if spots:
        n = st.slider("Spots to show", 1, len(spots), min(10, len(spots)))
    show_prot = st.toggle("Mapped crossings, signals, calming", value=True)
    show_radius = st.toggle("150 m zone around the spot", value=True)
    zoom = st.toggle("Zoom map to the selected spot", value=AREA["zoom"])
    with st.expander("How the score works"):
        st.html(
            "<div class='sb-text'><b>score = exposure × speed × protection</b>"
            "<p><b>Exposure</b>: school 3, market 3, college 2, bus stop 2, hospital 1. At most 2 of each type, "
            "within 150 m of the road. Places within 250 m of each other form one spot.</p>"
            "<p><b>Speed</b>: maxspeed ÷ 100. Untagged trunk 80, primary 65, labelled <i>assumed</i>.</p>"
            "<p><b>Protection</b>: ×0.5 if a crossing, signal or calming is <b>mapped</b> within 100 m. "
            "<i>Not mapped</i> is not the same as absent.</p></div>")
    st.html('<div class="sb-foot">Road, speed tags and places: © OpenStreetMap contributors (ODbL).<br>'
            'Built by Syntax Syndicate.</div>')

# ---------------- header ----------------
snap = E(str(meta.get("fetched_utc", "?"))[:10])
src = "FAKE DEMO DATA" if data["is_fake"] else f"OpenStreetMap snapshot {snap}"
area = "Made-up test road" if data["is_fake"] else AREA["short"]
unprot = sum(s["protection_factor"] == 1.0 for s in spots)
assumed = sum(s["speed_basis"] == "assumed" for s in spots)
cov = summary["covered_share"]
st.html(f"""<div class="masthead">
<div class="mh-top"><div><div class="kicker">District Road Safety Committee · inspection priorities</div>
<h1>SpeedSpot</h1><div class="tag">Where fast traffic meets people with little mapped protection</div></div>
<div class="meta"><b>{E(area)}</b><br>{E(src)}<br>{summary["road_km"]:.0f} km of carriageway</div></div>
<div class="figs">
<div><span class="num">{len(spots)}</span><span class="lbl">spots ranked</span></div>
<div><span class="num red">{unprot}</span><span class="lbl">with no protection mapped</span></div>
<div><span class="num amb">{assumed}</span><span class="lbl">on an assumed speed limit</span></div>
<div><span class="num amb">{cov:.0%}</span><span class="lbl">of road with a mapped people-place</span></div>
</div></div>""")
if data["is_fake"]:
    st.warning("**FAKE DEMO DATA**: a made-up road and places near 0°N 0°E. Nothing here is real. "
               "Switch it off in the sidebar to use real OpenStreetMap data.", icon=":material/warning:")
if extended:
    st.warning("**EXTENDED DATA (experimental):** includes kindergartens and villages/hamlets with weights we chose "
               "ourselves. This goes beyond the specified scoring; use for exploration only.", icon=":material/science:")
if merge:
    st.warning("**Merge option on:** bus stops with the same name within 80 m (opposite directions of a divided road) "
               "are counted once. This differs from the specified scoring.", icon=":material/merge:")
if not spots:
    st.info("No spots found: no people-places within 150 m of the road in this data.")
    st.stop()
shown = spots[:n]
if cov < 0.2:
    st.html(f'<div class="note"><b>Read with care.</b> Only {cov:.0%} of this road has a mapped school, bus stop, '
            "market, hospital or college nearby, so the ranking covers what OpenStreetMap knows. Unmapped places "
            "are invisible to it; adding them to OSM improves the next ranking.</div>")

tab_map, tab_rank, tab_about = st.tabs(["Map and inspect", "Ranking", "Method and data"])

# ---------------- map & inspect ----------------
with tab_map:
    ranks = [s["rank"] for s in shown]
    if len(ranks) <= 12:
        sel_rank = st.segmented_control("Select a spot to inspect", ranks, default=1,
                                        format_func=lambda r: f"{r}", key="sel")
    else:
        sel_rank = st.selectbox("Select a spot to inspect", ranks, index=0, key="sel_box",
                                format_func=lambda r: f"#{r}  ·  score {shown[r - 1]['score']}  ·  "
                                                      f"{place_summary(shown[r - 1])}")
    s_sel = shown[min(sel_rank or 1, len(shown)) - 1]
    P_now = score.make_params(extended=extended, merge_stops=merge)
    ties_all = score.tie_groups(spots)
    tie_of = {r: (a_, b_, sc_) for a_, b_, sc_ in ties_all for r in range(a_, b_ + 1)}
    nets = score.network_profile(data, shown, P_now)
    cp = next((c for c in nets if any(sp["rank"] == s_sel["rank"] for sp in c["spots"])), None)
    if cp:
        names = AREA.get("ends", {}).get(cp["ref"]) if not data["is_fake"] else None
        names = names or tuple(w.capitalize() for w in cp["ends"])
        cp = dict(cp, start_word=cp["ends"][0])
        st.html(corridor_svg(cp, s_sel["rank"], names))
    left, right = st.columns([1.85, 1], gap="medium")

    with left:
        m = folium.Map(tiles="OpenStreetMap", control_scale=True, zoom_control=True)
        for r in data["roads"]:
            folium.PolyLine(r["coords"], color=NAVY, weight=4, opacity=0.9).add_to(m)
        if show_prot:
            for f in data["features"]:
                if f["type"] in PROT_STYLE:
                    col, lab = PROT_STYLE[f["type"]]
                    folium.CircleMarker([f["lat"], f["lon"]], radius=3, color="#FAF8F4", weight=1, fill=True,
                                        fill_color=col, fill_opacity=1, tooltip=f"{lab} (mapped)").add_to(m)
        for s in shown:
            is_sel = s["rank"] == s_sel["rank"]
            if show_radius and is_sel:
                folium.Circle([s["lat"], s["lon"]], radius=score.PEOPLE_RADIUS_M, color=RED, weight=1.5,
                              fill=False).add_to(m)
            for p in s["places"]:
                folium.CircleMarker([p["lat"], p["lon"]], radius=3, color="#FAF8F4", weight=1, fill=True,
                                    fill_color="#D9951F", fill_opacity=1,
                                    tooltip=E(f"{score.LABELS[p['type']]} {p['name']}".strip())).add_to(m)
            size = 26 if is_sel else 22
            if is_sel:
                sty = f"background:{RED};color:#fff;border:1px solid {RED};"
            elif s["rank"] <= 5:
                sty = f"background:#FAF8F4;color:{RED};border:1.5px solid {RED};"
            else:
                sty = f"background:{INK};color:#fff;border:1px solid {INK};"
            folium.Marker([s["lat"], s["lon"]], tooltip=f"{s['rank']} · score {s['score']}",
                          icon=folium.DivIcon(icon_size=(size, size), icon_anchor=(size // 2, size // 2), html=(
                              f'<div style="width:{size}px;height:{size}px;{sty}font:600 12px Inter,sans-serif;'
                              f'display:flex;align-items:center;justify-content:center">{s["rank"]}</div>'))).add_to(m)
        if zoom:
            d = 0.003
            bounds = [[s_sel["lat"] - d, s_sel["lon"] - d], [s_sel["lat"] + d, s_sel["lon"] + d]]
        else:
            lats = [p[0] for r in data["roads"] for p in r["coords"]]
            lons = [p[1] for r in data["roads"] for p in r["coords"]]
            bounds = [[min(lats), min(lons)], [max(lats), max(lons)]]
        m.fit_bounds(bounds)
        # re-fit once the iframe has its real size, and mute the tiles so the markers carry the colour
        m.get_root().script.add_child(folium.Element(
            f"window.addEventListener('load',function(){{var mp={m.get_name()};mp.invalidateSize();"
            f"mp.fitBounds({bounds});}});"))
        m.get_root().header.add_child(folium.Element("<style>"
            ".leaflet-tile-pane{filter:grayscale(.9) contrast(.92) sepia(.12) brightness(1.04);}"
            ".leaflet-container{background:#F2F0ED;font-family:Inter,sans-serif;}"
            ".leaflet-control-zoom a{border-radius:0 !important;}"
            "@media (max-width:520px){.ss-legend{font-size:10px !important;line-height:1.5 !important;padding:4px 6px !important;}}</style>"))
        legend = ('<div class="ss-legend" style="position:fixed;bottom:24px;left:10px;z-index:9999;background:#FAF8F4;'
                  'color:#1B1C1A;padding:7px 10px;border:1px solid #D4D1CA;font:12px Inter,sans-serif;line-height:1.7">'
                  '<b>Spot rank</b><br>'
                  f'<span style="display:inline-block;width:11px;height:11px;background:{RED}"></span> selected &nbsp;'
                  f'<span style="display:inline-block;width:9px;height:9px;border:1.5px solid {RED}"></span> top 5 &nbsp;'
                  f'<span style="display:inline-block;width:11px;height:11px;background:{INK}"></span> others<br>'
                  '<span style="color:#D9951F">●</span> people-place'
                  + ('<br><span style="color:#1F7A6D">●</span> mapped crossing / signal / calming' if show_prot else '')
                  + '</div>')
        m.get_root().html.add_child(folium.Element(legend))
        st.iframe(m.get_root().render(), height=600)
        st.caption("Map data and tiles © [OpenStreetMap](https://www.openstreetmap.org/copyright) contributors (ODbL).")

    with right:
        s = s_sel
        lst = "".join(f'<li class="{"on" if x["rank"] == s["rank"] else ""} {"tie" if x["rank"] in tie_of else ""}">'
                      f'<span><span class="n">{x["rank"]}</span>{E(place_summary(x))}</span>'
                      f'<span>{x["score"]}{"<span class=eq>=</span>" if x["rank"] in tie_of else ""}</span></li>' for x in shown)
        tnote = "".join(f"<div>Ranks {a_}–{b_} tie at {sc_}.</div>" for a_, b_, sc_ in ties_all if a_ <= len(shown))
        st.html(f'<div class="lab" style="margin-top:0">Ranked spots <span style="float:right">Score</span></div>'
                f'<ol class="rklist">{lst}</ol>'
                + (f'<div class="tienote">{tnote}Inspect tied spots as a group; their order is a judgement.</div>'
                   if ties_all else ""))

        places = "".join(f"<li>{E(score.LABELS[p['type']])}: <b>{E(p['name']) or '(unnamed)'}</b>"
                         + (" (same stop, other direction; counted once)" if p.get("merged") else "")
                         + ("" if data["is_fake"] else
                            f' <a href="https://www.openstreetmap.org/{E(p["osm"])}" target="_blank">osm</a>')
                         + "</li>" for p in s["places"])
        links = "" if data["is_fake"] else (
            f'<div class="lab">Go there</div><div class="links">'
            f'<a href="{osm_url(s["lat"], s["lon"])}" target="_blank">OpenStreetMap</a> · '
            f'<a href="https://www.google.com/maps/dir/?api=1&destination={s["lat"]:.5f},{s["lon"]:.5f}" '
            f'target="_blank">Directions</a> · '
            f'<a href="https://www.openstreetmap.org/edit?editor=id#map=19/{s["lat"]:.5f}/{s["lon"]:.5f}" '
            f'target="_blank">Add missing crossings in OSM</a></div>')
        fc = score.field_check_for(s, checks)
        st_share = stab.get(s["rank"])
        rob = ("" if st_share is None else
               f'<p>In the top 5 in <b>{st_share:.0%}</b> of {robust["runs"]} parameter variants.</p>')
        if fc:
            nm = s["protection"]["crossing"] == "not mapped" and str(fc.get("crossing_on_site", "")).lower() == "yes"
            fld = (f'<p>Checked {E(fc.get("checked_on", "?"))} by {E(fc.get("observer", "?"))}. '
                   f'Crossing on site: <b>{E(fc.get("crossing_on_site", "?"))}</b>; '
                   f'footpath: <b>{E(fc.get("footpath_on_site", "?"))}</b>.</p>'
                   + ('<p><b>Exists on site but not mapped in OSM.</b></p>' if nm else "")
                   + (f'<p class="nm">{E(fc.get("notes", ""))}</p>' if fc.get("notes") else ""))
        else:
            fld = '<p>Not yet checked on site (OSM data only).</p>'
        pr = s["protection"]
        max_exp = max(x["exposure"] for x in spots) or 1
        prot_txt = "no reduction (none mapped)" if s["protection_factor"] == 1.0 else "halved: protection mapped"
        bars = (f'<div class="bars">'
                f'<div class="bar"><span>Exposure</span><div class="trk"><div class="fill" style="width:{100 * s["exposure"] / max_exp:.0f}%;background:{NAVY}"></div></div>'
                f'<span class="v">{s["exposure"]}</span></div>'
                f'<div class="bar"><span>Speed</span><div class="trk"><div class="fill" style="width:{min(100, 100 * s["speed_factor"]):.0f}%;'
                f'background:{OCHRE if s["speed_basis"] == "assumed" else NAVY}"></div></div><span class="v">×{s["speed_factor"]}</span></div>'
                f'<div class="bar"><span>Protection</span><div class="trk"><div class="fill" style="width:{100 * s["protection_factor"]:.0f}%;'
                f'background:{TEAL if s["protection_factor"] < 1 else OCHRE}"></div></div><span class="v">×{s["protection_factor"]}</span></div>'
                f'</div><div style="font-size:11px;color:#5E5E5C">Score = exposure × speed × protection. Protection: {prot_txt}.</div>')
        stab_cls = "g" if (st_share or 0) >= 0.9 else "a" if (st_share or 0) >= 0.5 else "rd"
        stab_txt = "n/a" if st_share is None else f"top 5 in {st_share:.0%} of {robust['runs']} variants"
        conf = (f'<div class="conf"><div class="{stab_cls}"><b>Stability</b>'
                f'{stab_txt}</div>'
                f'<div class="{"g" if s["speed_basis"] == "tagged" else "a"}"><b>Speed</b>{s["speed_basis"]} · {s["speed_kmh"]} km/h</div>'
                f'<div class="{"g" if fc else "a"}"><b>Field check</b>{"done" if fc else "not yet"}</div></div>')
        tie_here = tie_of.get(s["rank"])
        tie_html = (f'<div class="tienote">Tied with ranks {tie_here[0]}–{tie_here[1]} at {tie_here[2]}: inspect as a group.</div>'
                    if tie_here else "")
        st.html(f"""<div class="sheet" style="margin-top:16px">
<h3><span class="rk">{s['rank']}.</span>{E(place_summary(s))}</h3>
<div class="coord">{s['lat']:.5f}, {s['lon']:.5f}</div>{bars}{conf}{tie_html}
<table class="kv">
<tr><th>Score</th><td style="color:{RED}">{s['score']}</td></tr>
<tr><th>Pedestrian crossing</th><td>{prot_text(pr['crossing'])}</td></tr>
<tr><th>Traffic signals</th><td>{prot_text(pr['traffic_signals'])}</td></tr>
<tr><th>Traffic calming</th><td>{prot_text(pr['traffic_calming'])}</td></tr></table>
{('<div class="lab">Field check</div>' + fld) if fc else ""}
<div class="lab">People-places</div><ul>{places}</ul>{links}</div>""")
        dos = dossier.build(s, data, P_now, st_share, (robust or {}).get("runs"), fc,
                            tie=(f"ranks {tie_here[0]}-{tie_here[1]}, score {tie_here[2]}" if tie_here else None))
        st.download_button("Download dossier (print to PDF)", dos.encode("utf-8"),
                           f"{'FAKE_' if data['is_fake'] else ''}speedspot_dossier_spot{s['rank']}.html", "text/html",
                           icon=":material/download:", width="stretch")
        st.download_button("Inspection checklist (.txt)", score.inspection_sheet(s, data["is_fake"]).encode("utf-8"),
                           f"{'FAKE_' if data['is_fake'] else ''}speedspot_spot{s['rank']}.txt", "text/plain",
                           icon=":material/description:", width="stretch", type="secondary", key="txt_dl")

    with st.expander("Preview the dossier for this spot"):
        st.iframe(dos, height=1100)

    c1, c2 = st.columns(2, gap="large")
    with c1:
        st.markdown("##### Suggested site checks")
        st.markdown("\n".join(f"- {c}" for c in s_sel["checks"]))
    with c2:
        st.markdown("##### Possible fixes")
        st.markdown("\n".join(f"- {f}" for f in s_sel["fixes"]))
    st.caption("Suggestions are prompts for an inspection, not engineering designs.")

# ---------------- ranking ----------------
def stab_cell(v):
    if v is None:
        return ""
    col = TEAL if v >= 0.9 else OCHRE if v >= 0.5 else RED
    return f'<span class="sbar"><i style="width:{100 * v:.0f}%;background:{col}"></i></span>{v:.0%}'


with tab_rank:
    tie_of_all = {r: (a_, b_) for a_, b_, sc_ in score.tie_groups(spots) for r in range(a_, b_ + 1)}
    body = ""
    for s in shown:
        pr = s["protection"]
        prot = "<br>".join(f'{SHORT[t]}: {prot_text(pr[t], short=True)}' for t in score.PROTECTION_TYPES)
        tg = tie_of_all.get(s["rank"])
        fc_s = score.field_check_for(s, checks)
        body += (f'<tr><td class="rank">{s["rank"]}</td><td><b>{s["score"]}</b>'
                 + (f'<div class="small" style="color:{OCHRE}">= ranks {tg[0]}–{tg[1]}</div>' if tg else "") + '</td>'
                 f'<td>{E(place_summary(s))}<div class="small">{s["lat"]:.4f}, {s["lon"]:.4f}</div></td>'
                 f'<td>{s["exposure"]}</td>'
                 f'<td>{s["speed_kmh"]} km/h<div class="small">{s["speed_basis"]}</div></td>'
                 f'<td class="small">{prot}</td>'
                 f'<td style="white-space:nowrap">{stab_cell(stab.get(s["rank"]))}</td>'
                 f'<td class="small">{"<span class=ok>done</span>" if fc_s else "not yet"}</td></tr>')
    st.html(f'<div class="method"><h4 style="margin-top:4px">Inspection order</h4>'
            f'<p style="margin:0 0 10px;color:#474744">Top {len(shown)} of {len(spots)} spots. Visit from the top; '
            'treat tied spots as one group, and favour spots with a high stable-top-5 share.</p></div>'
            '<div class="tblwrap"><table class="rk"><tr><th>Rank</th><th>Score</th><th>People-places</th><th>Exposure</th>'
            '<th>Speed</th><th>Mapped protection (100 m)</th>'
            f'<th title="Share of {robust["runs"] if robust else 0} parameter variants in which this spot stays in the top 5">'
            f'Stable top 5</th><th>Field check</th></tr>{body}</table></div>'
            '<p style="font-size:12px;color:#5E5E5C;margin-top:8px"><i>Not mapped</i> means OpenStreetMap has no such '
            'feature there; it may still exist on the ground. A mapped feature within 100 m halves the score. '
            'Stable top 5: how often the spot stays in the top 5 when weights and radii are varied '
            '(teal 90% or more, ochre 50 to 89%, red under 50%).</p>')

    def row(s):
        return {"Rank": s["rank"], "Score": s["score"], "Exposure": s["exposure"], "Speed km/h": s["speed_kmh"],
                "Speed basis": s["speed_basis"], "Protection factor": s["protection_factor"],
                "Places": ", ".join(f"{c}x {score.LABELS[t]}" for t, c in s["counts"].items()),
                "Crossing": s["protection"]["crossing"], "Signals": s["protection"]["traffic_signals"],
                "Traffic calming": s["protection"]["traffic_calming"],
                "Lat": round(s["lat"], 5), "Lon": round(s["lon"], 5)}
    rows = [row(s) for s in shown]
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=list(rows[0]))
    w.writeheader()
    w.writerows(rows)
    st.download_button("Download ranking (CSV)", buf.getvalue().encode("utf-8"),
                       "FAKE_speedspot_ranking.csv" if data["is_fake"] else "speedspot_ranking.csv", "text/csv",
                       icon=":material/download:")

# ---------------- method ----------------
with tab_about:
    data_line = ("FAKE demo data (made up)." if data["is_fake"] else
                 f"OpenStreetMap via the Overpass API, snapshot taken {E(str(meta.get('fetched_utc', '?'))[:10])}: "
                 f"{len(data['roads'])} road segments ({summary['road_km']:.0f} km of carriageway, divided roads "
                 f"counted once) and {len(data['features'])} mapped features within 200 m.")
    try:
        with open(ROOT / AREA["crashes"], newline="", encoding="utf-8") as fh:
            n_crash = max(0, sum(1 for _ in fh) - 1)
    except OSError:
        n_crash = 0
    if n_crash == 0:
        crash_line = "No news-reported crashes have been collected for this area yet, so the ranking has not been checked against crashes."
    elif n_crash < 10:
        crash_line = (f"Only {n_crash} news-reported crash{'es' if n_crash != 1 else ''} collected for this area so far, too few to test the ranking; see the README.")
    else:
        crash_line = (f"{n_crash} news-reported crashes, mostly placed only to a village or town. The ranking scores exposure, "
                      "not crash history, and the check does not show that it points at where crashes happen; see the README.")
    st.html(f"""<div class="method mgrid"><div><h4>How a spot is scored</h4><ol>
<li>Take every <b>school, college, marketplace, hospital and bus stop</b> mapped within <b>150 m</b> of the highway.</li>
<li>Group places within <b>250 m</b> of each other into one <b>spot</b>.</li>
<li><b>Exposure</b> is the sum of weights (school 3, marketplace 3, college 2, bus stop 2, hospital 1), at most 2 of each type.</li>
<li><b>Speed factor</b> is maxspeed ÷ 100. With no maxspeed tag: trunk 80, primary 65, labelled <i>assumed</i>.</li>
<li><b>Protection factor</b> is 0.5 if a crossing, traffic signal or traffic calming is <b>mapped</b> within 100 m.</li>
<li><b>Score</b> = exposure × speed factor × protection factor. Higher means inspect sooner.</li>
<li><b>Ties</b> are ordered by exposure, then by how close the nearest place is to the carriageway. This is a judgement, so treat tied spots as one group.</li>
</ol></div>
<div><h4>Read this before acting</h4><ul>
<li><b>Not mapped is not absent.</b> A crossing missing from OpenStreetMap may exist on the ground.</li>
<li>Only <b>{cov:.0%}</b> of the road has a mapped people-place nearby, so many real places are not ranked.</li>
<li>Speeds are posted or assumed limits, not measured speeds. No traffic or crash data is in the score.</li>
<li>Weights and the 0.5 factor are judgement, not calibrated; the stability table below shows how much that matters.</li>
<li>On-site observations go in <code>data/field_checks.csv</code> and appear on the spot card.</li>
<li>Crash validation: <code>validate.py</code>. {crash_line}</li></ul>
<h4 style="margin-top:18px">Data</h4><p style="margin:0">{data_line}</p></div></div>""")
    if robust:
        rows_h = "".join(
            f'<tr><td class="rank">{r["base_rank"]}</td><td>{E(r["places"])}</td><td>{r["base_score"]}</td>'
            f'<td style="white-space:nowrap">{stab_cell(r["share_of_variants_in_top5"])}</td><td>{r["mean_rank"]}</td></tr>'
            for r in robust["rows"])
        st.html(f"""<div class="method" style="margin-top:26px"><h4>How stable is the ranking?</h4>
<p>The weights and radii are judgement, so we re-scored the data under <b>{robust['runs']} plausible alternatives</b>:
different weights, 100/150/200 m road radius, 150/250/400 m grouping, 50/100/150 m protection radius, protection
factor 0.5 or 0.7, and other assumed speeds. On average <b>{robust['mean_overlap']:.0%}</b> of the default top 5
stay in the top 5. Spots that stay on top in most variants are the safest ones to inspect first.</p></div>
<div class="tblwrap"><table class="rk"><tr><th>Rank</th><th>People-places</th><th>Score</th><th>In top 5</th>
<th>Mean rank</th></tr>{rows_h}</table></div>
<p style="font-size:12px;color:#5E5E5C;margin-top:8px">Command-line version: <code>python sensitivity.py</code>
(writes data/sensitivity.csv).</p>""")

st.html(f'<div class="foot"><span>Data © <a href="https://www.openstreetmap.org/copyright" target="_blank">'
        f'OpenStreetMap</a> contributors, ODbL · snapshot {snap}</span>'
        '<span>Built with Streamlit, Folium and Leaflet · SpeedSpot by Syntax Syndicate</span></div>')
