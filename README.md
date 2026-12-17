# SpeedSpot

Ranks spots on the national highways in and around Chennai where fast traffic meets people with little *mapped* protection, so a District Road Safety Committee knows which places to inspect first.

![SpeedSpot: key figures, corridor strip, ranked map and the selected spot's score sheet](docs/screenshot-map.jpg)

*Map and inspect: the header gives the key figures; the corridor strip shows where the ranked spots sit along their highway; the spot sheet breaks the score into exposure, speed and protection, with stability, speed basis and field-check status.*

## Theme and problem
Hackathon theme: **Safer Speeds on Rural Roads and Highways.** On highways like NH 32 and NH 48 around Chennai, schools, bus stops and markets sit beside traffic moving at 80 km/h or more. Committees have limited inspection time and no quick way to see which places combine high speed, many people and few safety features.

## Solution overview
SpeedSpot takes OpenStreetMap (OSM) data for a highway stretch, groups nearby people-places into spots, scores each spot, and shows a ranked map, a table, and a printable inspection dossier per spot. **Study area: the national highways in and around Chennai, NH 16, 32, 48, 716 and 132B** (box 12.65-13.45°N, 79.70-80.30°E; areas are defined in `areas.py`, and the sidebar switches between them). We also tried adding state and urban state highways: that gave 407 spots on 1137 km, mostly city roads with guessed speeds, and only 55% of the top 5 stayed in the top 5 under the stability check (83% with national highways only), so we kept to national highways, which also fit the theme. Our first pilot, **GST Road (NH 32), Chengalpattu to Tindivanam**, is kept as a second area with its own data and results (see Results). No ML, no database.

Beyond the ranking, the tool is built to be honest about its limits:
- "No crossing in the map" is always shown as **not mapped**, never "no crossing".
- Speeds that were not tagged in OSM are labelled **assumed**.
- A **stability check** re-scores under 810 plausible weight/radius choices and shows which spots stay on top.
- A **coverage warning** says how little of the road has any mapped people-place.
- On-site findings can be recorded (`data/field_checks.csv`) and show on the spot card.

| Ranking: inspection order, ties and stability | Method, caveats and the stability check |
|---|---|
| ![Ranking table with stability bars](docs/screenshot-ranking.jpg) | ![Method and stability table](docs/screenshot-method.jpg) |

## How it works
1. `fetch.py --area chennai` pulls the roads (`highway=trunk|primary` with a `ref` that matches the area's pattern) and features within 200 m of them from the Overpass API into `data/osm_chennai.json` (`--area gst` gives `data/osm.json`). Each highway keeps its own `ref`, so the strip and the stretch check work per highway.
2. `score.py`:
   - A people-place counts only if within **150 m** of the road. Places within **250 m** of each other (chained) form one spot.
   - **exposure** = sum of weights (school 3, marketplace 3, college 2, bus stop 2, hospital 1), at most 2 of each type.
   - **speed factor** = maxspeed / 100, using the nearest road segment to the spot centre. If missing: trunk 80, primary 65, labelled **assumed**.
   - **protection factor** = 0.5 if a crossing, traffic signal or traffic calming is mapped within 100 m of the spot centre, else 1.
   - **score** = exposure x speed factor x protection factor.
   - Site checks and fixes come from rules keyed to what is in the spot.
3. `app.py` (Streamlit + Folium): headline numbers, map with numbered spots, spot card (score term by term, protection, stability, field check, links to OSM/directions/OSM editor), corridor strip, tie markers, a printable dossier per spot (HTML to print as PDF) plus a plain-text checklist, ranking table with CSV download, method and stability tab.
4. `sensitivity.py` re-scores under 810 parameter variants (weights, radii, protection factor, assumed speeds) and reports how often each spot stays in the top 5.
5. `validate.py` compares real crash locations with the top 10 spots against a random baseline, with a confidence interval and a significance test. It uses a wider radius for crashes located only to a village or town.
6. `add_crash.py` adds one news-reported crash to the area's crash file (`data/crashes_chennai.csv`) after checking the date, source link, distance to the road and duplicates.

Choices not fixed by the brief: speed and protection are evaluated at the spot centre; `bus_station` is fetched but has no weight, so it does not affect scores; maxspeed in mph is converted to km/h; a divided road mapped as two parallel carriageways is counted once when measuring road length.

**Experimental extended mode (off by default).** `python fetch.py --extended` also fetches kindergartens and villages/hamlets into `data/osm_extended.json`; the app then offers an "Extended data" switch with weights of 3 and 2 that we chose ourselves. It is outside the specified scoring and is marked with a warning in the app.

## Setup and run
```powershell
python -m pip install -r requirements.txt
python fetch.py --area chennai  # optional: the snapshot is included. Areas: chennai (default), gst. Options: --bbox S W N E, --ref, --extended
python -m pytest tests -q       # 48 tests
python -m streamlit run app.py  # "python -m" works even if streamlit.exe is blocked by policy
python sensitivity.py           # ranking stability (add --area gst for the pilot)
python add_crash.py --search "place name"                       # find coordinates (verify on a map!)
python add_crash.py --lat 12.43 --lon 79.83 --date 2025-01-31 --url https://...   # add a real, sourced crash
python add_crash.py --lat 12.40768 --lon 79.81724 --date 2025-01-31 --url https://... --place "near Acharapakkam" --precision village --snap   # report names only a village
python validate.py              # after adding crashes (add --area gst for the pilot)
python segments.py              # stretch-level crash check and NHAI black-spot cross-check
```
The public Overpass servers are sometimes overloaded or erroring; `fetch.py` retries and tries mirrors. If it still fails, wait and rerun.

The app has a sidebar switch for **FAKE demo data** (a made-up road at 0°N 0°E) and shows a warning whenever it is on. It is used automatically only if no area has a snapshot. Tests also use synthetic data, never saved in `data/`.

Deploying to Streamlit Community Cloud: see `DEPLOY.md`. Demo script: `DEMO_SCRIPT.md`.

## Data or components
- **Data:** © OpenStreetMap contributors, [ODbL](https://www.openstreetmap.org/copyright), via the [Overpass API](https://overpass-api.de/). Snapshot time is stored in each snapshot (`meta.fetched_utc`). Map tiles © OpenStreetMap contributors. `add_crash.py --search` queries OSM's [Nominatim](https://nominatim.org/) geocoder (only the place text you type is sent).
- **Crashes:** one file per area (`lat,lon,date,source_url,place,precision,date_basis,source`). `data/crashes_chennai.csv` has 15 news-reported crashes on the national highways (2 with article links, 13 with only the outlet name from a team-collected sheet, `data/crash_sheet_raw.csv`, whose export lost the links: **TODO add them**). `data/crashes.csv` holds the GST pilot's 18 crashes, each with its link. `precision` is `exact`, `landmark` (a named flyover or junction, 500 m), `village` or `town`; `date_basis` says whether the crash date or only the article date is known. Coordinates for place-level rows are the named place snapped to the highway, so they are approximate. **TODO: exact crash locations, or black-spot lists with km markers, would allow a stricter test.**
- **Field checks:** `data/field_checks.csv` (`osm,checked_on,observer,crossing_on_site,footpath_on_site,notes`). **TODO: fill after visiting spots.** Currently empty.
- **Libraries:** [Streamlit](https://streamlit.io) (Apache-2.0), [Folium](https://python-visualization.github.io/folium/) (MIT) with [Leaflet](https://leafletjs.com) (BSD-2), [Requests](https://requests.readthedocs.io) (Apache-2.0), [pytest](https://pytest.org) (MIT). Python standard library for everything else.
- **Files:** `areas.py` (study areas), `fetch.py`, `score.py` (scoring, coverage, inspection sheet), `app.py`, `sensitivity.py`, `validate.py`, `segments.py`, `add_crash.py`, `fake_data.py`, `tests/`, `docs/`.

## Results
### Chennai and around (default area)
Fetched on 2026-12-16: 653 road ways (611 `trunk`, 42 `primary`) on NH 16, 32, 48, 716, 716A and 132B, about 292 km with divided carriageways counted once. `maxspeed` is tagged on only 22 of the 653 ways.

| school | college | marketplace | hospital | bus_station | bus_stop | crossing | traffic_signals | traffic_calming |
|---|---|---|---|---|---|---|---|---|
| 24 | 19 | 1 | 57 | 17 | 97 | 36 | 65 | 83 |

- **87 spots.** #1 is on NH 32 (GST Road) at Urapakkam: two bus stops, a hospital and three schools (score 8.8). #2 is on NH 32 further south: two bus stops and four hospitals (4.8). Ranks 3 to 6 tie at 4.0, and 15 spots (8 to 22) tie at 3.2; ties are ordered by exposure and then distance to the carriageway, which is a judgement, so read tied spots as a group.
- **77 of 87 spots have no crossing, signal or calming mapped** within 100 m, and **80 of 87 use an assumed speed** (80 km/h for trunk roads). Some stretches run through towns, where that assumption is probably too high.
- Only about **11%** of the road has a mapped people-place within 150 m.
- **Stability** (810 variants): #1 stays in the top 5 in 100% of variants and #2 in 98%; #3 to #6 in 65% to 82%; ranks 7 and below rarely (mostly under 10%). On average 83% of the default top 5 stay in the top 5. So the top two are robust and the next four are a shortlist.
- Ranks 3 to 5 are in Kanchipuram town on NH 132B, a busy urban stretch with an assumed speed.
- **Crash validation: 15 news-reported crashes; the top 10 catch none of them.** We kept only crashes the report puts on one of these national highways inside the study box; crashes on city streets, state highways, the Outer Ring Road or OMR, and places outside the box (Madurantakam, Mahabalipuram, Tiruttani and others) were left out. Each crash is placed at the named village (7) or town (8, sharing 3 points) and snapped to the highway. **None** of the 15 falls within 1500 m (village) or 3000 m (town) of a top-10 spot, against 9.7% and 18.4% of road length by chance. The coarser stretch check (`segments.py`) is mildly positive: 9 to 12 of 15 crashes fall in 2 to 5 km stretches holding a ranked spot, against 5.6 to 8.1 by chance (rank correlation +0.14 to +0.24, shuffle test P = 0.02 to 0.10), but four stretch sizes were tried and the crashes sit at only 10 distinct places. **So the top 10 do not point at where these crashes happened; at best, crashes are slightly more common on stretches that hold any ranked spot.** The sample is small and coarse, and news skews to fatal and major crashes, so this is a first look, not a verdict. The ranking scores exposure of people, not crash history, so the two need not agree.

### Pilot: GST Road (NH 32), Chengalpattu to Tindivanam
Run with `--area gst`. Fetched on 2026-12-11 (112 road segments, all `trunk`; `maxspeed` tagged on 59):

| school | college | marketplace | hospital | bus_station | bus_stop | crossing | traffic_signals | traffic_calming |
|---|---|---|---|---|---|---|---|---|
| 3 | 1 | 0 | 3 | 1 | 8 | 6 | 0 | 21 |

- **10 spots**. With the specified scoring, #1 is two bus stops at Maruvathur (12.43°N 79.83°E, score 3.2), then two schools (2.4 each). Equal scores are ordered by exposure, then by how close the nearest place is to the carriageway (our judgement, not a calibrated rule).
- 8 of 10 spots have no crossing, signal or calming mapped within 100 m; 5 of 10 use an assumed speed.
- Only about **4%** of the 72 km of road (divided carriageways counted once) has a mapped people-place within 150 m.
- **Stability** (810 parameter variants): spot #1 stays in the top 5 in 100% of variants and #2 in 87%; #3 in 56%; the rest in 9% to 68%. On average 70% of the default top 5 remain in the top 5. So only the top two are robust; ranks 3 to 10 are close to ties and should be read as a shortlist, not an order.
- **Reading aids in the app:** a corridor strip (all spots along the highway; teal where a people-place is mapped), score bars (exposure, speed, protection), a confidence strip per spot (stability, speed tagged or assumed, field-check status), tie markers where scores are equal, and a printable dossier per spot (download the HTML and print it to PDF) with blank on-site boxes.
- **Optional merge of opposite-direction bus stops** (sidebar toggle, off by default, goes beyond the brief). On a divided road each direction has its own stop, so the two Maruvathur stops (same name, 67 m apart) give exposure 4. With the option on, a stop and its same-name twin within 80 m count once: Maruvathur falls from #1 to #5 (score 1.6) and the two schools lead (2.4). So the #1 result depends on this one choice; check it on site before relying on it. Unnamed stops are never merged. Command line: `python sensitivity.py --merge-stops`.
- **Extended mode:** the same snapshot has 0 kindergartens and 7 villages/hamlets near the road, giving 15 spots and lifting coverage to about 5%. That helps little: the gap is in what OSM contains.
- **Crash validation: a first, weak check; no accuracy claim.** `data/crashes.csv` holds 18 crashes from news reports (2018 to Sep 2026, mostly DT Next), each with its link. Reports name a village or town, never a coordinate, so each is placed at the named place, snapped onto the highway, and labelled `village` or `town`. That cannot support the 300 m test, so `validate.py` uses a wider radius (1500 m / 3000 m) and compares against a baseline for that radius. Result: 5 of 11 village-level crashes fall inside the top-10 zones (45.5%, 95% CI 21% to 72%) against 37.6% of road length (1.2x, P = 0.40 for that many hits by chance); 6 of 7 town-level crashes (85.7%) against 62.1% (1.4x, P = 0.19). **Both are inconclusive:** the samples are tiny, the zones are so wide that most of the road counts as near a spot, and the crashes sit at only 5 and 3 distinct points (five Madurantakam crashes share one point). Treat this as a first look, not evidence. Two reports were left out: Velangampadi lies south of the study stretch, and Mamandur could not be placed. A second, coarser check (`python segments.py`) cuts the highway into 2 to 5 km stretches and asks whether stretches holding a ranked spot also hold more of the reported crashes. The correlation is positive at every stretch size and for every subset (+0.15 to +0.72), and the shuffle test gives P = 0.01 to 0.16, but four sizes were tried, the crashes sit at only 8 distinct places, and town-level points sit at town centres, where mapped hospitals and bus stops also are. So it is **weakly encouraging, not evidence**. Against NHAI's three black spots named in a 2024 report (`data/blackspots.csv`, placed only to village or town), the nearest ranked spot is 3.8, 2.6 and 0.3 km away, where chance puts a spot within 3 km of two thirds of the road, so this says little. A real test needs crashes with exact locations (for example from police or NHAI records) and 30+ of them. News-reported crashes also skew to fatal and major ones.
- 48 automated tests pass (scoring, parameters, clustering, study areas and the multi-highway network, protection, "not mapped" wording, stability, crash checks, validation maths, and an app smoke test on real and fake data).

**Where it fails** (the figures are from the GST pilot; the Chennai area has the same weaknesses, plus the assumed urban speeds noted above):
- **Sparse OSM data.** About 72 km of highway has only 3 schools and 8 bus stops mapped, far fewer than exist. The ranking reflects what is mapped, not what is on the ground. Villages, shops and unmapped schools are invisible.
- **Mapped protection is also incomplete**, so "not mapped" may hide real crossings; the 21 calming features against 0 signals suggests uneven mapping.
- **Speeds are mostly assumed** for half the spots, and posted limits are not actual speeds.
- **No traffic volume, crash history or pedestrian counts** enter the score; weights and the 0.5 factor are judgement, not calibrated (the stability check shows how much that matters).
- Single-linkage clustering can chain distant places into one spot; most spots hold only one place, and many scores tie (ties are broken as described above, which is a judgement).
- Suggestions are prompts for inspection, not engineering designs.
- Not yet verified on site: nothing in `data/field_checks.csv` yet.

## Demo and pitch links
- Demo video: [docs/SpeedSpot_demo_film.mp4](docs/SpeedSpot_demo_film.mp4) (1 min 10 s, 1080p: a walkthrough of the real app, with an original soundtrack). Online link: TODO once uploaded.
- Pitch deck: [docs/SpeedSpot_pitch_deck.pdf](docs/SpeedSpot_pitch_deck.pdf) (10 slides) with [speaker notes](docs/speaker_notes.txt). Online version: [SpeedSpot pitch deck (Chennai)](https://claude.ai/artifact/LDiEVm8zFVGm4FFWkAUzXS) (private until shared, so share it before submitting this link)
- Repository: [github.com/Rohan-270607/SpeedSpot](https://github.com/Rohan-270607/SpeedSpot). Live app: TODO

## Team
Syntax Syndicate:
- Rohan Nanda P: team lead
- Afrya J: data and mapping
- R Jovitha Evangelin: design and user experience
- Kavin Arasu S: scoring and testing
