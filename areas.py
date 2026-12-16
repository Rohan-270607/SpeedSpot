"""Study areas. Each one names the OpenStreetMap query and the data files that belong to it.

Add an area here, then: python fetch.py --area <key>   and   python app.py is unchanged (pick the area in the sidebar).
"""

AREAS = {
    "chennai": dict(
        label="National highways in and around Chennai",
        menu="Chennai and around",
        zoom=True,
        short="NH 16, 32, 48, 716 and 132B around Chennai",
        # south, west, north, east
        bbox=(12.65, 79.70, 13.45, 80.30),
        # national highways only: state and city roads were tried and left out (they are mostly urban, with assumed
        # speeds, and made the ranking unstable). NH 716 also matches NH 716A.
        ref="NH ?(48|32|16|716|132B)",
        osm="data/osm_chennai.json",
        extended="data/osm_chennai_extended.json",
        crashes="data/crashes_chennai.csv",
        blackspots="data/blackspots_chennai.csv",
        sensitivity="data/sensitivity_chennai.csv",
    ),
    "gst": dict(
        label="GST Road (NH 32), Chengalpattu to Tindivanam",
        menu="GST Road, Chengalpattu to Tindivanam",
        zoom=False,
        short="NH 32, Chengalpattu to Tindivanam",
        bbox=(12.20, 79.60, 12.72, 80.02),
        ref="NH ?32",
        ends={"NH 32": ("Chengalpattu", "Tindivanam")},
        osm="data/osm.json",
        extended="data/osm_extended.json",
        crashes="data/crashes.csv",
        blackspots="data/blackspots.csv",
        sensitivity="data/sensitivity.csv",
    ),
}
DEFAULT_AREA = "chennai"
