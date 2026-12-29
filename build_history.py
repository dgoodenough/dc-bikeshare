"""
Turn the trip files from before May 2020 into history.json. This only needs to run
once: those files no longer change, so the result is committed and extract_map_data.py
adds it to every rebuild.

Until March 2020 the files have a station name and number for each ride but no coordinates
and no bike type. Stations are placed from the newer files, by name first and then by
number. Every ride counts as classic, which includes the few e-bikes of the 2018-19 pilot.

April 2020 has the newer format but is handled here too: it logged some docks at two places
at once, which would mislead the station merging.

Usage:
    python build_history.py     # downloads about 660 MB to raw/history/
"""

import csv
import io
import json
import sys
import urllib.request
import zipfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from build_bikeshare_db import RAW_DIR, S3_BASE, download_all
from extract_map_data import HISTORY

FILES = ([str(y) for y in range(2010, 2018)]
         + [f"{y}{m:02d}" for y in (2018, 2019) for m in range(1, 13)]
         + ["202001", "202002", "202003", "202004"])

# Stations that closed or moved before May 2020, where the number is missing from the newer
# files or had passed to a dock somewhere else. Placed at the corner they are named after,
# from the Census Bureau's TIGER/Line 2024 roads.
CORNERS = {
    "12th & Army Navy Dr": (38.86292, -77.05192),
    "S George Mason Dr & 13th St S": (38.85618, -77.10037),
    "S Stafford & 34th St S": (38.83358, -77.08727),
    "Long Bridge Park/Long Bridge Dr & 6th St S": (38.86561, -77.04972),
    "New Jersey Ave & L St NW": (38.90374, -77.01417),
    "Taft St & E Gude Dr": (39.09423, -77.1325),
    "Ripley & Bonifant St": (38.99336, -77.0292),
    "Grand Park & Rose Ave": (39.05088, -77.11747),
}

# Spellings to count under a name the newer files use
SAME_AS = {
    "Fairfax Dr & Kenmore St": "GMU / Fairfax Dr & Kenmore St",
    "22nd & H  NW (disabled)": "22nd & H St NW",
    "Shirlington Transit Center / S Quincy & Randolph St":
        "Shirlington Transit Center / Quincy St & Randolph St",
}


def rows(zip_path):
    with zipfile.ZipFile(zip_path) as zf:
        for name in zf.namelist():
            if name.lower().endswith(".csv") and not name.startswith("__MACOSX/"):
                with zf.open(name) as raw:
                    reader = csv.reader(io.TextIOWrapper(raw, encoding="utf-8-sig", errors="replace"))
                    header = [h.strip().lower() for h in next(reader)]
                    for row in reader:
                        yield header, row


def count_rides(zip_path):
    """{(station name, number, year_month): rides} for one old file."""
    counts, columns = {}, None
    for header, row in rows(zip_path):
        if columns is None:
            columns = [header.index(c) for c in (
                ("start station", "start station number", "start date") if "start date" in header
                else ("start_station_name", "start_station_id", "started_at"))]
        name, number, start = (row[i].strip() for i in columns)
        key = (SAME_AS.get(name, name), number, start[:7])
        counts[key] = counts.get(key, 0) + 1
    return counts


def read_places(zip_path):
    """{(station name, number): [rides, lat_sum, lng_sum]} for one newer file."""
    places, columns = {}, None
    for header, row in rows(zip_path):
        if columns is None:
            columns = [header.index(c) for c in
                       ("start_station_name", "start_station_id", "start_lat", "start_lng")]
        name, number, lat, lng = (row[i].strip() for i in columns)
        if name and lat and lng:
            spot = places.setdefault((name, number.split(".")[0]), [0, 0.0, 0.0])
            spot[0] += 1
            spot[1] += float(lat)
            spot[2] += float(lng)
    return places


def first_places(zip_paths):
    """Where each station name, and each station number, first appears in the newer files."""
    by_name, by_number = {}, {}
    with ProcessPoolExecutor() as pool:
        for places in pool.map(read_places, zip_paths):
            # Busiest first, so a number shared by two names takes the main one
            for (name, number), (n, lat, lng) in sorted(places.items(), key=lambda kv: -kv[1][0]):
                where = (round(lat / n, 6), round(lng / n, 6))
                by_name.setdefault(name, where)
                by_number.setdefault(number, where)
    return by_name, by_number


def download(folder):
    folder.mkdir(parents=True, exist_ok=True)
    paths = []
    for stem in FILES:
        path = folder / f"{stem}-capitalbikeshare-tripdata.zip"
        if not (path.exists() and zipfile.is_zipfile(path)):
            print(f"  Downloading {path.name}")
            part = path.with_suffix(".part")
            urllib.request.urlretrieve(S3_BASE + path.name, part)
            part.replace(path)
        paths.append(path)
    return paths


def main():
    old_files = download(Path(RAW_DIR) / "history")
    newer_files = [path for _, _, path in download_all(Path(RAW_DIR))]
    # April 2020 last, for docks that were gone by May
    by_name, by_number = first_places(newer_files + old_files[-1:])

    trips, unplaced, stations = 0, {}, {}
    with ProcessPoolExecutor() as pool:
        for counts in pool.map(count_rides, old_files):
            for (name, number, ym), n in counts.items():
                trips += n
                where = CORNERS.get(name) or by_name.get(name) or by_number.get(number)
                if not where:
                    unplaced[name] = unplaced.get(name, 0) + n
                    continue
                info = stations.setdefault(name, {"lat": where[0], "lng": where[1], "months": {}})
                info["months"][ym] = info["months"].get(ym, 0) + n

    for info in stations.values():
        info["months"] = dict(sorted(info["months"].items()))
    with open(HISTORY, "w", encoding="utf-8") as f:
        json.dump({"trips": trips, "stations": dict(sorted(stations.items()))}, f, separators=(",", ":"))
    print(f"\n{trips:,} trips at {len(stations)} station names. Couldn't place: {unplaced or 'none'}")


if __name__ == "__main__":
    import build_history
    sys.exit(build_history.main())
