"""Post-run consistency checks and a compact readout for the paper."""

import csv, gzip, json
from pathlib import Path
from hashlib import sha256


def load(name):
    return json.loads(Path(name + ".json").read_text())


def check(label, values, expected):
    rounded = [round(v, 2) for v in values]
    assert rounded == expected, (label, rounded, expected)
    print(label, *[f"{v:.2f}" for v in values])


for line in Path("campus/frozen.txt").read_text().splitlines():
    digest, name = line.split()
    assert sha256((Path("campus") / name).read_bytes()).hexdigest() == digest
with gzip.open("decisions.csv.gz", "rt") as f:
    rows = [
        r for r in csv.DictReader(f) if r["day"] < "2026-04" and r["T_G"] and r["T_O"]
    ]
assert len(rows) == 9463


def cost(row, name):
    return int(row[("T_G", "T_O")[int(row[name])]])


g = load("candidates")
for group, flags, expected in [
    ("both", "00", [0, 5.71, 6.05]),
    ("green_only", "01", [134.34, 139.78, 143.66]),
    ("orange_only", "10", [44.48, 44.48, 44.48]),
    ("neither", "11", [-14.96] * 3),
    ("overall", "", [17.12, 22.64, 23.40]),
]:
    sample = [r for r in rows if not flags or r["noG"] + r["noO"] == flags]
    assert len(sample) == g[group]["n"]
    net = [
        sum(cost(r, "point") - cost(r, k) for r in sample)
        for k in ("corrected", "small", "full")
    ]
    assert net == [
        g[group]["point_" + k]["net"] for k in ("corrected", "small", "full")
    ]
    check("Table 1. " + group, [n / len(sample) for n in net], expected)
assert g["green_only"]["point_full"]["net"] == 164056
assert g["both"]["corrected_full"]["net"] == 48784
assert g["overall"]["corrected_full"]["net"] == 59423
a = load("decision_tests")
for t, expected in [
    ("120", [16.18, 15.74, 10.45]),
    ("180", [23.44, 22.66, 17.12]),
    ("240", [35.98, 35.08, 19.02]),
]:
    v = a["readiness"][t]
    assert v["common"] == 9425 and v["differing"] == 1658
    check(
        "Actual transfer seconds " + t,
        [
            v["contrasts"]["point_" + k]["seconds"]
            for k in ("full", "small", "corrected")
        ],
        expected,
    )
check(
    "Threshold savings",
    [
        a["winter_contrasts"][k]["seconds"]
        for k in ("point_pooled", "point_stratified", "pooled_stratified")
    ],
    [-6.75, 12.43, 19.18],
)
guard = load("guard")
for period, means, bounds in [
    ("winter", [18.20, 6.95, 1.11], [16.23, 204, -15.28, 42.90]),
    ("later", [16.87, 9.49, 0.59], [16.02, 272, -2.12, 24.85]),
]:
    sample = guard[period]
    check(
        "Table 2. " + period,
        [sample[k]["seconds"] for k in ("guarded", "smallVsCorrected", "guardedDiff")],
        means,
    )
    check(
        "Table 3. " + period,
        [sample["guarded"]["cap"]["seconds"], *sample["guardBounds"]],
        bounds,
    )
print("Checks passed.")
