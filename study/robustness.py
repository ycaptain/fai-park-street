"""Post hoc diagnostic contrasts. Fitted models use 2025 data. Caps are exploratory.
No silent complete-pair requirement for predictors. Scoring boundaries are explicit."""

import gzip, csv, sys, json, datetime
import numpy as np

sys.path.insert(0, "campus")
from fit import stream, HGB, params, saving
from policy_search import fit_tree, predicates, predict

C = json.load(open("campus/clock.json"))
training = [r for r in stream("campus/rides_dev") if r["day"] < "2025-10"]
X = np.array([r["full"] for r in training])
Y = np.array([r["y"] for r in training])
D = Y[:, 0] - Y[:, 1]
eta = lambda X: X[:, [16, 45]]
absent = lambda X: X[:, [17, 46]] == 0


def views(x):
    return dict(
        two=eta(x),
        four=np.c_[eta(x), absent(x)],
        small=x[:, np.r_[0:18, 36:47]],
        full=x,
    )


models = {k: HGB(**params).fit(z, D) for k, z in views(X).items()}
off = np.array([(Y - eta(X))[absent(X)[:, j], j].mean() for j in range(2)])
P = predicates(X, eta(X), C)[1]
trees = {k: fit_tree(P, Y, greedy=k == "greedy")[1] for k in ("exact", "greedy")}
with gzip.open("eligible.csv.gz", "rt") as f:
    data = csv.reader(f)
    next(data)
    rows = list(data)
day = np.array([r[0] for r in rows])
week = np.array([datetime.date.fromisoformat(d).strftime("%G-%V") for d in day])
month = np.array([d[:7] for d in day])
y = np.array([[float(v) if v else np.nan for v in r[3:5]] for r in rows])
x = np.array(
    [
        [int(v == "True") if v in ("True", "False") else float(v) for v in r[5:]]
        for r in rows
    ]
)
assert not np.isnan(x).any()
assert len(set(tuple(r[:3]) for r in rows)) == len(rows)
assert np.all(np.isnan(y) | (y >= [541, 722]))
complete = np.isfinite(y).all(axis=1)
winter = month < "2026-04"
later = (month >= "2026-04") & (month < "2026-12")
dec = month == "2026-12"
arr = np.arange(len(rows))
for i, r in zip(arr[complete & winter], stream("campus/rides_test"), strict=True):
    assert (day[i], int(rows[i][1]), rows[i][2]) == (r["day"], r["t"], r["id"])
    np.testing.assert_array_equal(y[i], r["y"])
    np.testing.assert_array_equal(x[i], r["full"])
f = {k: models[k].predict(z) for k, z in views(x).items()}
choice = {k: (v > 0).astype(int) for k, v in f.items()}
choice.update(
    point=eta(x).argmin(1),
    corrected=(eta(x) + absent(x) * off).argmin(1),
    orange=np.ones(len(rows), int),
)
Q = predicates(x, eta(x), C)[1]
choice.update({k: predict(t, Q) for k, t in trees.items()})
cost = {k: y[arr, a] for k, a in choice.items()}
for tag, window in [("winter", winter), ("dec", dec)]:
    pairs = list(csv.DictReader(open(tag + ".csv")))
    for k, key in [("full", "full"), ("small", "summary"), ("two", "etaFit")]:
        np.testing.assert_allclose(
            f[k][complete & window], [float(r[key]) for r in pairs]
        )
    for k in ["exact", "greedy"]:
        np.testing.assert_array_equal(
            choice[k][complete & window], [int(r["chooseOrange_" + k]) for r in pairs]
        )


def compare(mask, k, v):
    p = mask & complete
    a = cost[k][p]
    b = cost[v][p]
    s = saving(a, b, day[p])
    s["weekly"] = saving(a, b, week[p])["ci"]
    s["changed"] = int(sum(choice[k][p] != choice[v][p]))
    months = month[p]
    dates, idx = np.unique(day[p], return_inverse=True)
    dif = a - b
    s["positiveDays"] = int((np.bincount(idx, weights=dif) > 0).sum())
    s["equalDayMean"] = float((np.bincount(idx, weights=dif) / np.bincount(idx)).mean())
    s["minLODO"] = float(
        (
            (dif.sum() - np.bincount(idx, weights=dif)) / (len(dif) - np.bincount(idx))
        ).min()
    )
    s["cap"] = float((a.clip(max=3600) - b.clip(max=3600)).mean())
    # For the one-hour capped objective, a missing duration lies between
    # the route's assumed walk + minimum transfer, and the cap.
    # Equal decisions imply zero saving even if both outcomes are unknown.
    bounds = []
    for h in [1800, 3600, 7200]:
        low = np.where(np.isnan(y), [540, 720], np.minimum(y, h))
        high = np.where(np.isnan(y), h, np.minimum(y, h))
        changed = choice[k] != choice[v]
        lo = np.where(changed, low[arr, choice[k]] - high[arr, choice[v]], 0)
        hi = np.where(changed, high[arr, choice[k]] - low[arr, choice[v]], 0)
        assert (lo <= hi).all() and np.all(lo[p] == hi[p])
        bounds.append([h, float(lo[mask].mean()), float(hi[mask].mean())])
    s["incompleteDisagree"] = int((mask & ~complete & changed).sum())
    s["bounds"] = bounds
    return s


def summarize(mask):
    p = mask & complete
    out = {
        "eligible": int(mask.sum()),
        "paired": int(p.sum()),
        "dates": len(set(day[p])),
        "weeks": len(set(week[p])),
    }
    out["mean"] = {
        k: [float(z[p].mean()), int(sum(z[p] > 1800))] for k, z in cost.items()
    }
    for k, v in [
        ("point", "full"),
        ("point", "corrected"),
        ("two", "four"),
        ("four", "small"),
        ("small", "full"),
        ("corrected", "full"),
        ("corrected", "small"),
        ("greedy", "exact"),
        ("point", "four"),
        ("orange", "full"),
    ]:
        out[k + "_" + v] = compare(mask, k, v)
    delta = cost["point"] - cost["full"]
    out["groups"] = {}
    for b in (0, 1):
        u = p & (absent(x)[:, 1] == b)
        out["groups"][b] = [int(u.sum()), int(delta[u].sum()), float(delta[u].mean())]
    out["monthly"] = {}
    for m in np.unique(month[p]):
        q = p & (month == m)
        out["monthly"][m] = [
            int(q.sum()),
            int((mask & (month == m)).sum()),
            *[
                float((cost[k] - cost[v])[q].mean())
                for k, v in [
                    ("point", "full"),
                    ("corrected", "full"),
                    ("small", "full"),
                    ("orange", "full"),
                ]
            ],
        ]
    return out


report = {
    tag: summarize(mask)
    for tag, mask in [("winter", winter), ("later", later), ("dec", dec)]
}
p = winter & complete & (f["full"] <= -180)
delta = (cost["orange"] - cost["full"])[p]
report["largePredicted"] = [
    int(p.sum()),
    float(delta.mean()),
    int(sum(delta < 0)),
    int(sum(delta >= 180)),
]
report["winterChoiceVsOrange"] = int((winter & complete & (choice["full"] == 0)).sum())
with open("robustness.json", "w") as fout:
    json.dump(report, fout, indent=2)
with gzip.open("decisions.csv.gz", "wt") as fout:
    w = csv.writer(fout)
    w.writerow(["day", "t", "run", "T_G", "T_O", "noG", "noO", *choice])
    flags = absent(x).astype(int)
    for i, r in enumerate(rows):
        w.writerow([*r[:5], *flags[i], *[v[i] for v in choice.values()]])
