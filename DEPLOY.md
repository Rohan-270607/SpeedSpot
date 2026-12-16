# Deploying SpeedSpot (optional, so judges can open a link)

Publishing is your decision: it puts the project on the internet. Nothing here has been done for you.

## Streamlit Community Cloud (free)
1. Put the `speedspot` folder in a GitHub repository (public is simplest). `data/osm.json` is included, so the app works without a live fetch.
2. Go to https://share.streamlit.io, sign in with GitHub, choose **Create app**, pick the repo and set the main file to `app.py`.
3. The platform installs `requirements.txt` automatically. Wait for the build, then open the link.
4. Paste the link into the README under "Demo and pitch links".

## Before you publish
- Check `data/crashes.csv` contains only rows with a real, public `source_url`. Crash locations from news reports are public, but do not add names or private details.
- The app writes nothing to disk and calls no external service while running, except the map tiles from OpenStreetMap (https://operations.osmfoundation.org/policies/tiles/). Light demo traffic is fine; heavy traffic is not.
- Run `python -m pytest -q` first.

## If your PC blocks `streamlit.exe`
Use `python -m streamlit run app.py` instead.
