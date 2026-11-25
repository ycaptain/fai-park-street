"""Exploratory winter decomposition by the two pre-decision candidate flags.
Run in study/ after sh run.sh. Only paired winter trips enter this table.
"""

import csv
import gzip
import json
from pathlib import Path
import numpy as np


def summarize(rows):
    y = np.array([[int(r["T_G"]), int(r["T_O"])] for r in rows])
    cost = {
        p: y[np.arange(len(rows)), [int(r[p]) for r in rows]]
        for p in ("point", "corrected", "two", "four", "small", "full")
    }
    days, day_ids = np.unique([r["day"] for r in rows], return_inverse=True)
    draws = np.random.default_rng(311).integers(len(days), size=(5000, len(days)))
    totals = np.bincount(day_ids)[draws].sum(axis=1)
    results = {"n": len(rows), "days": len(days)}
    for a, b in [
        ("point", "corrected"),
        ("point", "two"),
        ("point", "four"),
        ("point", "small"),
        ("point", "full"),
        ("corrected", "full"),
        ("small", "full"),
    ]:
        s = cost[a] - cost[b]
        means = np.bincount(day_ids, weights=s)[draws].sum(axis=1) / totals
        results[a + "_" + b] = dict(
            net=int(s.sum()),
            mean=float(s.mean()),
            ci=np.percentile(means, [2.5, 97.5]).tolist(),
        )
    return results


if __name__ == "__main__":
    with gzip.open("decisions.csv.gz", "rt") as f:
        winter = [
            r
            for r in csv.DictReader(f)
            if "2026-01" <= r["day"] < "2026-04" and r["T_G"] and r["T_O"]
        ]
    groups = {
        title: summarize([r for r in winter if r["noG"] + r["noO"] == key])
        for title, key in [
            ("both", "00"),
            ("green_only", "01"),
            ("orange_only", "10"),
            ("neither", "11"),
        ]
    }
    overall = summarize(winter)
    assert sum(g["n"] for g in groups.values()) == overall["n"] == 9463
    for name in overall.keys() - {"n", "days"}:
        assert sum(g[name]["net"] for g in groups.values()) == overall[name]["net"]
    assert groups["both"]["point_corrected"]["net"] == 0
    assert overall["point_full"]["net"] == 221433
    groups["overall"] = overall
    Path("candidates.json").write_text(json.dumps(groups, indent=2) + "\n")
