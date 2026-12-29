"""
Save how many e-bikes and classic bikes are at every station right now, and where the
dockless e-bikes are parked, from Capital Bikeshare's live feed. The feed keeps no history, so a GitHub Action
(.github/workflows/log-bikes.yml) runs this every 15 minutes and stores the files on the
ebike-log branch.

Writes to the given folder:
    YYYY/MM/DD/HHMM.csv            one row per station, named for the feed's own time in UTC
    YYYY/MM/DD/HHMM-dockless.csv   one row per parked dockless e-bike. The feed seems to keep a
                                   bike's id while it stays parked, so ids show how long it sat
    stations.csv                   station numbers, names, locations and dock counts

Usage:
    python log_bikes.py FOLDER
"""

import csv
import json
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

FEED = "https://gbfs.lyft.com/gbfs/2.3/dca-cabi/en/"
MIN_STATIONS = 500  # there are about 880; far fewer means a broken feed


def fetch(name, feed=FEED):
    request = urllib.request.Request(f"{feed}{name}.json", headers={"User-Agent": "dc-bikeshare-log"})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                return json.load(response)
        except (OSError, ValueError) as e:
            error = e
            time.sleep(5 * (attempt + 1))
    # The feed being down now and then isn't worth a failed run and an email
    print(f"::warning::Couldn't read {name}, so it's missing from this snapshot: {error}")
    sys.exit(0)


def write_csv(path, header, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(header)
        writer.writerows(rows)


def main(folder, feed=FEED):
    info = {s["station_id"]: s for s in fetch("station_information", feed)["data"]["stations"]}
    status = fetch("station_status", feed)

    rows = []
    for s in status["data"]["stations"]:
        if s["station_id"] not in info:
            continue
        ebikes = s["num_ebikes_available"]
        rows.append([info[s["station_id"]]["short_name"], ebikes, s["num_bikes_available"] - ebikes,
                     s.get("num_bikes_disabled", 0), s["num_docks_available"], int(s["is_renting"])])
    if len(rows) < MIN_STATIONS:
        sys.exit(f"Only {len(rows)} stations in the feed")

    updated = datetime.fromtimestamp(status["last_updated"], timezone.utc)
    write_csv(Path(folder) / f"{updated:%Y/%m/%d/%H%M}.csv",
              ["station", "ebikes", "classic", "disabled", "empty_docks", "renting"], sorted(rows))
    write_csv(Path(folder) / "stations.csv", ["station", "name", "lat", "lng", "docks"],
              sorted([s["short_name"], s["name"], round(s["lat"], 6), round(s["lon"], 6), s.get("capacity", "")]
                     for s in info.values()))
    print(f"{updated:%Y-%m-%d %H:%M} UTC: {len(rows)} stations, {sum(r[1] for r in rows):,} e-bikes, "
          f"{sum(r[2] for r in rows):,} classic, {sum(r[1] == 0 for r in rows)} stations without an e-bike")

    # Last, so the station counts are kept if this part of the feed is down
    parked = [[b["bike_id"][:8], round(b["lat"], 5), round(b["lon"], 5), round(b["current_range_meters"] / 1000, 1)]
              for b in fetch("free_bike_status", feed)["data"]["bikes"]]
    write_csv(Path(folder) / f"{updated:%Y/%m/%d/%H%M}-dockless.csv", ["bike", "lat", "lng", "range_km"], sorted(parked))
    print(f"{len(parked):,} dockless e-bikes")


if __name__ == "__main__":
    main(*sys.argv[1:])
