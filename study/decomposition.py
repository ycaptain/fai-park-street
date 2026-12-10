"""Post hoc checks of threshold switches, daily gains and the February transfer."""

from collections import Counter
import csv
import gzip
import json
from pathlib import Path
import statistics
import sys

from columns import CANDIDATES, ETA, GROUPS


def winter_pairs(base, cuts):
    """Positive gains favor the grouped threshold or Full, respectively."""
    with (
        gzip.open(base / "decisions.csv.gz", "rt") as decisions,
        gzip.open(base / "eligible.csv.gz", "rt") as features,
    ):
        for row, x in zip(
            csv.DictReader(decisions), csv.DictReader(features), strict=True
        ):
            assert all(row[k] == x[k] for k in ("day", "t", "run"))
            if not ("2026-01" <= row["day"] < "2026-04" and row["T_G"] and row["T_O"]):
                continue
            no_green, no_orange = (float(x[f"x{i}"]) == 0 for i in CANDIDATES)
            assert (no_green, no_orange) == (int(row["noG"]), int(row["noO"]))
            group = GROUPS[2 * no_green + no_orange]
            green, orange = (float(x[f"x{i}"]) for i in ETA)
            gap = green - orange
            point, corrected, full = (
                int(row[k]) for k in ("point", "corrected", "full")
            )
            picked = int(gap > cuts[group])
            assert point == int(gap > 0)
            if group == "both":
                assert corrected == point
                assert (picked != corrected) == (cuts[group] < gap <= 0)
            times = (int(row["T_G"]), int(row["T_O"]))
            yield (
                group,
                row["day"],
                picked != corrected,
                times[corrected] - times[picked],
                times[point] - times[full],
            )


def training_switches(base, cut):
    # Both candidates present: only Green-to-Orange changes are possible.
    assert cut < 0
    with gzip.open(base / "campus/rides_dev.gz", "rt") as trips:
        for trip in map(json.loads, trips):
            if not "2025-06" <= trip["day"] < "2025-10":
                continue
            if not all(trip["full"][i] > 0 for i in CANDIDATES):
                continue
            green, orange = trip["eta"]
            if cut < green - orange <= 0:
                yield trip["y"][0] - trip["y"][1]


def switch_stats(gains):
    return dict(
        n=len(gains),
        wins=sum(v > 0 for v in gains),
        losses=sum(v < 0 for v in gains),
        net=sum(gains),
        mean=statistics.mean(gains),
        median=statistics.median(gains),
    )


def february_transfer(base):
    example = json.loads((base / "campus/example.json").read_text())
    trip = example["trip"]
    assert trip["day"] == "2026-02-18"
    with gzip.open(base / "campus/test.gz", "rt") as days:
        raw = next(stops for day, stops in map(json.loads, days) if day == trip["day"])
    stops = {ts for station, _, ts in raw if station == "Odwnxg" and ts}
    ready = trip["u"] + 180
    missed = max(t for t in stops if t < ready)
    board = min(t for t in stops if t >= ready)
    assert missed == example["observed"] and board == trip["o"][0]
    assert trip["o"][1] - trip["t"] + 540 == trip["y"][1]
    assert trip["y"][1] - trip["y"][0] == example["diff"]
    start = trip["t"]
    return dict(
        missed=missed - start,
        ready=ready - start,
        board=board - start,
        wait=board - ready,
    )


def summarize(base):
    model = json.loads((base / "decision_tests.json").read_text())
    cuts = {name: model["train"][name]["threshold"] for name in GROUPS}
    results = {
        name: dict(
            n=0, switches=0, threshold_net=0, full_net=0, full_net_excluding_Jan19=0
        )
        for name in GROUPS
    }
    daily = Counter()
    winter = []
    for group, day, changed, cut_gain, full_gain in winter_pairs(base, cuts):
        row = results[group]
        row["n"] += 1
        row["switches"] += changed
        row["threshold_net"] += cut_gain
        row["full_net"] += full_gain
        daily[day] += full_gain
        if day != "2026-01-19":
            row["full_net_excluding_Jan19"] += full_gain
        if group == "both" and changed:
            winter.append(cut_gain)
    assert daily.most_common(1)[0][0] == "2026-01-19"

    total = sum(row["threshold_net"] for row in results.values())
    n = sum(row["n"] for row in results.values())
    assert n == 9463
    assert total / n == model["winter_contrasts"]["corrected_stratified"]["seconds"]
    results["cut_minus_corrected_seconds_lost_per_trip"] = -total / n
    for key in ("full_net", "full_net_excluding_Jan19"):
        net = sum(results[group][key] for group in GROUPS)
        results["green_only_fraction_" + key] = results["green_only"][key] / net
    results["both_switches_train"] = switch_stats(
        list(training_switches(base, cuts["both"]))
    )
    results["both_switches_winter"] = switch_stats(winter)
    results["Feb18_seconds_after_Park"] = february_transfer(base)
    return results


if __name__ == "__main__":
    base = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent
    print(json.dumps(summarize(base), indent=2))
