# Capital Bikeshare Station Usage Map

**[View the live map →](https://dgoodenough.github.io/dc-bikeshare/)**

I built this to answer one question: why do some Capital Bikeshare stations get
pulled, and why do some never get e-bikes? The one I had in mind turned out to be
among the worst-performing in the system, so stocking it wasn't worth it. Answering
that turned into an interactive month-by-month map of every station's ridership
across the DC region, built to be lightweight and honestly just fun to scroll
through.

**57,766,675 trips, September 2010 to November 2026** (195 months), 972 docked stations plus
~1,000 dockless e-bike grid cells. Python standard library plus one Leaflet HTML
file: no pandas, no build tooling, no API keys.

![python](https://img.shields.io/badge/python-3.8%2B-blue) ![deps](https://img.shields.io/badge/dependencies-stdlib%20only-green)

## What it does

- **Shows the mode change over time.** One marker per station, sized by ride volume
  and drawn as a pie of electric (teal) vs classic (blue) trips, with orange grid
  cells for dockless e-bikes binned to ~1 km (the source rounds their coordinates). A month slider with
  play/speed controls and arrow-key stepping, and live totals per month. Click a
  station for a stacked bar chart of its monthly electric vs classic rides across
  the whole period, or a dockless cell for its monthly ride counts; clicking a bar
  jumps the map to that month. The clear
  macro story is e-bikes overtaking classic. Up close you can watch stations appear
  and disappear, including a few that clearly got shifted a block during construction
  and moved back a few months later.
- **Answers the original question.** Search for any station, or open the rankings:
  fewest rides, closed stations (with the likely replacement when one opened nearby),
  fewest e-bikes, and most rides.
- **Charts any area, or the whole system.** Draw a loop around an area to see its
  ridership history, and the rankings narrow to the stations inside it. The system
  chart adds up every station and dockless ride. Any chart can expand to fill the map.
- **Shows where rides come from.** The heatmap ranks the ground from densest to
  sparsest and colors it in ten bands, each holding 10% of that month's rides. It
  follows the month slider, so you can play it and watch the center shift.
- **Goes back to the start.** Every ride since the system opened in September 2010. The
  source doesn't record bike type before April 2020, so earlier rides all show as
  classic, including the few e-bikes of the 2018-19 pilot.
- **Shows what's there now.** **Live now** is a separate part of the page, with the e-bikes, classic bikes and empty
  docks at every station and each parked dockless e-bike, read from Capital Bikeshare's
  public feed every minute. This is the one part that needs a connection to their servers.
- **Runs on nothing, on purpose.** The whole pipeline is standard-library Python, and
  the map is a single self-contained HTML file with the data embedded. No
  dependencies to install, no server, no keys. It opens in any browser and should
  still run years from now. Lightweight-and-fun-to-scroll drove every choice.
- **Reproducible from the raw source.** One command downloads every monthly trip zip
  from the public Capital Bikeshare bucket, aggregates tens of millions of trips to
  station-months in under a minute, and inlines the result into the map.
- **Keeps itself current.** A GitHub Action checks for a new month, rebuilds the map,
  and publishes it. If the new data looks wrong, it stops and leaves the map alone.

## How it works

```
extract_map_data.py     →  map_data.json         (download, aggregate to station-months, merge renamed stations)
build_viz.py            →  bikeshare_map.html     (embed JSON into the template)
```

| File | Role |
|---|---|
| `update_map.py` | The one command to run. If a new month is out, runs both steps above, checks that past months haven't changed and the new one isn't suspiciously small, and updates the figures in this README. |
| `extract_map_data.py` | Reads the monthly zips in parallel into a compact `map_data.json`: per-station monthly electric/classic counts, plus dockless e-bike rides grid-binned to ~1 km cells. Places each station where its latest rides start. |
| `build_history.py` | Already run; here for the record. Turned the files from 2010 to April 2020 into `history.json`, which `extract_map_data.py` adds to every rebuild. Those files have no coordinates or bike type, so stations are placed by name and number from the newer files, or at their street corner for 8 that had moved or closed. |
| `merge_stations.py` | Folds records that are one physical dock into one station: renames ("Lee Hwy" → "Langston Blvd"), typo variants, and short closures where a dock comes back under a new name. The rule is within 30 m (100 m if the names match apart from punctuation), almost never active in the same month, and at most 12 months apart. Called by `extract_map_data.py`. |
| `build_viz.py` | Inlines `map_data.json` into the Leaflet HTML template and writes `bikeshare_map.html`. |
| `.github/workflows/update-map.yml` | Runs `update_map.py` on the 6th, 10th and 15th of each month and publishes any change. Can also be started by hand from the Actions tab. |
| `log_bikes.py` | Saves how many e-bikes and classic bikes are at each station, and where dockless e-bikes are parked, from the live feed, which keeps no history. `.github/workflows/log-bikes.yml` runs it every 15 minutes through `save_snapshot.sh` and stores the files on the [`ebike-log`](https://github.com/dgoodenough/dc-bikeshare/tree/ebike-log) branch. The map doesn't use them yet. |
| `build_bikeshare_db.py` | Downloads the zips. Run on its own, it also loads every trip into a SQLite DB for exploring (`start_date`, `start_hour`, `year_month`, `is_electric`, 10 indexes, and a `station_summary` view). The map doesn't need the DB. |
| `bikeshare_explore.ipynb` | Notebook of queries against that DB, with recorded outputs from March 2026: trips per month, top stations, bike-type and member/casual splits, hour-of-day, and electric-share leaders. |

```bash
python update_map.py           # ~1.1 GB of downloads the first time, then rebuilds the map
python build_bikeshare_db.py   # optional: the 10 GB DB for the notebook
```

The downloads (`raw/`) and the DB are `.gitignore`d. `map_data.json` and
`bikeshare_map.html` are committed, so you can open the map without running anything.
If its background is blank when opened from disk, run `python -m http.server` in this
folder and go to `http://localhost:8000`: OpenStreetMap expects requests to come from
a web page.

## Data source and attribution

Trip data: [Capital Bikeshare System Data](https://capitalbikeshare.com/system-data),
published under the [Capital Bikeshare Data License Agreement](https://ride.capitalbikeshare.com/data-license-agreement).
This repository contains only derived aggregates and the code that produces them.
Basemap tiles © OpenStreetMap contributors.

## License

Code is [MIT](LICENSE) licensed. The underlying trip data remains subject to Capital
Bikeshare's data license linked above.
