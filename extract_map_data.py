"""
Aggregate every monthly trip file into the compact JSON the map is built from.
Reads the zips in raw/ directly (downloading any that are missing), one process per
CPU core, so it doesn't need the SQLite DB and takes about a minute. Rides from before
May 2020 come from history.json.

Usage (in notebook or terminal):
    %run extract_map_data.py
    # or: python extract_map_data.py
"""

import csv
import io
import json
import re
import zipfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from build_bikeshare_db import RAW_DIR, download_all
from merge_stations import merge_stations

OUTPUT = "map_data.json"
HISTORY = "history.json"  # rides before May 2020, from build_history.py

# Dockless rides have no station name. The source rounds their coordinates to
# 2 decimals, so 0.01 degree cells (~1 km) are as fine as they get.
GRID = 0.01

# Rides to look back over when placing a station
MIN_LOCATION_RIDES = 20


def current_location(bins_by_month):
    """
    Where a station is now, from {year_month: {(lat, lng) bin: [rides, lat_sum, lng_sum]}}.

    Stations move without changing name, and a few rides carry wild GPS readings, so
    neither the first month nor a plain average is reliable. Start at the latest month,
    go back until there are enough rides, and use the most common ~10 m spot.
    """
    pooled = {}
    rides = 0
    for ym in sorted(bins_by_month, reverse=True):
        for spot, (n, lat_sum, lng_sum) in bins_by_month[ym].items():
            cur = pooled.setdefault(spot, [0, 0.0, 0.0])
            cur[0] += n
            cur[1] += lat_sum
            cur[2] += lng_sum
            rides += n
        if rides >= MIN_LOCATION_RIDES:
            break
    _, (n, lat_sum, lng_sum) = max(pooled.items(), key=lambda kv: (kv[1][0], kv[0]))
    return round(lat_sum / n, 6), round(lng_sum / n, 6)


def first_location(bins_by_month):
    """Average position in the first month, which is what merge_stations compares."""
    spots = bins_by_month[min(bins_by_month)].values()
    n = sum(s[0] for s in spots)
    return round(sum(s[1] for s in spots) / n, 6), round(sum(s[2] for s in spots) / n, 6)


def read_month(zip_path):
    """
    Aggregate one zip. Returns (trips, stations, dockless):
      stations: {(name, year_month): [electric, classic, {(lat, lng) bin: [rides, lat_sum, lng_sum]}]}
      dockless: {(lat_cell, lng_cell, year_month): rides}
    """
    trips, stations, dockless = 0, {}, {}
    with zipfile.ZipFile(zip_path) as zf:
        # Zips made on a Mac carry "__MACOSX/._name.csv" metadata files that aren't CSVs
        csv_names = [n for n in zf.namelist()
                     if n.lower().endswith(".csv") and not n.startswith("__MACOSX/")]
        for csv_name in csv_names:
            with zf.open(csv_name) as raw:
                reader = csv.reader(io.TextIOWrapper(raw, encoding="utf-8-sig", errors="replace"))
                header = [h.strip().lower() for h in next(reader)]
                # A renamed column raises here instead of quietly dropping a month
                i_name, i_start, i_type, i_lat, i_lng = (header.index(c) for c in (
                    "start_station_name", "started_at", "rideable_type", "start_lat", "start_lng"))
                for row in reader:
                    trips += 1
                    if not row[i_lat] or not row[i_lng]:
                        continue
                    lat, lng = float(row[i_lat]), float(row[i_lng])
                    ym = row[i_start][:7]
                    name = row[i_name].strip()
                    electric = "electric" in row[i_type].lower()
                    if name:
                        s = stations.setdefault((name, ym), [0, 0, {}])
                        s[0 if electric else 1] += 1
                        spot = s[2].setdefault((round(lat, 4), round(lng, 4)), [0, 0.0, 0.0])
                        spot[0] += 1
                        spot[1] += lat
                        spot[2] += lng
                    elif electric:
                        cell = (round(lat / GRID), round(lng / GRID), ym)
                        dockless[cell] = dockless.get(cell, 0) + 1
    if not trips:
        raise ValueError(f"No trips found in {zip_path}")
    for *_, ym in [*stations, *dockless]:
        if not re.fullmatch(r"20\d\d-[01]\d", ym):
            raise ValueError(f"Unexpected date format in {zip_path}: {ym!r}")
    return trips, stations, dockless


def extract(zip_paths):
    """Combine monthly zips into {"trips", "months", "stations", "dockless"}."""
    trips, stations, bins, cells, months = 0, {}, {}, {}, set()
    with ProcessPoolExecutor() as pool:
        for n, month_stations, month_dockless in pool.map(read_month, zip_paths):
            trips += n
            # A file can hold a few rides that started late in the previous month
            for (name, ym), (e, c, spots) in month_stations.items():
                months.add(ym)
                info = stations.setdefault(name, {"lat": None, "lng": None, "months": {}})
                counts = info["months"].setdefault(ym, {"e": 0, "c": 0})
                counts["e"] += e
                counts["c"] += c
                pooled = bins.setdefault(name, {}).setdefault(ym, {})
                for spot, sums in spots.items():
                    pooled[spot] = [a + b for a, b in zip(pooled.get(spot, (0, 0.0, 0.0)), sums)]
            for (lat, lng, ym), n in month_dockless.items():
                months.add(ym)
                cell = cells.setdefault((lat, lng), {})
                cell[ym] = cell.get(ym, 0) + n

    with open(HISTORY, encoding="utf-8") as f:
        history = json.load(f)
    trips += history["trips"]
    for name, old in history["stations"].items():
        months.update(old["months"])
        info = stations.setdefault(name, {"lat": None, "lng": None, "months": {}})
        for ym, n in old["months"].items():
            info["months"].setdefault(ym, {"e": 0, "c": 0})["c"] += n
        # Stations still around in the newer files are placed from those
        if name not in bins:
            lat, lng = old["lat"], old["lng"]
            bins[name] = {max(old["months"]): {(lat, lng): [1, lat, lng]}}

    months = sorted(months)
    stations = {name: {**info, "months": dict(sorted(info["months"].items()))}
                for name, info in sorted(stations.items())}

    # Fold renamed / re-docked stations into one record each (see merge_stations.py).
    # Merging compares first locations: a temporary dock often logs its last rides back at
    # the original spot, so comparing current ones would fold it into the original.
    for name, info in stations.items():
        info["lat"], info["lng"] = first_location(bins[name])
    merge_stations(stations, months)
    for name, info in stations.items():
        info["lat"], info["lng"] = current_location(bins[name])

    dockless = {}
    for (lat, lng), counts in sorted(cells.items()):
        lat, lng = round(lat * GRID, 2), round(lng * GRID, 2)
        dockless[f"{lat:.2f},{lng:.2f}"] = {"lat": lat, "lng": lng, "months": counts}

    return {"trips": trips, "months": months, "stations": stations, "dockless": dockless}


def main():
    zip_paths = [path for _, _, path in download_all(Path(RAW_DIR))]
    print(f"\nAggregating {len(zip_paths)} months...")
    data = extract(zip_paths)
    print(f"  {data['trips']:,} trips, {data['months'][0]} to {data['months'][-1]}")
    print(f"  {len(data['stations'])} stations, {len(data['dockless'])} dockless cells")
    with open(OUTPUT, "w", encoding="utf-8") as f:
        json.dump(data, f, separators=(",", ":"))
    print(f"\nWrote {OUTPUT}")


if __name__ == "__main__":
    # Import by name so worker processes can find read_month, including from a notebook
    import extract_map_data
    extract_map_data.main()
