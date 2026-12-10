"""Run from study/ after building the two original splits."""

import sys, json, csv

sys.path.insert(0, "campus")
from fit import HGB, HGC, params, IsotonicRegression, saving
from routes import stream, cases, Counter, datetime, tz
from columns import ETA, SUMMARY
from policy_search import predicates, fit_tree, predict, check
import numpy as np

check()
C = json.load(open("campus/clock.json"))
rows = list(stream("campus/rides_dev"))
tr = [r for r in rows if r["day"] < "2025-10"]
val = [r for r in rows if r["day"] >= "2025-10"]


def arrays(rows):
    X, E, Y = [np.array([r[k] for r in rows]) for k in ("full", "eta", "y")]
    assert np.array_equal(E, X[:, ETA])
    assert np.array_equal(X[:, [3, 4, 5, 6]], X[:, [12, 13, 41, 42]])
    return X, E, Y


X, E, Y = arrays(tr)
V, _, W = arrays(val)
keys, P = predicates(X, E, C)
out = dict(keys=keys, train={}, trainMeans=Y.mean(0).tolist())
trees = {}
for name in ("exact", "greedy"):
    cost, tree, info = fit_tree(P, Y, greedy=name == "greedy")
    assert cost == Y[np.arange(len(Y)), predict(tree, P)].sum()
    out["train"][name] = dict(cost=cost, seconds=cost / len(Y), tree=tree, cache=info)
    trees[name] = tree
assert out["train"]["exact"]["cost"] <= out["train"]["greedy"]["cost"]
print(out, flush=True)
cols = {
    "full": np.arange(65),
    "summary": SUMMARY,
    "etaFit": ETA,
}
models = {k: HGB(**params).fit(X[:, j], Y[:, 0] - Y[:, 1]) for k, j in cols.items()}
risk = []
for j in range(2):
    m = HGC(**params).fit(X, Y[:, j] > 1800)
    cal = IsotonicRegression(out_of_bounds="clip").fit(
        m.predict_proba(V)[:, 1], W[:, j] > 1800
    )
    risk.append((m, cal))


def score(label, rows):
    X, E, Y = arrays(rows)
    _, P = predicates(X, E, C)
    d = np.array([r["day"] for r in rows])
    I = np.arange(len(d))
    a = {k: m.predict(X[:, cols[k]]) for k, m in models.items()}
    p = np.stack([c.predict(m.predict_proba(X)[:, 1]) for m, c in risk], axis=1)
    if label == "winter":
        old = list(stream("campus/scored"))
        np.testing.assert_allclose(p, [r["odds"] for r in old])
        np.testing.assert_allclose(a["full"], [r["diff"] for r in old])
    pick = {k: (v > 0).astype(int) for k, v in a.items()}
    pick.update({k: predict(t, P) for k, t in trees.items()})
    pick.update(
        eta=E.argmin(1),
        risk900=(a["full"] + 900 * (p[:, 0] - p[:, 1]) > 0).astype(int),
        oracle=Y.argmin(1),
        orange=I * 0 + 1,
    )
    cost = {k: Y[I, j] for k, j in pick.items()}
    o = out[label] = dict(n=len(d), days=len(set(d)), totals={}, contrasts={}, byday={})
    for k, v in cost.items():
        o["totals"][k] = [float(v.mean()), int((v > 1800).sum()), int(pick[k].sum())]
    for b, m in [
        ("eta", "full"),
        ("summary", "full"),
        ("etaFit", "summary"),
        ("eta", "summary"),
        ("eta", "exact"),
        ("greedy", "exact"),
        ("exact", "full"),
        ("eta", "etaFit"),
        ("full", "risk900"),
    ]:
        r = saving(cost[b], cost[m], d)
        mask = pick[b] != pick[m]
        r.update(
            changed=int(mask.sum()),
            sameTimeChanged=int(sum(mask & (cost[b] == cost[m]))),
        )
        if mask.any():
            r["conditional"] = float((cost[b] - cost[m])[mask].mean())
        o["contrasts"][b + "-" + m] = r
    v = cost["full"]
    u = cost["eta"]
    s = u - v
    loss = lambda v: v + 900 * (v > 1800)
    o["riskCostSaving"] = saving(loss(v), loss(cost["risk900"]), d)
    low = p[I, pick["full"]] <= 0.05
    o["low"] = [
        int(sum(low)),
        float(p[I, pick["full"]][low].mean()),
        int(sum(v[low] > 1800)),
    ]
    for day in sorted(set(d)):
        mask = d == day
        o["byday"][day] = [
            int(mask.sum()),
            int(s[mask].sum()),
            float(s[mask].mean()),
            float(s[~mask].mean()),
        ]
    o["sensitivity"] = {
        "cap1h": saving(np.minimum(u, 3600), np.minimum(v, 3600), d),
        "longPairs": int((Y.max(1) > 3600).sum()),
        "max": int(Y.max()),
        "median": float(np.median(s)),
    }
    short = Y.max(1) <= 3600
    o["sensitivity"]["bothShort"] = saving(u[short], v[short], d[short])
    with open(label + ".csv", "w") as f:
        w = csv.writer(f)
        w.writerow(
            [
                "service_day",
                "t",
                "green",
                "orange",
                "etaG",
                "etaO",
                *a,
                "pG",
                "pO",
                *["chooseOrange_" + k for k in pick],
                "savingVsETA",
            ]
        )
        for i, r in enumerate(rows):
            w.writerow(
                [
                    d[i],
                    r["t"],
                    *Y[i],
                    *E[i],
                    *[v[i] for v in a.values()],
                    *p[i],
                    *[v[i] for v in pick.values()],
                    s[i],
                ]
            )
    if label == "winter":
        z = 5362
        assert rows[z]["t"] == 1771462442
        hist = list(models["full"].staged_predict(X[z : z + 1]))
        o["example"] = [
            float((Ytr[:, 0] - Ytr[:, 1]).mean()),
            *[float(h[0]) for h in hist],
        ]
        assert len(hist) == 120 and abs(hist[-1][0] - a["full"][z]) < 1e-6
        assert abs(o["contrasts"]["summary-full"]["seconds"] - 0.7586389094) < 1e-7


Ytr = Y
score("winter", list(stream("campus/rides_test")))
cnt = {}
dec = []
for day, ev in stream("dec"):
    cnt[day] = Counter()
    dec.extend(cases(day, ev, C, cnt[day]))
out["decCounts"] = cnt
assert len(cnt) == 10 and min(cnt) > "2026-11-30"
score("dec", dec)
with open("analysis.json", "w") as f:
    json.dump(out, f, indent=2)
