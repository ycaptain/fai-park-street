"""Exploratory reuse. Fixed examples: 0, 5, 15, 30 extra minutes per miss. No tuning."""

import gzip, json, csv, itertools
import numpy as np

r = list(map(json.loads, gzip.open("../campus/scored.gz", "rt")))
a = np.array([v["diff"] for v in r])
p = np.array([v["odds"] for v in r])
b = p[:, 0] - p[:, 1]
y = np.array([v["y"] for v in r])
i = np.arange(len(r))
base = (a > 0).astype(int)
assert np.array_equal(base, [v["picks"]["tracker"] for v in r])
assert np.all(a != 0)
time = y[i, base]
late = (time > 1800).astype(int)
# Each decision changes at most once. Store grouped events, exact ties go to Green.
events = sorted((-a[j] / b[j], j) for j in i if a[j] * b[j] < 0)
dt = y[i, 1 - base] - time
dl = (y[i, 1 - base] > 1800).astype(int) - late
state = np.array([0, 0, 0])
bounds = [0.0]
states = [state.copy()]
with open("switches.csv", "w") as f:
    w = csv.writer(f)
    w.writerow(
        [
            "penalty seconds",
            "changed at tie",
            "total extra seconds at tie",
            "net misses at tie",
            "changed just above",
            "total extra seconds just above",
            "net misses just above",
        ]
    )
    for k, g in itertools.groupby(events, key=lambda z: z[0]):
        js = [j for _, j in g]
        tie = state.copy()
        for j in js:
            inc = [1, dt[j], dl[j]]
            if base[j] == 1:
                tie += inc
            state += inc
        w.writerow([k, *tie, *state])
        bounds.append(k)
        states.append(state.copy())
# Verify every open interval against direct scoring.
for k, end, st in zip(bounds, bounds[1:] + [bounds[-1] * 2 + 1], states):
    mask = ((a + (k + end) / 2 * b) > 0) != base
    assert np.array_equal(st, [mask.sum(), dt[mask].sum(), dl[mask].sum()])
days, ix = np.unique([v["day"] for v in r], return_inverse=True)
sample = np.random.default_rng(311).integers(len(days), size=(5000, len(days)))


def ci(x):
    z = np.bincount(ix, weights=x)[sample].sum(1) / np.bincount(ix)[sample].sum(1)
    return [float(x.mean()), *np.percentile(z, [2.5, 97.5]).tolist()]


out = {
    "events": len(events),
    "thresholds": len(bounds) - 1,
    "n": len(r),
    "days": len(days),
}
for k in [0, 300, 900, 1800]:
    pick = (a + k * b > 0).astype(int)
    mask = pick != base
    v = dt * mask
    l = dl * mask
    out[k] = dict(
        changed=int(mask.sum()),
        saved=int(sum(l < 0)),
        new=int(sum(l > 0)),
        extra_seconds=ci(v),
        extra_late_pp=ci(l * 100),
        extra_cost=ci(v + k * l),
        predicted=p[i, pick].mean(),
        observed=(late + l).mean(),
    )
    if k == 900:
        j = np.flatnonzero(mask)[0]
        out["first_change"] = dict(
            index=int(j),
            gap=a[j],
            prob=p[j].tolist(),
            threshold=-a[j] / b[j],
            times=y[j].tolist(),
        )
j = json.load(open("../campus/example.json"))["index"]
out["class_example"] = [a[j], *p[j], a[j] + 900 * b[j]]
json.dump(out, open("policy.json", "w"), indent=2)
print(out)
