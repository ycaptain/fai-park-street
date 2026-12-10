"""Exploratory guard using only the pre-decision station history.
Also verify the influential service-day trace against original events."""

import csv, gzip, json, sys
from datetime import datetime
import numpy as np

sys.path.insert(0, "campus")
from routes import stream, parse, tz, cases, Counter
from fit import saving
from columns import STOP_COUNT

C = json.load(open("campus/clock.json"))
peak = "2026-09-20"
raw = next(v for d, v in stream("extra") if d == peak)
ev, stops = parse(raw)
board, run = stops["Gpktrm"][0]
time = lambda t: datetime.fromtimestamp(t, tz).isoformat()
pairs = list(cases(peak, raw, C, Counter()))
assert (
    len(stops["Gpktrm"]) == 1
    and len(pairs) == 92
    and all(r["g"][3] == run for r in pairs)
)
out = {
    "peak": dict(
        board=time(board),
        exit=time(ev["Gnuniv", run]),
        run=run,
        first=time(pairs[0]["t"]),
        firstG=pairs[0]["y"][0],
        n=len(pairs),
    )
}
with (
    gzip.open("eligible.csv.gz", "rt") as fi,
    gzip.open("decisions.csv.gz", "rt") as fd,
):
    stop_columns = [f"x{i}" for i in STOP_COUNT]
    obs = []
    labels = []
    dates = []
    picks = []
    for v, r in zip(csv.DictReader(fi), csv.DictReader(fd), strict=True):
        assert (v["day"], v["t"], v["run"]) == (r["day"], r["t"], r["run"])
        dates.append(v["day"])
        obs.append([float(v[k]) > 0 for k in stop_columns])
        labels.append([float(v[k]) if v[k] else np.nan for k in ("green", "orange")])
        picks.append([int(r[k]) for k in ("point", "corrected", "small", "full")])
a = np.array(picks)
seen = np.array(obs)
Y = np.array(labels)
d = np.array(dates)
ok = np.isfinite(Y).all(1)
idx = np.arange(len(a))
one = seen.sum(1) == 1
both = seen.sum(1) == 2
# With no reports on either line, keep the original decision for comparability.
b = np.where(one[:, None], seen.argmax(1)[:, None], a)
cost = Y[idx[:, None], a]
guard = Y[idx[:, None], b]


def effect(base, alt, m):
    s = saving(base[m], alt[m], d[m])
    s["cap"] = saving(np.minimum(base[m], 3600), np.minimum(alt[m], 3600), d[m])
    return s


for k, h in [
    ("winter", d < "2026-04"),
    ("later", (d >= "2026-04") & (d < "2026-12")),
    ("dec", d >= "2026-12"),
]:
    p = h & ok
    rec = out[k] = dict(
        n=int(p.sum()),
        eligible=int(h.sum()),
        one=int(sum(one & h)),
        pairedOne=int(sum(one & p)),
        both=int(sum(both & h)),
        pairedBoth=int(sum(both & p)),
        neither=int(sum(h & ~both & ~one)),
    )
    for j, key in enumerate(("point", "corrected", "small", "full")):
        rec[key] = dict(
            changed=int(sum(p & (a[:, j] != b[:, j]))),
            saved=effect(cost[:, j], guard[:, j], p),
            unknownBefore=int(sum(h & ~np.isfinite(cost[:, j]))),
            unknownAfter=int(sum(h & ~np.isfinite(guard[:, j]))),
            mean=float(guard[p, j].mean()),
            late=int(sum(guard[p, j] > 1800)),
        )
    rec["guarded"] = effect(guard[:, 0], guard[:, 3], p)
    rec["guardedSmall"] = effect(guard[:, 0], guard[:, 2], p)
    rec["guardedDiff"] = effect(guard[:, 2], guard[:, 3], p)
    rec["bothOnly"] = effect(cost[:, 0], cost[:, 3], p & both)
    rec["correctedGuard"] = effect(guard[:, 1], guard[:, 3], p)

    # Independent arithmetic for incomplete-pair bounds on capped time.
    def bounds(j, l):
        changes = b[:, j] != b[:, l]
        lower = np.where(np.isnan(Y), [540, 720], np.minimum(Y, 3600))
        upper = np.where(np.isnan(Y), 3600, np.minimum(Y, 3600))
        lo = lower[idx, b[:, j]] - upper[idx, b[:, l]]
        hi = upper[idx, b[:, j]] - lower[idx, b[:, l]]
        return [
            int(sum(h & ~ok & changes)),
            lo[h & changes].sum() / h.sum(),
            hi[h & changes].sum() / h.sum(),
        ]

    rec["guardBounds"] = bounds(0, 3)
    rec["smallVsCorrected"] = effect(guard[:, 1], guard[:, 2], p)
    rec["smallVsCorrectedBounds"] = bounds(1, 2)
    rec["fullVsSmallBounds"] = bounds(2, 3)
    for month in sorted(set(s[:7] for s in d[h])):
        t = p & np.char.startswith(d, month)
        rec[month] = [
            int(t.sum()),
            float((guard[t, 0] - guard[t, 3]).mean()),
            float((guard[t, 2] - guard[t, 3]).mean()),
        ]
    if k == "later":
        rec["dropPeak"] = effect(cost[:, 0], cost[:, 3], p & (d != peak))
        rec["dropPeakCorrected"] = effect(cost[:, 1], cost[:, 3], p & (d != peak))
        rec["peakTotal"] = float(
            (cost[p & (d == peak), 0] - cost[p & (d == peak), 3]).sum()
        )
        rec["peakChanges"] = int(sum(p & (d == peak) & (b[:, 0] != b[:, 3])))
        assert rec["peakChanges"] == 0
with open("guard.json", "w") as f:
    json.dump(out, f, indent=2)
