"""Two invocations keep selection on the planned projection separate from evaluation."""

import argparse
import csv
from collections import defaultdict
from datetime import datetime
import hashlib
import json
from pathlib import Path
import random
from time import perf_counter
from pilot import STATIONS, build, search
from extract_observations import extract
from replay import run

DATES = [f"{d:02d}FEB2025" for d in range(1, 29)]


def select(source, out):
    import duckdb

    db = duckdb.connect()
    db.read_parquet(str(source)).create_view("ev")
    rows = db.execute(
        """
      SELECT DISTINCT service_date,train_id,op_id,event_type,planned_ts FROM ev
      WHERE service_date IN (SELECT unnest(?)) AND op_id IN (SELECT unnest(?))
      AND event_type IN ('A','D') AND planned_ts IS NOT NULL ORDER BY ALL
    """,
        [DATES, STATIONS],
    ).fetchall()
    days = defaultdict(list)
    for day, train, s, k, t in rows:
        days[day].append(
            dict(train=str(train), station=s, event=k, planned=t.isoformat())
        )
    rng = random.Random(5100)
    generators = []
    for day in DATES:
        rides, _ = build(
            day, sorted(days[day], key=lambda r: (r["train"], r["planned"], r["event"]))
        )
        pairs = [
            (a, b, t)
            for a in STATIONS
            for b in STATIONS
            if a != b
            for t in range(21600, 72001, 1800)
        ]
        rng.shuffle(pairs)

        def eligible(day, rides, pairs):
            for a, b, t in pairs:
                path, _ = search(rides, a, b, t)
                if len(path) == 2:
                    yield dict(day=day, origin=a, destination=b, start=t)

        generators.append(eligible(day, rides, pairs))
    sample = []
    while len(sample) < 300:
        count = len(sample)
        for candidates in generators:
            item = next(candidates, None)
            if item:
                sample.append(item)
            if len(sample) == 300:
                break
        if count == len(sample):
            break
    sample.sort(key=lambda r: r["day"])
    out.write_text(json.dumps(sample, indent=2) + "\n")
    out.with_suffix(".sha256").write_text(
        hashlib.sha256(out.read_bytes()).hexdigest() + "\n"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=["select", "prepare", "evaluate"])
    parser.add_argument("source", type=Path)
    parser.add_argument("folder", type=Path)
    args = parser.parse_args()
    args.folder.mkdir(exist_ok=True)
    manifest = args.folder / "queries.json"
    if args.mode in ("select", "prepare"):
        select(args.source, manifest)
    if args.mode in ("prepare", "evaluate"):
        assert (
            hashlib.sha256(manifest.read_bytes()).hexdigest()
            == manifest.with_suffix(".sha256").read_text().strip()
        )
        data = args.folder / "observations.csv"
        extract(args.source, data, DATES)
        if args.mode == "evaluate":
            run(data, json.loads(manifest.read_text()), args.folder / "results.json")
