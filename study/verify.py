"""Cross-check the article's tables and examples with independent sums."""

import sys, csv, json, gzip
from pathlib import Path

sys.path.insert(0, "campus")
import numpy as np
from fit import saving
from routes import stream, parse, cases, Counter


def read(s):
    return json.loads(Path(s + ".json").read_text())


C = read("campus/clock")
A = read("analysis")
s = read("sensitivity")
assert read("campus/service")["n"] == 9341
assert read("pilot/feb/audit")["boardings"] == 2346
assert read("balanced430/transfer/results")["n"][-1] == 3594
ex = read("campus/example")
ev, _ = parse(dict(stream("campus/test"))["2026-02-18"])
assert ev["Odwnxg", ex["run"]] == ex["observed"] == ex["ready"] - 129
assert ev["Occmnl", ex["run"]] + 386 - ex["observed"] == 39
assert ex["trip"]["u"] - ex["trip"]["t"] == 195
assert np.flatnonzero(np.array(A["winter"]["example"]) < 0)[0] == 74
out = {}
for k in ("winter", "dec"):
    rows = (
        list(stream("campus/rides_test"))
        if k == "winter"
        else [r for d, e in stream("dec") for r in cases(d, e, C, Counter())]
    )
    csvrows = list(csv.DictReader(open(k + ".csv")))
    assert [r["t"] for r in rows] == [int(v["t"]) for v in csvrows]
    days = np.array([r["day"] for r in rows])
    x, e, y = [np.array([r[key] for r in rows]) for key in ("full", "eta", "y")]
    missing = x[:, [17, 46]] == 0
    fixed = e + missing * s["offset"]
    i = np.arange(len(y))
    costs = {
        name: y[i, np.array([int(r["chooseOrange_" + name]) for r in csvrows])]
        for name in A[k]["totals"]
    }
    costs["corrected"] = y[i, fixed.argmin(1)]
    if k == "winter":
        assert np.sum(costs["corrected"] > 1800) == 1174
        assert np.sum(costs["risk900"] - costs["full"]) == 19289
        assert np.sum(costs["eta"] - costs["full"]) == 221433
        for tag in ["eta", "tree", "fixed", "old", "rate_rule", "eta_fit"]:
            data = read("campus/test-results")["default"]
            assert (
                abs(
                    data["results"][tag]["seconds"]
                    - costs["full"].mean()
                    - data["compare"][tag]["seconds"]
                )
                < 1e-7
            )
    out[k] = saving(costs["corrected"], costs["summary"], days)
    for name, values in A[k]["totals"].items():
        assert abs(costs[name].mean() - values[0]) < 1e-8
        assert np.sum(costs[name] > 1800) == values[1]
    assert np.array_equal(costs["eta"], y[i, e.argmin(1)])
    assert np.array_equal(costs["oracle"], y.min(1))
    assert np.array_equal(
        costs["eta"] - costs["full"], [int(r["savingVsETA"]) for r in csvrows]
    )
tr = [r for r in stream("campus/rides_dev") if r["day"] < "2025-10"]
for val in [0, 1]:
    a = np.array([r["y"] for r in tr if (r["full"][46] > 0) == val])
    out["root" + str(val)] = [len(a), *a.mean(0).tolist()]
Path("checks.json").write_text(json.dumps(out, indent=2))
print("Article checks passed")
