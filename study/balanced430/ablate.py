"""Exploratory winter reanalysis. Remove both 18-column candidate blocks, retain both ETAs and all station summaries. No tuning."""

import sys

sys.path.insert(0, "../campus")
from fit import *

tr = [r for r in stream("../campus/rides_dev") if r["day"] < "2025-10"]
te = list(stream("../campus/rides_test"))
X, Z = [np.array([r["full"] for r in g]) for g in [tr, te]]
assert X.shape == (10686, 65) and Z.shape == (9463, 65)
target = np.array([r["y"][0] - r["y"][1] for r in tr])
y = np.array([r["y"] for r in te])
p, q = [
    HGB(**params).fit(X[:, k], target).predict(Z[:, k])
    for k in [np.arange(65), np.r_[0:18, 36:47]]
]
np.testing.assert_allclose(
    p, [r["diff"] for r in stream("../campus/scored")], atol=1e-6
)
cost = lambda a: y[np.arange(len(te)), (a > 0).astype(int)]
i = json.load(open("../campus/example.json"))["index"]
assert abs(p[i] + 31.74248) < 0.001
r = saving(cost(q), cost(p), [v["day"] for v in te])
r.update(full=float(p[i]), reduced=float(q[i]), orange=Z[i, 53:59].tolist())
json.dump(r, open("ablation.json", "w"), indent=2)
print(r)
