"""Causal passenger replay. Event keys are (train, station, kind, scheduled second)."""

import csv
import json
from collections import defaultdict
from datetime import datetime
from heapq import heappop, heappush
from itertools import groupby
from pathlib import Path
from time import perf_counter
from bisect import bisect_left
from pilot import build

ROOT = Path(__file__).resolve().parent
POLICIES = ("timetable", "fixed_buffer", "last_delay", "proactive_schedule")


def load_day(day, rows):
    rides, ignored = build(
        day, sorted(rows, key=lambda r: (r["train"], r["planned"], r["event"]))
    )
    midnight = datetime.strptime(day, "%d%b%Y")
    timeline = []
    for row in rows:
        if not row["actual"] or row["train"] in ignored:
            continue

        def seconds(field):
            return int((datetime.fromisoformat(row[field]) - midnight).total_seconds())

        key = (row["train"], int(row["station"]), row["event"], seconds("planned"))
        timeline.append((seconds("actual"), key))
    return rides, sorted(timeline)


class Visible:
    def __init__(self):
        self.seen = {}
        self.latest = {}

    def reveal(self, now, events):
        for key in sorted(events, key=lambda k: (k[3], k[2])):
            self.seen[key] = now
            self.latest[key[0]] = (key, now)


def plan(
    rides, visible, now, deadline, station, dest, last, alighted, used, limit, policy
):
    margin = 600 if policy == "fixed_buffer" else 300
    first_ready = max(now, alighted + margin) if used else now
    queue = [(now, used, (), station, last)]
    labels = defaultdict(list)
    expanded = clamps = 0
    while queue:
        t, b, path, here, previous = heappop(queue)
        if here == dest:
            return list(path), expanded, clamps
        if b >= limit or any(a <= t and n <= b for a, n in labels[here, previous]):
            continue
        labels[here, previous].append((t, b))
        expanded += 1
        ready = t + margin if path else first_ready
        for dp, ar, to, train in rides.get(here, ()):
            if train == previous:
                continue
            dep = (train, here, "D", dp)
            arr = (train, to, "A", ar)
            if dep in visible.seen or arr in visible.seen:
                continue
            update = visible.latest.get(train)
            if update and update[0][3] > dp:
                continue
            shift = update[1] - update[0][3] if update and policy == "last_delay" else 0
            estimated = max(now, dp + shift)
            clamps += int(estimated != dp + shift)
            arrival = estimated + ar - dp
            if estimated >= ready and arrival <= deadline:
                leg = (dep, arr, estimated, arrival)
                heappush(queue, (arrival, b + 1, path + (leg,), to, train))
    return [], expanded, clamps


def replay(rides, timeline, q, policy):
    start, dest = q["start"], q["destination"]
    deadline = start + 7200
    station, last, alighted = q["origin"], "", start
    used = misses = expanded = clamps = 0
    path, trace = [], []
    riding = False
    visible = Visible()
    search_times = []
    active = policy in ("last_delay", "proactive_schedule")
    times = [t for t, _ in timeline]
    i = bisect_left(times, start)
    for t, key in timeline[:i]:
        visible.reveal(t, [key])

    def decide(now, reason, limit):
        nonlocal path, expanded, clamps
        started = perf_counter()
        path, n, c = plan(
            rides,
            visible,
            now,
            deadline,
            station,
            dest,
            last,
            alighted,
            used,
            limit,
            policy,
        )
        search_times.append(perf_counter() - started)
        expanded += n
        clamps += c
        trace.append(
            dict(
                time=now,
                action="search",
                reason=reason,
                station=station,
                boards=used,
                route=path,
                latest={leg[0][0]: visible.latest.get(leg[0][0]) for leg in path},
            )
        )

    def result(status, arrival=None):
        return dict(
            status=status,
            arrival=arrival,
            boards=used,
            missed_transfers=misses,
            expanded=expanded,
            clamp_evaluations=clamps,
            search_seconds=search_times,
            trace=trace,
        )

    decide(start, "initial", 2)
    if not path:
        return result("no_initial_plan")
    for now, batch in groupby(timeline[i:], key=lambda e: e[0]):
        if now > deadline:
            break
        events = {key for _, key in batch}
        dep, arr, _, _ = path[0]
        visible.reveal(now, events)
        if riding:
            if arr not in events:
                continue
            riding = False
            station, last, alighted = arr[1], arr[0], now
            trace.append(dict(time=now, action="alight", station=station, train=last))
            path = path[1:]
            if station == dest:
                return result("completed", now)
            reason = "alighted"
            if path and path[0][0] in visible.seen:
                misses += 1
                reason = "connection_departed"
            elif not active:
                continue
        elif dep in events:
            if not used or now >= alighted + 300:
                used += 1
                riding = True
                trace.append(
                    dict(time=now, action="board", train=dep[0], station=station)
                )
                continue
            misses += 1
            reason = "insufficient_transfer"
        elif active and any(k[0] == dep[0] for k in events):
            reason = "selected_train_update"
        else:
            continue
        decide(now, reason, 3 if used else 2)
        if not path:
            return result("no_remaining_plan")
    required = path[0][1 if riding else 0]
    recorded = any(key == required for _, key in timeline)
    return result("window_expired" if recorded else "missing_observation")


def run(observations, queries, target):
    rows = defaultdict(list)
    with observations.open() as f:
        for row in csv.DictReader(f):
            rows[row["day"]].append(row)
    results = []
    for day, items in groupby(enumerate(queries, 1), key=lambda p: p[1]["day"]):
        rides, timeline = load_day(day, rows[day])
        for i, q in items:
            for policy in POLICIES:
                results.append(
                    dict(
                        query=i,
                        day=day,
                        policy=policy,
                        **replay(rides, timeline, q, policy),
                    )
                )
    target.write_text(json.dumps(results, separators=(",", ":")) + "\n")
    return results


if __name__ == "__main__":
    run(
        ROOT / "week-observed.csv",
        json.loads((ROOT / "development.json").read_text())["queries"],
        ROOT / "replay-results.json",
    )
