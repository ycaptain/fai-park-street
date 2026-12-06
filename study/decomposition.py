"""Post hoc checks of the winter replay. Run after decision_tests.py.

All gains are seconds saved. Compare the group thresholds against corrected
ETA and Full against point ETA. The February example checks station times
independently of the boarding search. No fitted decisions change here.
"""

from collections import Counter
from pathlib import Path
import csv, gzip, json, sys, statistics

base = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent
model = json.loads((base / "decision_tests.json").read_text())
names = ["both", "green_only", "orange_only", "neither"]
cuts = [model["train"][k]["threshold"] for k in names]
groups = [[] for _ in names]
# The feature matrix stores ETA and candidate count at offsets 16 and 17
# for Green, 45 and 46 for Orange. Action 0 is Green, 1 is Orange.

with (
    gzip.open(base / "decisions.csv.gz", "rt") as fd,
    gzip.open(base / "eligible.csv.gz", "rt") as fe,
):
    for a, b in zip(csv.DictReader(fd), csv.DictReader(fe), strict=True):
        assert all(a[k] == b[k] for k in ("day", "t", "run"))
        if not ("2026-01" <= a["day"] < "2026-04" and a["T_G"] and a["T_O"]):
            continue
        g = 2 * int(a["noG"]) + int(a["noO"])
        z = float(b["x16"]) - float(b["x45"])
        t = [int(a["T_G"]), int(a["T_O"])]
        assert int(a["point"]) == int(z > 0)
        assert g == 2 * int(float(b["x17"]) == 0) + int(float(b["x46"]) == 0)
        action = int(z > cuts[g])
        other = int(a["corrected"])
        if g == 0:
            assert other == int(z > 0)
            assert (action != other) == (cuts[0] < z <= 0)
        groups[g].append(
            dict(
                day=a["day"],
                cut_gain=t[other] - t[action],
                changed=int(action != other),
                full_gain=t[int(a["point"])] - t[int(a["full"])],
            )
        )
results = {}
# Sensitivity to the single day with the greatest total Full gain.
daily = Counter()
for group in groups:
    for item in group:
        daily[item["day"]] += item["full_gain"]
assert daily.most_common(1)[0][0] == "2026-01-19"
for name, rows in zip(names, groups):
    results[name] = dict(
        n=len(rows),
        switches=sum(r["changed"] for r in rows),
        threshold_net=sum(r["cut_gain"] for r in rows),
        full_net=sum(r["full_gain"] for r in rows),
        full_net_excluding_Jan19=sum(
            r["full_gain"] for r in rows if r["day"] != "2026-01-19"
        ),
    )
total = sum(x["threshold_net"] for x in results.values())
n = sum(map(len, groups))
assert total / n == model["winter_contrasts"]["corrected_stratified"]["seconds"]
assert n == 9463
results["cut_minus_corrected_seconds_lost_per_trip"] = -total / n
for k in ("full_net", "full_net_excluding_Jan19"):
    results["green_only_fraction_" + k] = results["green_only"][k] / sum(
        results[g][k] for g in names
    )
# Both candidates present: corrected ETA uses zero. For a negative
# fitted threshold every changed action goes from Green to Orange.
assert cuts[0] < 0
with gzip.open(base / "campus/rides_dev.gz", "rt") as f:
    train = [
        row["y"][0] - row["y"][1]
        for row in map(json.loads, f)
        if "2025-06" <= row["day"] < "2025-10"
        and row["full"][17] > 0
        and row["full"][46] > 0
        and cuts[0] < row["eta"][0] - row["eta"][1] <= 0
    ]
for label, vals in [
    ("train", train),
    ("winter", [r["cut_gain"] for r in groups[0] if r["changed"]]),
]:
    results["both_switches_" + label] = dict(
        n=len(vals),
        wins=sum(v > 0 for v in vals),
        losses=sum(v < 0 for v in vals),
        net=sum(vals),
        mean=statistics.mean(vals),
        median=statistics.median(vals),
    )
with gzip.open(base / "campus/test.gz", "rt") as f:
    raw = next(r for d, r in map(json.loads, f) if d == "2026-02-18")
ex = json.loads((base / "campus/example.json").read_text())
r = ex["trip"]
assert r["day"] == "2026-02-18"
platform = r["u"] + 180
stops = sorted(set(ts for s, run, ts in raw if s == "Odwnxg" and ts))
assert max(t for t in stops if t < platform) == ex["observed"]
assert min(t for t in stops if t >= platform) == r["o"][0]
results["Feb18_seconds_after_Park"] = dict(
    missed=ex["observed"] - r["t"],
    ready=platform - r["t"],
    board=r["o"][0] - r["t"],
    wait=r["o"][0] - platform,
)
assert r["o"][0] - r["t"] + (r["o"][1] - r["o"][0]) + 540 == r["y"][1]
assert r["y"][1] - r["y"][0] == ex["diff"]
print(json.dumps(results, indent=2))
