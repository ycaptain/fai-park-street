"""Run the schedule-only pilot from the included week.csv (stdlib only)."""

from collections import defaultdict
from datetime import datetime, timedelta
from pathlib import Path
from itertools import groupby
from heapq import heappush, heappop
import csv
import json
import random

HERE = Path(__file__).resolve().parent
STATIONS = [
    37,
    139,
    64,
    863,
    866,
    590,
    644,
    336,
    811,
    810,
    363,
    1192,
    221,
    215,
    220,
    219,
]
DAYS = [f"{d}JAN2025" for d in range(20, 27)]


def build(day, rows):
    # A ride represents boarding once and staying aboard to any downstream arrival.
    midnight = datetime.strptime(day, "%d%b%Y")
    rides = defaultdict(list)
    ambiguous = []
    for train, events in groupby(rows, key=lambda e: e["train"]):
        stops = []
        stations_at = defaultdict(set)
        for event in events:
            station = int(event["station"])
            t = int(
                (datetime.fromisoformat(event["planned"]) - midnight).total_seconds()
            )
            stations_at[t].add(station)
            stops.append((station, t, event["event"]))
        if any(len(group) > 1 for group in stations_at.values()):
            ambiguous.append(train)
            continue
        departures = []
        for station, t, kind in stops:
            if kind == "D":
                departures.append((station, t))
            else:
                for origin, dep in departures:
                    if origin != station and dep < t:
                        rides[origin].append((dep, t, station, train))
    for outgoing in rides.values():
        outgoing.sort()
    return rides, ambiguous


def search(rides, origin, dest, start, max_changes=1, buffer=300):
    # Each label is an alighted passenger. The last service affects legal successors.
    queue = [(start, 0, (), origin, "")]
    labels = defaultdict(list)
    expanded = 0
    while queue:
        now, boards, path, station, last = heappop(queue)
        if station == dest:
            return path, expanded
        if boards > max_changes:
            continue
        frontier = labels[station, last]
        if any(t <= now and b <= boards for t, b in frontier):
            continue
        frontier.append((now, boards))
        expanded += 1
        ready = now + (buffer if boards else 0)
        for dep, arr, to, train in rides.get(station, ()):
            if dep > start + 7200:
                break
            if dep < ready or arr > start + 7200 or last == train:
                continue
            leg = (train, station, to, dep, arr)
            heappush(queue, (arr, boards + 1, path + (leg,), to, train))
    return (), expanded


def enumerate_one_change(rides, origin, dest, start, buffer):
    options = []
    for dep, arr, via, train in rides.get(origin, ()):
        if not start <= dep <= arr <= start + 7200:
            continue
        if via == dest:
            options.append((arr, 1))
        else:
            for dp, at, end, other in rides.get(via, ()):
                if dp > start + 7200:
                    break
                if (
                    end == dest
                    and train != other
                    and dp >= arr + buffer
                    and at <= start + 7200
                ):
                    options.append((at, 2))
    return min(options, default=None)


def run():
    with (HERE / "week.csv").open() as f:
        rows = list(csv.DictReader(f))
    rng = random.Random(5100)
    samples = []
    audits = {}
    for i, day in enumerate(DAYS):
        selected = [r for r in rows if r["day"] == day]
        rides, ambiguous = build(day, selected)
        candidates = [
            (a, b, t)
            for a in STATIONS
            for b in STATIONS
            if a != b
            for t in range(6 * 3600, 20 * 3600 + 1, 1800)
        ]
        rng.shuffle(candidates)
        found = 0
        for a, b, t in candidates:
            path, n = search(rides, a, b, t)
            oracle = enumerate_one_change(rides, a, b, t, 300)
            assert ((path[-1][-1], len(path)) if path else None) == oracle
            if len(path) != 2:
                continue
            conservative, m = search(rides, a, b, t, buffer=600)
            oracle = enumerate_one_change(rides, a, b, t, 600)
            assert (
                (conservative[-1][-1], len(conservative)) if conservative else None
            ) == oracle
            samples.append(
                dict(
                    day=day,
                    origin=a,
                    destination=b,
                    start=t,
                    timetable=path,
                    fixed_buffer=conservative,
                    expanded_5=n,
                    expanded_10=m,
                )
            )
            found += 1
            if found == 4 + int(i < 2):
                break
        assert found == 4 + int(i < 2)
        audits[day] = dict(
            events=len(selected),
            stations=len({r["station"] for r in selected}),
            ambiguous_services_excluded=ambiguous,
        )
    (HERE / "development.json").write_text(
        json.dumps(dict(audit=audits, queries=samples), indent=2) + "\n"
    )


if __name__ == "__main__":
    run()
