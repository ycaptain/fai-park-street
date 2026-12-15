"""Run with the repository requirements and a reproduced study directory."""

import csv
import gzip
import json
import sys
from pathlib import Path
from collections import Counter
import numpy as np
from sklearn.ensemble import HistGradientBoostingRegressor

data = Path(sys.argv[1])
sys.path.insert(0, str(data / "campus"))
from fit import params, saving


def get(name):
    with gzip.open(data / "campus" / ("rides_" + name + ".gz"), "rt") as f:
        return list(map(json.loads, f))


train = [a for a in get("dev") if a["day"] < "2025-10"]
test = get("test")
assert (len(train), len(test)) == (10686, 9463)
X = np.asarray([a["full"] for a in train])
y = np.asarray([a["y"][0] - a["y"][1] for a in train])
model = HistGradientBoostingRegressor(**params).fit(X, y)
V = np.asarray([a["full"] for a in test])
pred = model.predict(V)
with gzip.open(data / "decisions.csv.gz", "rt") as f:
    pairs = [
        i for i in csv.DictReader(f) if i["day"] < "2026-04" and i["T_G"] and i["T_O"]
    ]
assert len(pairs) == len(test)
for i, a, score in zip(pairs, test, pred):
    assert (i["day"], int(i["t"]), i["run"]) == (a["day"], a["t"], a["id"])
    assert int(i["full"]) == int(score > 0)
    assert list(map(int, (i["T_G"], i["T_O"]))) == a["y"]
print("Full winter decisions verified:", len(pairs))


def cost(i, k):
    return int(i["T_O" if i[k] == "1" else "T_G"])


for k in list(pairs[0])[7:]:
    d = [cost(i, "point") - cost(i, k) for i in pairs]
    print(
        k,
        "mean savings vs ETA",
        round(np.mean(d), 4),
        "changed",
        sum(i[k] != i["point"] for i in pairs),
        "wins",
        sum(x > 0 for x in d),
        "losses",
        sum(x < 0 for x in d),
        "over 30",
        sum(cost(i, k) > 1800 for i in pairs),
    )
print("full vs point", Counter((i["noG"], i["noO"]) for i in pairs))
print("training mean", y.mean())
a = next(j for j, r in enumerate(test) if r["t"] == 1771462442)
print("snapshot", test[a])
print("decisions", pairs[a])
p = list(model.staged_predict(V[a : a + 1]))
print("after 73,74,120", p[72], p[73], p[119])
# Inspect one fitted tree in scikit-learn 1.7.2. Leaf values include shrinkage.
nodes = model._predictors[73][0].nodes
node = 0
while not nodes[node]["is_leaf"]:
    v = nodes[node]
    col = int(v["feature_idx"])
    left = V[a, col] <= v["num_threshold"]
    print(
        "zero-based column", col, V[a, col], "<=" if left else ">", v["num_threshold"]
    )
    node = int(v["left"] if left else v["right"])
print(
    "training rows in leaf", nodes[node]["count"], "contribution", nodes[node]["value"]
)
np.testing.assert_allclose(p[73] - p[72], nodes[node]["value"])
np.testing.assert_allclose(p[119], -31.74248112609133)

# Training costs underlying the worked first split on Orange availability.
Y = np.asarray([r["y"] for r in train])
for mask, size, totals in [
    (X[:, 46] == 0, 901, [1515253, 1597204]),
    (X[:, 46] > 0, 9785, [16745426, 15130133]),
]:
    assert mask.sum() == size
    np.testing.assert_array_equal(Y[mask].sum(axis=0), totals)
assert pairs[a]["four"] == pairs[a]["exact"] == pairs[a]["corrected"] == "1"
assert pairs[a]["small"] == pairs[a]["full"] == "0"
print("Split totals and route choices verified.")

# Recompute the paper's post hoc contrasts on the same winter departures.
dates = np.array([i["day"] for i in pairs])
keep = dates != "2026-01-19"
assert keep.sum() == 9361
for baseline, policy in [
    ("point", "exact"),
    ("point", "full"),
    ("greedy", "exact"),
    ("corrected", "small"),
    ("small", "full"),
]:
    before, after = [
        np.array([cost(row, key) for row in pairs]) for key in (baseline, policy)
    ]
    delta = before - after
    print(policy, "vs", baseline)
    for label, mask in [
        ("winter", np.ones(len(pairs), dtype=bool)),
        ("without Jan 19", keep),
    ]:
        stats = saving(before[mask], after[mask], dates[mask])
        print(label, stats["seconds"], stats["ci"])
    if baseline == "greedy":
        assert sum(row["greedy"] != row["exact"] for row in pairs) == 255
        assert (sum(delta > 0), sum(delta < 0)) == (104, 151)
        print("seconds won and lost", delta[delta > 0].sum(), -delta[delta < 0].sum())

results = json.loads((data / "analysis.json").read_text())["train"]
print(
    "training seconds saved per trip",
    (results["greedy"]["cost"] - results["exact"]["cost"]) / len(train),
)
later = json.loads((data / "guard.json").read_text())["later"]
for key in ("point", "full"):
    print("service check, April-November", key, later[key]["saved"]["seconds"])
