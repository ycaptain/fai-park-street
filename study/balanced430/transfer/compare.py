import sys

sys.path.append("../../campus")
from fit import *

src = [r for r in stream("../../campus/rides_dev") if r["day"] < "2025-10"]
rows = list(stream("rides_dev"))
groups = [src] + [
    [r for r in rows if r["day"][:7] in months]
    for months in [("2025-06", "2025-07"), ("2025-10",), ("2026-04",)]
]
ids = [
    {(r["day"], v) for r in g for v in (r["id"], r["g"][3], r["o"][3])} for g in groups
]
assert not ids[3] & (ids[0] | ids[1] | ids[2]) and not ids[2] & (ids[0] | ids[1])
X, Y = [[np.array([r[k] for r in g]) for g in groups] for k in ("full", "y")]
gap = [y[:, 0] - y[:, 1] for y in Y]
a, b = [HGB(**params).fit(X[i], gap[i]) for i in (0, 1)]
offset = np.mean(gap[2] - a.predict(X[2]))
u = a.predict(X[3])
days = np.array([r["day"] for r in groups[3]])
idx = np.arange(len(days))
risk = []
for j in range(2):
    m = HGC(**params).fit(X[1], Y[1][:, j] > 1800)
    p = lambda i: m.predict_proba(X[i])[:, 1]
    risk.append(
        IsotonicRegression(out_of_bounds="clip")
        .fit(p(2), Y[2][:, j] > 1800)
        .predict(p(3))
    )
eta = np.array([r["eta"] for r in groups[3]]).argmin(1)
base = Y[3][idx, eta]
counts = json.load(open("counts_dev.json"))
out = dict(
    n=list(map(len, groups)),
    days=len(set(days)),
    counts=dict(
        sum((Counter(v) for k, v in counts.items() if k.startswith("2026")), Counter())
    ),
    offset=offset,
)
for k, d in dict(
    eta=eta,
    source=u,
    adjusted=u + offset,
    local=b.predict(X[3]),
    green=idx * 0,
    orange=idx * 0 + 1,
).items():
    pick = (d > 0).astype(int)
    v = Y[3][idx, pick]
    p = np.array(risk)[pick, idx]
    out[k] = dict(
        **saving(base, v, days),
        predicted=p.mean(),
        late=(v > 1800).mean(),
        orange=int(pick.sum()),
    )
    if k == "local":
        out["local_vs_source"] = saving(Y[3][idx, (u > 0).astype(int)], v, days)
json.dump(out, open("results.json", "w"), indent=2)
