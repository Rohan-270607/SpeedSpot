"""Printable one-page inspection dossier for a spot: a self-contained HTML file (print it to PDF from the browser).
Everything comes from the scored data; the 'observed on site' boxes are left blank for the inspector."""
import html
import math

import score

E = html.escape
NAVY, RED, TEAL, OCHRE, INK = "#1F3A5F", "#B23A1E", "#1F7A6D", "#B7791F", "#1B1C1A"
SHORT = {"school": "Sch", "college": "Col", "marketplace": "Mkt", "hospital": "Hos", "bus_stop": "Bus",
         "kindergarten": "Kg", "settlement": "Vil"}


def schematic(spot, data, params=None, half_m=350):
    """Offline SVG plan around the spot: road, 150 m zone, places and mapped protection. No map tiles."""
    P = params or score.make_params()
    proj, ways, feats = score._prepare(data)
    cx, cy = proj.xy(spot["lat"], spot["lon"])
    W, H = 640, 420
    k = W / (2 * half_m)

    def px(p):
        return (W / 2 + (p[0] - cx) * k, H / 2 - (p[1] - cy) * k)

    out = [f'<svg viewBox="0 0 {W} {H}" xmlns="http://www.w3.org/2000/svg" role="img" '
           f'aria-label="Plan of the spot and its surroundings" style="width:100%;background:#F2F0ED;border:1px solid #D4D1CA">']
    for g in range(-300, 301, 100):
        x, y = W / 2 + g * k, H / 2 - g * k
        out.append(f'<line x1="{x:.0f}" y1="0" x2="{x:.0f}" y2="{H}" stroke="#E4E2DE"/>'
                   f'<line x1="0" y1="{y:.0f}" x2="{W}" y2="{y:.0f}" stroke="#E4E2DE"/>')
    for w in ways:
        pts = " ".join("%.1f,%.1f" % px(p) for p in w if abs(p[0] - cx) < 3 * half_m and abs(p[1] - cy) < 3 * half_m)
        if pts.count(",") >= 2:
            out.append(f'<polyline points="{pts}" fill="none" stroke="{NAVY}" stroke-width="5" stroke-linecap="round" '
                       'stroke-linejoin="round"/>')
    out.append(f'<circle cx="{W / 2}" cy="{H / 2}" r="{P["people_radius"] * k:.1f}" fill="none" stroke="{RED}" '
               'stroke-width="1.5" stroke-dasharray="5 4"/>')
    for f in feats:
        if abs(f["xy"][0] - cx) > half_m or abs(f["xy"][1] - cy) > half_m * H / W:
            continue
        x, y = px(f["xy"])
        if f["type"] in score.PROTECTION_TYPES:
            out.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="5" fill="{TEAL}" stroke="#fff"/>'
                       f'<text x="{x + 8:.0f}" y="{y + 4:.0f}" font-size="10" fill="{TEAL}">{E(score.LABELS[f["type"]])}</text>')
        elif f["type"] in SHORT and any(p["osm"] == f["osm"] for p in spot["places"]):
            out.append(f'<rect x="{x - 6:.1f}" y="{y - 6:.1f}" width="12" height="12" fill="{RED}" stroke="#fff"/>'
                       f'<text x="{x + 9:.0f}" y="{y + 4:.0f}" font-size="10" fill="{INK}">{E(SHORT[f["type"]])}</text>')
    bx, by = 20, H - 22
    out.append(f'<line x1="{bx}" y1="{by}" x2="{bx + 100 * k:.0f}" y2="{by}" stroke="{INK}" stroke-width="2"/>'
               f'<text x="{bx}" y="{by - 6}" font-size="10" fill="{INK}">100 m</text>'
               f'<text x="{W - 24}" y="22" font-size="12" fill="{INK}" text-anchor="middle">N&#8593;</text></svg>')
    return "".join(out)


def build(spot, data, params=None, stability=None, runs=None, field_check=None, tie=None):
    fake = data.get("is_fake")
    P = params or score.make_params()
    pr = spot["protection"]

    def nm(v):
        return "<i>not mapped</i>" if v == "not mapped" else E(v)
    stab = "n/a" if stability is None else f"in the top 5 in {stability:.0%} of {runs} parameter variants"
    fc = (f'checked {E(str(field_check.get("checked_on", "?")))} by {E(str(field_check.get("observer", "?")))}; crossing on '
          f'site: {E(str(field_check.get("crossing_on_site", "?")))}; footpath: {E(str(field_check.get("footpath_on_site", "?")))}'
          if field_check else "not yet checked on site (OpenStreetMap data only)")
    places = "".join(
        f"<li>{E(score.LABELS[p['type']])}: <b>{E(p['name']) or '(unnamed)'}</b>"
        + (" (same stop, other direction; counted once)" if p.get("merged") else "")
        + ("" if fake else f' &middot; osm.org/{E(p["osm"])}') + "</li>" for p in spot["places"])
    box = "&#9633;"
    banner = ('<div class="fake">FAKE DEMO DATA: made-up road and places. Nothing here is real.</div>' if fake else "")
    tie_note = f"<p class='note'>Tied with other spots at this score ({E(tie)}). Inspect as a group.</p>" if tie else ""
    return f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>SpeedSpot dossier, spot {spot['rank']}</title>
<style>
@page {{ size: A4; margin: 14mm; }}
body {{ font-family: Inter, Arial, sans-serif; color:{INK}; background:#FAF8F4; margin:0; padding:18px; font-size:13px; line-height:1.45; }}
.page {{ max-width:800px; margin:auto; }}
h1 {{ font-family:'Source Serif 4',Georgia,serif; font-size:24px; margin:0; }}
h2 {{ font-family:'Source Serif 4',Georgia,serif; font-size:15px; margin:16px 0 6px; border-bottom:1px solid #D4D1CA; padding-bottom:3px; }}
.head {{ background:{NAVY}; color:#FAF8F4; padding:10px 14px; border-bottom:3px solid {RED}; }}
.head small {{ opacity:.85; }}
.rk {{ color:{RED}; background:#FAF8F4; padding:0 8px; margin-right:8px; }}
table {{ border-collapse:collapse; width:100%; }} td, th {{ border-bottom:1px solid #D4D1CA; padding:4px 6px; text-align:left; vertical-align:top; }}
th {{ width:34%; font-weight:400; color:#474744; }}
.grid {{ display:grid; grid-template-columns:1.25fr 1fr; gap:16px; }}
.fake {{ border:2px solid {RED}; background:#FFEDE9; color:#621000; padding:8px 12px; margin:10px 0; font-weight:700; }}
.note {{ border-left:3px solid {OCHRE}; background:#FBF1DC; padding:6px 10px; margin:8px 0; }}
.line {{ border-bottom:1px solid #1B1C1A; height:22px; }}
ul {{ margin:0; padding-left:18px; }}
.sig td {{ height:34px; border-bottom:1px solid #1B1C1A; }}
@media print {{ body {{ background:#fff; padding:0; }} }}
</style></head><body><div class="page">
<div class="head"><small>SpeedSpot &middot; inspection dossier &middot; District Road Safety Committee</small>
<h1><span class="rk">{spot['rank']}</span>{E(' · '.join(f"{score.LABELS[t]}{f' x{c}' if c > 1 else ''}" for t, c in spot['counts'].items()))}</h1>
<small>{spot['lat']:.5f}, {spot['lon']:.5f} &middot; data: {E(str(data.get('meta', {}).get('fetched_utc', 'n/a'))[:10])} OpenStreetMap snapshot (&copy; OpenStreetMap contributors, ODbL)</small></div>
{banner}{tie_note}
<div class="grid"><div>
<h2>Score</h2><table>
<tr><th>Score</th><td><b>{spot['score']}</b> = exposure {spot['exposure']} &times; speed {spot['speed_factor']} &times; protection {spot['protection_factor']}</td></tr>
<tr><th>Speed</th><td>{spot['speed_kmh']} km/h ({spot['speed_basis']})</td></tr>
<tr><th>Pedestrian crossing</th><td>{nm(pr['crossing'])}</td></tr>
<tr><th>Traffic signals</th><td>{nm(pr['traffic_signals'])}</td></tr>
<tr><th>Traffic calming</th><td>{nm(pr['traffic_calming'])}</td></tr>
<tr><th>Stability</th><td>{stab}</td></tr>
<tr><th>Field check</th><td>{fc}</td></tr></table>
<p style="font-size:12px;color:#474744"><i>Not mapped</i> means OpenStreetMap has no such feature here. It may still exist on the ground: confirm on site.</p>
<h2>People-places</h2><ul>{places}</ul></div>
<div><h2>Plan (not to scale beyond the bar)</h2>{schematic(spot, data, P)}
<p style="font-size:11px;color:#474744">Navy: carriageway. Red squares: people-places. Teal: mapped protection. Dashed circle: {P['people_radius']} m zone.</p></div></div>
<div class="grid"><div><h2>Suggested site checks</h2><ul>{''.join(f'<li>{E(c)}</li>' for c in spot['checks'])}</ul></div>
<div><h2>Possible fixes (prompts, not designs)</h2><ul>{''.join(f'<li>{E(f)}</li>' for f in spot['fixes'])}</ul></div></div>
<h2>Observed on site (fill in)</h2><table>
<tr><th>Pedestrian crossing on site</th><td>{box} yes &nbsp; {box} no &nbsp; {box} faded / damaged</td></tr>
<tr><th>Footpath or shoulder for walking</th><td>{box} yes &nbsp; {box} no &nbsp; {box} partial</td></tr>
<tr><th>Speed-limit signs visible</th><td>{box} yes &nbsp; {box} no &nbsp; Posted limit: ______ km/h</td></tr>
<tr><th>Street lighting</th><td>{box} yes &nbsp; {box} no</td></tr>
<tr><th>Bus stop position and shelter</th><td><div class="line"></div></td></tr>
<tr><th>Typical vehicle speed seen</th><td><div class="line"></div></td></tr>
<tr><th>Notes</th><td><div class="line"></div><div class="line"></div></td></tr></table>
<table class="sig"><tr><td>Inspector:</td><td>Date:</td><td>Signature:</td></tr></table>
<p style="font-size:11px;color:#474744">After the visit, add a row to data/field_checks.csv so the app shows it on the spot card.</p>
</div></body></html>"""
