"""Predictor inputs for every eligible Red arrival, including incomplete pairs.
The scoring join is separate from feature computation. Inputs are daily stop extracts.
"""

from collections import defaultdict
from bisect import bisect_left, bisect_right
import sys, json, csv, gzip
from datetime import datetime

sys.path.insert(0, "campus")
from routes import stream, features, tz


def replay(day, raw, clock):
    times = defaultdict(set)
    for station, run, t in raw:
        if t:
            times[station, run].add(t)

    def single(s, k):
        a = times.get((s, k), set())
        return next(iter(a)) if len(a) == 1 else None

    stops = defaultdict(list)
    for (s, k), ts in times.items():
        stops[s].extend((t, k) for t in ts)
    for seq in stops.values():
        seq.sort()
    reports = sorted((t, s, k) for s in stops if s[0] in "GO" for t, k in stops[s])
    stamps = [v[0] for v in reports]

    def outcome(origin, dest, ready, walk):
        if ready is None:
            return None
        seq = stops[origin]
        j = bisect_left(seq, (ready,))
        if j == len(seq):
            return None
        board, run = seq[j]
        arrival = single(dest, run)
        if single(origin, run) == board and arrival and arrival > board:
            return arrival + walk - t
        return None

    for t, k in stops["Rpktrm"]:
        prev = single("Rknncl", k)
        if not (
            prev
            and prev < t
            and single("Rpktrm", k) == t
            and 7 <= datetime.fromtimestamp(t, tz).hour < 20
        ):
            continue
        a = bisect_left(stamps, t - 3600)
        b = bisect_right(stamps, t - 60)
        X = features(reports[a:b], t, clock)["full"]
        assert len(X) == 65 and (b == 0 or stamps[b - 1] <= t - 60)
        # Only now look up subsequent outcomes. Either, both or neither may be known.
        u = single("Rdwnxg", k)
        green = outcome("Gpktrm", "Gnuniv", t + 180, 360)
        orange = outcome("Odwnxg", "Orugg", u + 180 if u and u > t else None, 540)
        yield [day, t, k, green, orange, *X]


if __name__ == "__main__":
    C = json.load(open("campus/clock.json"))
    days = set()
    with gzip.open("eligible.csv.gz", "wt", compresslevel=3) as f:
        w = csv.writer(f)
        w.writerow(
            ["day", "t", "run", "green", "orange"] + ["x" + str(i) for i in range(65)]
        )
        for src in ("campus/test", "extra", "dec"):
            count = 0
            for day, raw in stream(src):
                if day < "2026":
                    continue
                assert day not in days
                days.add(day)
                for r in replay(day, raw, C):
                    w.writerow(r)
                    count += 1
            print(src, count, len(days), flush=True)
    assert len(days) == 89 + 244 + 10
