"""Post hoc policy comparisons. Rerun in study/ after cohort and robustness."""

import csv
import gzip
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent / "campus"))
from routes import cases, stream, parse
from fit import saving
from columns import ETA, GROUPS, missing_trains


def fit_threshold(z, y):
    """Empirical travel-time minimizer, with equal gaps moving as a block."""
    order = np.argsort(z, kind="stable")
    gaps = z[order]
    # The sentinel just below the minimum represents choosing Orange on every training row.
    levels = np.unique(np.r_[np.nextafter(float(gaps[0]), -np.inf), gaps, 0.0])
    end = np.searchsorted(gaps, levels, side="right")
    differences = (y[order, 0] - y[order, 1]).astype(np.int64)
    totals = y[:, 1].sum() + np.r_[0, differences.cumsum()][end]
    j = min(range(len(levels)), key=lambda i: (totals[i], abs(levels[i]), levels[i]))
    return float(levels[j]), int(totals[j])


def verify_sweep():
    rng = np.random.default_rng(5100)
    for n in range(1, 101):
        z = rng.integers(-10, 11, size=n).astype(float)
        y = rng.integers(1, 301, size=(n, 2))
        cut, cost = fit_threshold(z, y)
        levels = [np.nextafter(z.min(), -np.inf), 0.0, *z]
        direct = min(
            (np.where(z <= t, y[:, 0], y[:, 1]).sum(), abs(t), t) for t in levels
        )
        assert direct == (cost, abs(cut), cut)


def design(x):
    green, orange = x[:, ETA].T
    no_green, no_orange = missing_trains(x).T
    return green - orange, 2 * no_green + no_orange


def fit():
    train = [r for r in stream("campus/rides_dev") if "2025-06" <= r["day"] < "2025-10"]
    assert len(train) == 10686
    z, groups = design(np.array([r["full"] for r in train]))
    y = np.array([r["y"] for r in train])
    global_cut, total = fit_threshold(z, y)
    info = {"global": dict(n=len(z), threshold=global_cut, total=total)}
    cuts = []
    for g, name in enumerate(GROUPS):
        m = groups == g
        cut, cost = fit_threshold(z[m], y[m]) if m.any() else (global_cut, 0)
        info[name] = dict(n=int(m.sum()), threshold=cut, total=cost)
        cuts.append(cut)
    assert sum(info[k]["total"] for k in info if k != "global") <= total
    return global_cut, np.array(cuts), info


def costs(y, picks):
    idx = np.arange(len(y))
    return {name: y[idx, a] for name, a in picks.items()}


def scan_pairs(day, raw, rows, transfer):
    """Independent linear scan for each original pair. Never skip an invalid first service."""
    events, stops = parse(raw)

    def leg(base, dest, ready, walk):
        for ts, train in stops[base]:
            if ts >= ready:
                end = events.get((dest, train))
                if events.get((base, train)) == ts and end and end > ts:
                    return end + walk
                return None

    for r in rows:
        t = r["t"]
        g = leg("Gpktrm", "Gnuniv", t + transfer, 360)
        o = leg("Odwnxg", "Orugg", events["Rdwnxg", r["id"]] + transfer, 540)
        if g and o:
            yield (day, t, r["id"]), [g - t, o - t]


def evaluate():
    verify_sweep()
    cut, cuts, train = fit()
    observations = list(stream("campus/rides_test"))
    z, groups = design(np.array([r["full"] for r in observations]))
    keys = [(r["day"], r["t"], r["id"]) for r in observations]
    dates = np.array([k[0] for k in keys])
    y = np.array([r["y"] for r in observations])
    with gzip.open("decisions.csv.gz", "rt") as f:
        rows = [
            r
            for r in csv.DictReader(f)
            if "2026-01" <= r["day"] < "2026-04" and r["T_G"] and r["T_O"]
        ]
    assert keys == [(r["day"], int(r["t"]), r["run"]) for r in rows]
    picks = {
        k: np.array([int(r[k]) for r in rows])
        for k in ("point", "corrected", "small", "full")
    }
    np.testing.assert_array_equal(picks["point"], (z > 0).astype(int))
    picks.update(
        pooled=(z > cut).astype(int), stratified=(z > cuts[groups]).astype(int)
    )
    c = costs(y, picks)
    report = dict(train=train, winter={k: float(v.mean()) for k, v in c.items()})
    report["winter_contrasts"] = {
        a + "_" + b: saving(c[a], c[b], dates)
        for a, b in (
            ("point", "pooled"),
            ("point", "stratified"),
            ("pooled", "stratified"),
            ("corrected", "stratified"),
            ("stratified", "small"),
            ("stratified", "full"),
        )
    }
    clock = json.load(open("campus/clock.json"))
    outcomes = {180: dict(zip(keys, y))}
    test_days = list(stream("campus/test"))
    for transfer in (120, 240):
        by_key = {}
        for day, raw in test_days:
            for r in cases(day, raw, clock, Counter(), transfer=transfer):
                by_key[(day, r["t"], r["id"])] = r["y"]
        outcomes[transfer] = by_key
    by_day = defaultdict(list)
    for trip in observations:
        by_day[trip["day"]].append(trip)
    for transfer in (120, 180, 240):
        slow = dict(
            item
            for d, raw in test_days
            for item in scan_pairs(d, raw, by_day[d], transfer)
        )
        assert set(slow) == set(keys).intersection(outcomes[transfer])
        assert all(np.array_equal(outcomes[transfer][k], v) for k, v in slow.items())
    common = set.intersection(*[set(o) for o in outcomes.values()])
    mask = np.array([k in common for k in keys])
    assert len(common) == mask.sum()
    same_picks = {k: v[mask] for k, v in picks.items()}
    sensitivity = {}
    for t in sorted(outcomes):
        data = np.array([outcomes[t][k] for k in keys if k in common])
        c = costs(data, same_picks)
        if t == 180:
            np.testing.assert_array_equal(y[mask], data)
        sensitivity[t] = dict(
            n=len(outcomes[t]),
            common=len(common),
            days=len(set(dates[mask])),
            changed_route_outcomes=np.sum(y[mask] != data, axis=0).tolist(),
            contrasts={
                a + "_" + b: saving(c[a], c[b], dates[mask])
                for a, b in (
                    ("point", "full"),
                    ("point", "small"),
                    ("point", "corrected"),
                    ("point", "stratified"),
                    ("small", "full"),
                    ("corrected", "full"),
                    ("corrected", "small"),
                )
            },
        )
        # The mean policy difference can change only where their actions differ.
        d_point, d_full = same_picks["point"], same_picks["full"]
        changes = d_point != d_full
        delta = data - y[mask]
        w = d_point - d_full
        by_route = np.array([-np.dot(w, delta[:, 0]), np.dot(w, delta[:, 1])])
        base = costs(y[mask], same_picks)
        assert (
            by_route.sum()
            == (c["point"] - c["full"] - base["point"] + base["full"]).sum()
        )
        sensitivity[t].update(
            net_change_G_O=by_route.tolist(),
            differing=int(changes.sum()),
            affected_differences=int((changes & (delta[:, 0] != delta[:, 1])).sum()),
        )
    report["readiness"] = sensitivity
    return report


if __name__ == "__main__":
    Path("decision_tests.json").write_text(json.dumps(evaluate(), indent=2) + "\n")
