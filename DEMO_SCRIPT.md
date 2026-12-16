# SpeedSpot: 2-minute demo script

Run `python -m streamlit run app.py` and open the **Map & inspect** tab. Numbers below are from the 2026-12-11 OSM snapshot; re-check them on screen before you present.

**0:00 Problem (15 s).** "On NH 32, schools and bus stops sit beside traffic at 80 km/h. A District Road Safety Committee can't inspect every kilometre. Where should they go first?"

**0:15 What it is (15 s).** Point at the header and the four cards. "SpeedSpot ranks spots where fast traffic meets people with little *mapped* protection, using only OpenStreetMap. 10 spots on GST Road; 8 of 10 have no crossing, signal or calming mapped nearby."

**0:30 The map (20 s).** Click through #1, #2. "Numbers are rank; solid red is the selected spot and outlined red the top five. The thin circle is the 150 m zone people-places must fall in. Small grey dots are the places and dark dots are protection already mapped."

**0:50 One spot in detail (25 s).** Stay on #1. Mention the sidebar option that counts an opposite-direction bus stop once: with it on, Maruvathur drops to #5, so #1 is sensitive to that choice. "Score = exposure × speed × protection, shown term by term. The speed is *assumed* because the road has no maxspeed tag, and the app says so. The protection rows say *not mapped*, not *no crossing*: we don't know, so the checklist tells the inspector to confirm on site." Click **Download inspection sheet** to show the printable checklist.

**1:15 Honesty (25 s).** Show the yellow gap note, then the Ranking tab's *Stable top-5* column. "Only about 4% of the road has any mapped people-place nearby, so this ranks what OSM knows. We also re-scored under 810 different weights and radii: spots #1 and #2 stay on top most of the time; the middle ranks swap, so we don't oversell them."

**1:40 Validation and next step (20 s).** Say one of the two, whichever is true when you present:
- If `data/crashes.csv` has rows (it has 18 news-reported ones, placed only to a village or town): "We collected 18 news-reported crashes, but reports give a place name, not a point, so we can only run a coarse check: about 45% of village-level crashes fall in the top-10 zones against 38% of road by chance. That is inconclusive, and we say so. A real test needs exact crash locations." (read the exact lines from `python validate.py`)
- If it is empty: "Next step is checking the ranking against reported crashes. The tool is built (`validate.py`); we are collecting reports."
Close: "And every crossing an inspector finds goes back into OpenStreetMap, so the next ranking is better."

## Likely questions
- *Why these weights?* Judgement, not calibrated. That is why we ran the stability check.
- *Why so few spots?* OSM mapping is sparse here (3 schools, 8 bus stops in about 72 km). An experimental extended mode adds villages, but only lifts coverage to about 5%.
- *Does a mapped crossing mean the place is safe?* No. It halves the score; it does not prove safety.
- *No crash data in the score?* Correct, by design: crashes are used only to check the ranking afterwards.
