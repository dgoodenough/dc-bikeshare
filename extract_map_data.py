"""
Extract station-level monthly data for the interactive map visualization.
Run this locally — it queries the SQLite DB and writes a compact JSON file.

Usage (in notebook or terminal):
    %run extract_map_data.py
    # or: python extract_map_data.py
"""

import sqlite3
import json
from pathlib import Path

from merge_stations import merge_stations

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


OUTPUT = "map_data.json"

db = sqlite3.connect("capitalbikeshare.db")
db.row_factory = sqlite3.Row

print("Querying all station monthly data (this may take a few minutes)...")

# 1. Station monthly data — no geographic filter
station_monthly = db.execute("""
    SELECT
        start_station_name AS name,
        year_month,
        ROUND(start_lat, 4) AS lat_bin,
        ROUND(start_lng, 4) AS lng_bin,
        COUNT(*) AS rides,
        SUM(start_lat) AS lat_sum,
        SUM(start_lng) AS lng_sum,
        SUM(CASE WHEN is_electric = 1 THEN 1 ELSE 0 END) AS electric,
        SUM(CASE WHEN is_electric = 0 THEN 1 ELSE 0 END) AS classic
    FROM trips
    WHERE start_station_name != ''
      AND start_lat IS NOT NULL
      AND start_lng IS NOT NULL
    GROUP BY start_station_name, year_month, lat_bin, lng_bin
    ORDER BY start_station_name, year_month
""")

# Organize into {station_name: {lat, lng, months: {ym: {e, c}}}}
stations = {}
bins = {}
for r in station_monthly:
    name, ym = r["name"], r["year_month"]
    if name not in stations:
        stations[name] = {"lat": None, "lng": None, "months": {}}
        bins[name] = {}
    month = stations[name]["months"].setdefault(ym, {"e": 0, "c": 0})
    month["e"] += r["electric"]
    month["c"] += r["classic"]
    bins[name].setdefault(ym, {})[(r["lat_bin"], r["lng_bin"])] = (
        r["rides"], r["lat_sum"], r["lng_sum"])

for name, info in stations.items():
    info["lat"], info["lng"] = first_location(bins[name])

print(f"  Unique stations: {len(stations)}")

# 2. Dockless rides: aggregate into 0.01 degree cells (~1 km)
#    These are rides with no station name but valid lat/lng. The source rounds their
#    coordinates to 2 decimals, so no finer grid is possible.
print("Querying dockless e-bike rides (may also take a few minutes)...")

GRID = 0.01  # ~1 km cells

dockless_monthly = db.execute("""
    SELECT
        ROUND(start_lat / {grid}, 0) * {grid} AS glat,
        ROUND(start_lng / {grid}, 0) * {grid} AS glng,
        year_month,
        COUNT(*) AS cnt
    FROM trips
    WHERE (start_station_name = '' OR start_station_name IS NULL)
      AND start_lat IS NOT NULL
      AND is_electric = 1
    GROUP BY glat, glng, year_month
""".format(grid=GRID)).fetchall()

print(f"  Dockless grid-month rows: {len(dockless_monthly)}")

# Organize into grid cells
dockless = {}
for r in dockless_monthly:
    key = f"{r['glat']:.3f},{r['glng']:.3f}"
    if key not in dockless:
        dockless[key] = {"lat": r["glat"], "lng": r["glng"], "months": {}}
    dockless[key]["months"][r["year_month"]] = r["cnt"]

print(f"  Unique grid cells: {len(dockless)}")

# 3. Get all months
months = [r[0] for r in db.execute(
    "SELECT DISTINCT year_month FROM trips ORDER BY year_month"
).fetchall()]

print(f"  Months: {months[0]} to {months[-1]} ({len(months)} total)")

db.close()

# 4. Fold renamed / re-docked stations into one record each (see merge_stations.py)
#    Merging compares first locations: a temporary dock often logs its last rides back at
#    the original spot, so comparing current ones would fold it into the original.
groups = merge_stations(stations, months)
for name, info in stations.items():
    info["lat"], info["lng"] = current_location(bins[name])
print(f"  Merged {sum(len(a) for _, a in groups)} renamed station records into "
      f"{len(groups)} stations ({len(stations)} stations remain)")

# 5. Write JSON
output = {
    "months": months,
    "stations": stations,
    "dockless": dockless
}

out_path = Path(OUTPUT)
with open(out_path, "w") as f:
    json.dump(output, f, separators=(",", ":"))

size_mb = out_path.stat().st_size / 1024 / 1024
print(f"\nWrote {OUTPUT} ({size_mb:.1f} MB)")
print("You're ready to build the viz!")
