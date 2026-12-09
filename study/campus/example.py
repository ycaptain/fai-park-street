"""Select the February near miss after scoring the winter trips."""

from collections import defaultdict
import json
from pathlib import Path

from routes import parse, stream


def first_orange(stops, clock, start, ready):
    # Only the last visible stop of each train can support a projection.
    reports = sorted(
        (time, station, run)
        for station, run, time in stops
        if station.startswith("O") and start - 3600 <= time <= start - 60
    )
    latest = {run: (time, station) for time, station, run in reports}
    choices = []
    for run, (time, station) in latest.items():
        if station in clock:
            arrival = time + clock[station][2]
            if arrival >= ready:
                choices.append((arrival, run, station, time))
    return min(choices, default=None)


def near_misses(clock):
    by_day = defaultdict(list)
    for index, trip in enumerate(stream("scored")):
        picks = trip["picks"]
        green, orange = trip["y"]
        if picks["tracker"] == 0 and picks["eta"] == 1 and green < orange:
            by_day[trip["day"]].append((index, trip))

    for day, stops in stream("test"):
        events, _ = parse(stops)
        for index, trip in by_day[day]:
            start = trip["t"]
            ready = start + clock["R"][2] + 180
            candidate = first_orange(stops, clock, start, ready)
            if candidate is None:
                continue
            arrival, run, station, report = candidate
            observed = events.get(("Odwnxg", run))
            actual_ready = trip["u"] + 180
            if (
                not observed
                or not start <= observed < actual_ready
                or arrival - ready > 60
            ):
                continue
            yield dict(
                run=run,
                index=index,
                trip=trip,
                slack=arrival - ready,
                ready=actual_ready,
                observed=observed,
                early=actual_ready - observed,
                diff=trip["y"][1] - trip["y"][0],
                stop=station,
                range=[round(report + clock[station][q] - ready) for q in (0, 4)],
            )


if __name__ == "__main__":
    clock = json.loads(Path("clock.json").read_text())
    example = max(near_misses(clock), key=lambda trip: trip["early"])
    Path("example.json").write_text(json.dumps(example, indent=1))
