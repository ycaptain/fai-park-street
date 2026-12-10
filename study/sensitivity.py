"""Exploratory corrections proposed after checking winter and December results."""

import csv, sys, json
import numpy as np

sys.path.insert(0, "campus")
from routes import stream, cases, Counter
from fit import saving
from columns import missing_trains

C = json.load(open("campus/clock.json"))


def data(rows):
    X, E, Y = [np.array([r[k] for r in rows]) for k in ("full", "eta", "y")]
    return missing_trains(X), E, Y


tr = [r for r in stream("campus/rides_dev") if r["day"] < "2025-10"]
missing, E, Y = data(tr)
bias = np.array([(Y - E)[missing[:, j], j].mean() for j in range(2)])
out = dict(trainCounts=missing.sum(0).tolist(), offset=bias.tolist())
for label, rows in [
    ("winter", list(stream("campus/rides_test"))),
    ("dec", [r for day, raw in stream("dec") for r in cases(day, raw, C, Counter())]),
]:
    records = list(csv.DictReader(open(label + ".csv")))
    assert [int(x["t"]) for x in records] == [r["t"] for r in rows]
    days = np.array([r["day"] for r in rows])
    i = np.arange(len(rows))
    f = np.array([int(r["chooseOrange_full"]) for r in records])
    m, e, y = data(rows)
    u = e.argmin(1)
    v = (e + m * bias).argmin(1)
    a, b, c = [y[i, k] for k in (u, v, f)]
    o = out[label] = dict(
        correctedMean=b.mean(),
        eta_corrected=saving(a, b, days),
        corrected_full=saving(b, c, days),
    )
    for name, mask in [
        ("absent", m[:, 1]),
        ("present", ~m[:, 1]),
        ("absent_without_peak", m[:, 1] & (days != "2026-01-19")),
    ]:
        o[name] = dict(
            n=int(mask.sum()),
            total=int((a - c)[mask].sum()),
            gain=float((a - c)[mask].mean()),
            corrected=float((a - b)[mask].mean()),
        )
    o["without_peak"] = float((a - b)[days != "2026-01-19"].mean())
with open("sensitivity.json", "w") as f:
    json.dump(out, f, indent=2)
