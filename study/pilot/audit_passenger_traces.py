"""Check stored January passenger actions directly against the observed CSV."""

import csv
import json
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def load_events(source_path=ROOT / "week-observed.csv"):
    events = set()
    with source_path.open() as source:
        for row in csv.DictReader(source):
            if row["actual"]:
                midnight = datetime.strptime(row["day"], "%d%b%Y")
                key = (row["train"], int(row["station"]), row["event"])
                planned, actual = (
                    int((datetime.fromisoformat(row[field]) - midnight).total_seconds())
                    for field in ("planned", "actual")
                )
                events.add((row["day"], *key, planned, actual))
    return events


def check(row, query, events):
    station = query["origin"]
    now = query["start"]
    last_alight = None
    aboard = None
    route = []
    boards = 0
    for action in row["trace"]:
        t = action["time"]
        assert now <= t <= query["start"] + 7200
        now = t
        kind = action["action"]
        if kind == "search":
            assert aboard is None and action["station"] == station
            assert action["boards"] == boards
            route = list(action["route"])
            continue
        dep, arr = route[0][:2]
        if kind == "board":
            assert aboard is None and station == action["station"]
            assert last_alight is None or t - last_alight >= 300
            key = dep
            aboard = action["train"]
            boards += 1
        else:
            assert kind == "alight" and aboard == action["train"]
            key = arr
            station, last_alight, aboard = action["station"], t, None
            route.pop(0)
        assert tuple(key[:3]) == (
            action["train"],
            action["station"],
            "D" if kind == "board" else "A",
        )
        assert (row["day"], *key, t) in events
    assert boards == row["boards"] and boards <= 3
    if row["status"] == "completed":
        assert aboard is None and station == query["destination"]
        assert row["arrival"] == last_alight
    return boards


if __name__ == "__main__":
    events = load_events()
    queries = json.loads((ROOT / "development.json").read_text())["queries"]
    rows = json.loads((ROOT / "replay-results.json").read_text())
    policies = ("timetable", "fixed_buffer", "last_delay", "proactive_schedule")
    expected = {(i, policy) for i in range(1, len(queries) + 1) for policy in policies}
    assert (
        len(rows) == len(expected)
        and {(r["query"], r["policy"]) for r in rows} == expected
    )
    total = 0
    for row in rows:
        q = queries[row["query"] - 1]
        assert q["day"] == row["day"]
        try:
            total += check(row, q, events)
        except AssertionError as exc:
            raise ValueError(f"Query {row['query']}, policy {row['policy']}") from exc
    print(f"{len(rows)} traces passed, {total} boardings verified.")
