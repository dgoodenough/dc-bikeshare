"""
Bring the map up to date with the latest published month. Does nothing if there isn't one.

Rebuilds map_data.json from every monthly file, checks it against the current one,
then rebuilds bikeshare_map.html and the figures in README.md. The monthly GitHub
Action (.github/workflows/update-map.yml) runs this and commits the result.

Usage:
    python update_map.py
"""

import json
import re
import subprocess
import sys
import urllib.error
import urllib.request
from datetime import date
from pathlib import Path

from build_bikeshare_db import RAW_DIR, S3_BASE, download_all
from extract_map_data import OUTPUT, extract


def next_month(ym):
    year, month = map(int, ym.split("-"))
    return f"{year + month // 12}-{month % 12 + 1:02d}"


def is_published(ym):
    url = f"{S3_BASE}{ym.replace('-', '')}-capitalbikeshare-tripdata.zip"
    try:
        with urllib.request.urlopen(urllib.request.Request(url, method="HEAD"), timeout=60):
            return True
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return False
        raise


def month_totals(data):
    totals = dict.fromkeys(data["months"], 0)
    for info in data["stations"].values():
        for ym, v in info["months"].items():
            totals[ym] += v["e"] + v["c"]
    for info in data["dockless"].values():
        for ym, n in info["months"].items():
            totals[ym] += n
    return totals


def find_problems(old, new):
    """Reasons the new data looks wrong. Nobody reviews the monthly update, so be strict."""
    problems = []
    before, after = month_totals(old), month_totals(new)
    for ym, n in before.items():
        if abs(after.get(ym, 0) - n) > 0.01 * n:
            problems.append(f"{ym} went from {n:,} to {after.get(ym, 0):,} rides")
    for a, b in zip(new["months"], new["months"][1:]):
        if b != next_month(a):
            problems.append(f"months jump from {a} to {b}")
    for ym in new["months"]:
        year_ago = f"{int(ym[:4]) - 1}{ym[4:]}"
        if ym not in before and after[ym] < 0.4 * after.get(year_ago, 0):
            problems.append(f"{ym} has only {after[ym]:,} rides, against {after[year_ago]:,} a year earlier")
    return problems


def update_readme(data):
    path = Path("README.md")
    text = path.read_text(encoding="utf-8")
    first, last = (date(*map(int, ym.split("-")), 1).strftime("%B %Y")
                   for ym in (data["months"][0], data["months"][-1]))
    figures = (f"**{data['trips']:,} trips, {first} to {last}** ({len(data['months'])} months), "
               f"{len(data['stations'])} docked stations")
    text, n = re.subn(r"\*\*[\d,]+ trips, .*?\*\* \(\d+ months\), [\d,]+ docked stations",
                      lambda _: figures, text)
    if n != 1:
        sys.exit("Couldn't find the figures line in README.md")
    path.write_text(text, encoding="utf-8")


def main():
    with open(OUTPUT, encoding="utf-8") as f:
        old = json.load(f)
    upcoming = next_month(old["months"][-1])
    if not is_published(upcoming):
        print(f"{upcoming} isn't published yet. Nothing to do.")
        return

    new = extract([path for _, _, path in download_all(Path(RAW_DIR))])
    problems = find_problems(old, new)
    if problems:
        sys.exit("Not updating, the new data looks wrong:\n  " + "\n  ".join(problems))

    with open(OUTPUT, "w", encoding="utf-8") as f:
        json.dump(new, f, separators=(",", ":"))
    subprocess.run([sys.executable, "build_viz.py"], check=True)
    update_readme(new)

    added = sorted(set(new["stations"]) - set(old["stations"]))
    gone = sorted(set(old["stations"]) - set(new["stations"]))
    print(f"\nUpdated through {new['months'][-1]}: {new['trips']:,} trips")
    print(f"New station names: {', '.join(added) or 'none'}")
    print(f"Names merged into another station: {', '.join(gone) or 'none'}")


if __name__ == "__main__":
    main()
