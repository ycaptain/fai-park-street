"""Replay a two-line finish and create causal features at Park Street."""

import json, gzip
from bisect import bisect_left
from collections import defaultdict, Counter
from datetime import datetime
from zoneinfo import ZoneInfo
import numpy as np

tz = ZoneInfo("America/New_York")
stations = {
    "G": "unsqu lech spmnl north haecl gover pktrm coecl".split(),
    "O": "welln sull ccmnl north haecl state dwnxg bbsta".split(),
}
walk = {"G": 180, "O": 360}


def stream(name):
    yield from map(json.loads, gzip.open(name + ".gz", "rt"))


def parse(raw):
    records = defaultdict(set)
    by = defaultdict(list)
    for s, k, t in raw:
        if t:
            records[s, k].add(t)
    ev = {b: min(v) if len(v) == 1 else None for b, v in records.items()}
    # Keep even ambiguous board events. An invalid first record makes the path unscorable.
    for (s, k), vs in records.items():
        for t in vs:
            by[s].append((t, k))
    for v in by.values():
        v.sort()
    return ev, by


def trainclock():
    # April and May only. Distributions are not estimated from the regression/test days.
    c = defaultdict(list)
    for day, raw in stream("dev"):
        if day >= "2025-06":
            continue
        ev, by = parse(raw)
        for t, k in by["Rpktrm"]:
            v = ev.get(("Rdwnxg", k))
            if v and v > t:
                c["R"].append(v - t)
        for l, st in stations.items():
            b = l + st[-2]
            dest = l + st[-1]
            last = 0
            for t, k in by[b]:
                if not ev[b, k]:
                    continue
                v = ev.get((dest, k))
                if v and v > t:
                    c[l].append(v - t)
                if last and t > last:
                    c[l + "gap"].append(t - last)
                last = t
                for a in st[:-2]:
                    x = ev.get((l + a, k))
                    if x and x < t:
                        c[l + a].append(t - x)
    return {s: np.percentile(v, [10, 25, 50, 75, 90]).tolist() for s, v in c.items()}


def features(seen, t, C):
    dt = datetime.fromtimestamp(t, tz)
    base = [dt.hour * 60 + dt.minute, dt.weekday(), dt.weekday() >= 5]
    more = []
    scores = []
    for l, st in stations.items():
        ready = 180 + (C["R"][2] if l == "O" else 0)
        # Latest per stop and PER RUN, drawn only from timestamps already visible.
        by = defaultdict(list)
        runs = {}
        for sec, s, k in reversed(seen):
            if sec < t - 3600:
                break
            if not s.startswith(l):
                continue
            by[s].append(sec)
            if k not in runs:
                runs[k] = (sec, s)
        ages = [t - max(by[l + s]) if by[l + s] else 3600 for s in st[:-1]]
        base.extend(ages[-2:])
        gaps = by[l + st[-2]]
        gap = (
            float(
                np.median([gaps[i] - gaps[i + 1] for i in range(min(4, len(gaps) - 1))])
            )
            if len(gaps) > 1
            else C[l + "gap"][2]
        )
        gap = max(60, gap)
        more.extend([*ages, gap, len(gaps)])
        candidates = [
            (sec - t + C[s][2] - ready, s, sec - t)
            for sec, s in runs.values()
            if s in C and len(s) > 2
        ]
        # Common ETA baseline: earliest predicted arrival after readiness; if no
        # visible candidate, estimate a wait of half the recent headway.
        valid = sorted(r for r in candidates if r[0] >= 0)
        est = ready + (valid[0][0] if valid else 0.5 * gap) + C[l][2] + walk[l]
        scores.append(est)
        more.extend([est, len(valid)])
        # Include the most recent near miss and two potential boardings.
        past = sorted((r for r in candidates if r[0] < 0), reverse=True)
        for r in [past[0] if past else None, *(valid + [None, None])[:2]]:
            if r is None:
                more.extend([3600] * 6)
            else:
                v, s, age = r
                more.extend([st.index(s[1:]), *[age + z - ready for z in C[s]]])
    return dict(base=base, full=base + more, eta=scores)


def cases(day, raw, C, counts, lag=60, transfer=180):
    ev, by = parse(raw)

    def path(l, target):
        st = stations[l]
        s = l + st[-2]
        i = bisect_left(by[s], (target, ""))
        if i >= len(by[s]):
            return
        b, k = by[s][i]
        u = ev.get((l + st[-1], k))
        if ev.get((s, k)) and u and u > b:
            return (b, u, u + walk[l], k)

    hist = sorted(set((t, s, k) for s, k, t in raw if t and s[0] in "GO"))
    for t, k in by["Rpktrm"]:
        if not 7 <= datetime.fromtimestamp(t, tz).hour < 20:
            continue
        a = ev.get(("Rknncl", k))
        if not a or a >= t or not ev["Rpktrm", k]:
            continue
        counts["eligible"] += 1
        u = ev.get(("Rdwnxg", k))
        if not u or u <= t:
            counts["red_unknown"] += 1
            continue
        g = path("G", t + transfer)
        o = path("O", u + transfer)
        if not g or not o:
            counts["missing_" + ("G" if not g else "") + ("O" if not o else "")] += 1
            continue
        counts["matched"] += 1
        visible = hist[
            bisect_left(hist, (t - 3600,)) : bisect_left(hist, (t - lag + 1,))
        ]
        assert not visible or visible[-1][0] <= t - lag
        f = features(visible, t, C)
        if counts["matched"] == 1:
            prefix = sorted(
                set(
                    (sec, s, key)
                    for s, key, sec in raw
                    if 0 < sec <= t - lag and s[0] in "GO"
                )
            )
            assert features(prefix, t, C) == f
        yield dict(day=day, t=t, id=k, u=u, g=g, o=o, y=[g[2] - t, o[2] - t], **f)


if __name__ == "__main__":
    import sys

    name = sys.argv[1]
    C = trainclock() if name == "dev" else json.load(open("clock.json"))
    if name == "dev":
        json.dump(C, open("clock.json", "w"))
    counts = {}
    with gzip.open("rides_" + name + ".gz", "wt") as f:
        for day, events in stream(name):
            if day < "2025-06":
                continue
            counts[day] = Counter()
            for r in cases(day, events, C, counts[day]):
                f.write(json.dumps(r) + "\n")
    json.dump(counts, open("counts_" + name + ".json", "w"), indent=1)
    print(sum(counts.values(), Counter()))
