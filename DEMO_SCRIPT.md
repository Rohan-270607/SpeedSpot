# SpeedSpot: 2-minute demo script

Run `python -m streamlit run app.py` and open the **Map & inspect** tab. The default area is Chennai and around (national highways NH 16, 32, 48, 716 and 132B); numbers below are from the 2026-12-16 OSM snapshot, so re-check them on screen before you present. The GST Road pilot is in the sidebar's *Study area* menu.

**0:00 Problem (15 s).** "Around Chennai, schools, hospitals and bus stops sit beside highways with fast traffic. A District Road Safety Committee can't inspect every kilometre. Where should they go first?"

**0:15 What it is (15 s).** Point at the header and the four cards. "SpeedSpot ranks spots where fast traffic meets people with little *mapped* protection, using only OpenStreetMap. 87 spots on the national highways around Chennai; 77 of them have no crossing, signal or calming mapped nearby."

**0:30 The map (20 s).** Click through #1, #2. "Numbers are rank; solid red is the selected spot and outlined red the top five. The thin circle is the 150 m zone people-places must fall in. Small grey dots are the places and dark dots are protection already mapped."

**0:50 One spot in detail (25 s).** Stay on #1. Mention the sidebar option that counts an opposite-direction bus stop once; re-score with it on and say whether #1 changes (on the GST pilot it did, so the top spot can depend on that choice). "Score = exposure × speed × protection, shown term by term. The speed is *assumed* because the road has no maxspeed tag (true for 80 of the 87 spots), and the app says so; in towns that assumption is probably too high. The protection rows say *not mapped*, not *no crossing*: we don't know, so the checklist tells the inspector to confirm on site." Click **Download inspection sheet** to show the printable checklist.

**1:15 Honesty (25 s).** Show the yellow gap note, then the Ranking tab's *Stable top-5* column. "Only about 11% of the road has any mapped people-place nearby, so this ranks what OSM knows. We also re-scored under 810 different weights and radii: spots #1 and #2 stay in the top five almost every time; #3 to #6 most of the time; the rest swap places, so we present them as a shortlist."

**1:40 Validation and next step (20 s).** Say one of the two, whichever is true when you present:
- Chennai: "We collected 15 news-reported crashes on these highways. A report gives a place, not a point, so the test is coarse, and none of them falls near our top 10. So we do not claim the ranking predicts crashes: it ranks where people are exposed to fast traffic, which is what an inspector checks. Crashes are only slightly more common on stretches that hold any ranked spot. Next step: black-spot lists with km markers." (read the exact lines from `python validate.py`)
- GST pilot (`--area gst`): "We tested 18 news-reported crashes, placed only to a village or town: about 45% of village-level crashes fall in the top-10 zones against 38% of road by chance. That is inconclusive, and we say so."
Close: "And every crossing an inspector finds goes back into OpenStreetMap, so the next ranking is better."

## Likely questions
- *Why these weights?* Judgement, not calibrated. That is why we ran the stability check.
- *Why only 11% coverage?* OSM mapping is incomplete, and many people-places are not mapped at all. The ranking shows what is mapped; unmapped places are invisible.
- *Why not state highways and city roads?* We tried: 407 spots, mostly city roads with guessed speeds, and the order became unstable (only 55% of the top 5 held up, against 83% now). National highways are where speeds are high and they fit the theme.
- *Does a mapped crossing mean the place is safe?* No. It halves the score; it does not prove safety.
- *No crash data in the score?* Correct, by design: crashes are used only to check the ranking afterwards.
- *Does the crash data support the ranking?* No, not for Chennai: 15 coarse crashes, none near the top 10, and only a weak stretch-level signal. On the GST pilot, crashes tend to fall in stretches that hold a ranked spot (rank correlation +0.15 to +0.72 across stretch sizes and subsets), but there are only 18 coarse points at 8 places, so we call it encouraging, not proof. NHAI's named black spots are only placed to village level, so that cross-check says little.
