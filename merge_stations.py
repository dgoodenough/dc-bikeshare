"""
Merge station records that are really one physical station.

Capital Bikeshare renames stations ("Lee Hwy" -> "Langston Blvd"), fixes typos, and
sometimes pulls a dock for a few months of construction before putting it back under a
slightly different name. Each name becomes its own station in map_data.json, which
splits one dock's history across several markers.

Two stations are merged when they sit within MAX_DISTANCE_M of each other and are
essentially never active in the same month (at most MAX_OVERLAP_MONTHS, which covers
the month a rename happens), with no more than MAX_GAP_MONTHS between one going quiet
and the other starting. Two docks that really coexist side by side are active together
for years, so they never meet the overlap rule. A temporary relocation a block or more
away is left alone.

Names that match apart from case, punctuation or a missing "St" are allowed up to
MAX_SAME_NAME_DISTANCE_M, and are merged first.

The merged station takes the name of the most recently active record. Distances use
whatever lat/lng the records carry; extract_map_data.py passes each station's first
location, then places the merged stations at their current one.
"""

import math
import re

MAX_DISTANCE_M = 30
MAX_SAME_NAME_DISTANCE_M = 100
MAX_OVERLAP_MONTHS = 2
MAX_GAP_MONTHS = 12


def _distance_m(a, b):
    dy = (a["lat"] - b["lat"]) * 111_320
    dx = (a["lng"] - b["lng"]) * 111_320 * math.cos(math.radians((a["lat"] + b["lat"]) / 2))
    return math.hypot(dx, dy)


def _name_key(name):
    """Name without case, punctuation or "St", so typo variants compare equal."""
    words = re.sub(r"[^a-z0-9]+", " ", name.lower().replace("&", " and ")).split()
    return " ".join(w for w in words if w not in ("st", "and"))


def merge_stations(stations, months):
    """Merge in place. Returns a list of (kept_name, [absorbed names]) groups."""
    # Matching names first: a short-lived typo then joins its own station, not
    # whichever other dock happens to be closest
    absorbed_by = {}
    for same_name in (True, False):
        for keep, absorbed in _merge_pass(stations, months, same_name):
            for n in absorbed:
                absorbed_by.setdefault(keep, []).extend([*absorbed_by.pop(n, []), n])
    return sorted(absorbed_by.items())


def _merge_pass(stations, months, same_name):
    max_distance = MAX_SAME_NAME_DISTANCE_M if same_name else MAX_DISTANCE_M
    month_idx = {m: i for i, m in enumerate(months)}

    def active(info):
        return sorted(month_idx[m] for m, v in info["months"].items() if v["e"] + v["c"] > 0)

    names = [n for n in stations if active(stations[n])]
    act = {n: active(stations[n]) for n in names}
    keys = {n: _name_key(n) for n in names}

    parent = {n: n for n in names}

    def find(n):
        while parent[n] != n:
            parent[n] = parent[parent[n]]
            n = parent[n]
        return n

    for i, a in enumerate(names):
        for b in names[i + 1:]:
            if same_name and keys[a] != keys[b]:
                continue
            if _distance_m(stations[a], stations[b]) > max_distance:
                continue
            A, B = act[a], act[b]
            if len(set(A) & set(B)) > MAX_OVERLAP_MONTHS:
                continue
            first, second = (A, B) if A[0] <= B[0] else (B, A)
            if second[0] - first[-1] - 1 > MAX_GAP_MONTHS:
                continue
            parent[find(a)] = find(b)

    groups = {}
    for n in names:
        groups.setdefault(find(n), []).append(n)

    merged = []
    for members in groups.values():
        if len(members) == 1:
            continue
        total = lambda n: sum(v["e"] + v["c"] for v in stations[n]["months"].values())
        keep = max(members, key=lambda n: (act[n][-1], total(n)))
        combined = {}
        for n in members:
            for ym, v in stations[n]["months"].items():
                cur = combined.setdefault(ym, {"e": 0, "c": 0})
                cur["e"] += v["e"]
                cur["c"] += v["c"]
        info = stations[keep]
        info["months"] = {ym: combined[ym] for ym in sorted(combined)}
        absorbed = sorted((n for n in members if n != keep), key=lambda n: act[n][0])
        for n in absorbed:
            del stations[n]
        merged.append((keep, absorbed))

    return merged
