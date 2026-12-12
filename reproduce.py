"""Rebuild the paper inputs from public archives in a fresh directory."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import gzip
from hashlib import sha256
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parent
LAMP = "https://performancedata.mbta.com/lamp/subway-on-time-performance-v1"
RIDE = (
    "https://huggingface.co/datasets/orailix/ride-silver/resolve/"
    "bfecc4ad665d59fd2acf3e1f37beba2a7f94ff74/events/events_202502.parquet"
)
RIDE_HASH = "09c7fb7c5f4508ca76c3ce0c38f5bc6c49d7f4c1da8220eb6c4b941b4c5da49b"


def download(job):
    url, path, digest = job
    if path.exists() and sha256(path.read_bytes()).hexdigest() == digest:
        return
    with TemporaryDirectory(dir=path.parent) as tmp:
        part = Path(tmp) / "data"
        subprocess.run(
            [
                "curl",
                "-fsSL",
                "--retry",
                "3",
                "--max-time",
                "120",
                "-o",
                str(part),
                url,
            ],
            check=True,
        )
        if sha256(part.read_bytes()).hexdigest() != digest:
            raise ValueError(f"Source changed: {url}. Expected SHA-256 {digest}")
        part.replace(path)


def fetch(inputs, cache):
    cache.mkdir(parents=True, exist_ok=True)
    days = {}
    for item in inputs.values():
        for day, digest in item["days"].items():
            if days.setdefault(day, digest) != digest:
                raise ValueError(f"Conflicting checksums for {day}")
    jobs = [(RIDE, cache / "ride.parquet", RIDE_HASH)]
    for day, digest in sorted(days.items()):
        url = f"{LAMP}/{day}-subway-on-time-performance-v1.parquet"
        jobs.append((url, cache / f"{day}.parquet", digest))
    with ThreadPoolExecutor(max_workers=4) as pool:
        for i, _ in enumerate(pool.map(download, jobs), 1):
            if i % 50 == 0 or i == len(jobs):
                print(f"Verified {i}/{len(jobs)} source files", flush=True)


def build(inputs, cache, study):
    for name, item in inputs.items():
        script = (
            "balanced430/transfer/extract.py"
            if name.startswith("balanced430/")
            else "campus/extract.py"
        )
        with TemporaryDirectory() as folder:
            for day in item["days"]:
                filename = day + ".parquet"
                (Path(folder) / filename).symlink_to(cache / filename)
            subprocess.run(
                [sys.executable, script, name, folder], cwd=study, check=True
            )
        with gzip.open(study / (name + ".gz")) as f:
            if sha256(f.read()).hexdigest() != item["sha256"]:
                raise ValueError(f"Station extract mismatch: {name}")
    pilot = study / "pilot"
    subprocess.run(
        [sys.executable, "february.py", "prepare", cache / "ride.parquet", "feb"],
        cwd=pilot,
        check=True,
    )
    expected = {
        "queries.json": "a7792918545220a6fc0559579c474d42b872f3611ce795c7177caa4738b70120",
        "observations.csv": "26e7c126c2a2d441c81ad7e14eb598558f96d73bbf4bf687a3ab337069311fcd",
    }
    for name, digest in expected.items():
        if sha256((pilot / "feb" / name).read_bytes()).hexdigest() != digest:
            raise ValueError(f"Pilot input mismatch: {name}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    parser.add_argument(
        "--cache", type=Path, default=Path.home() / ".cache/fai-park-street"
    )
    args = parser.parse_args()
    dest = args.destination.resolve()
    cache = args.cache.resolve()
    if (
        dest.exists()
        or dest.is_relative_to(ROOT / "study")
        or cache.is_relative_to(dest)
    ):
        parser.error(
            "Choose an unused directory outside study/ and separate from the cache."
        )
    inputs = json.loads((ROOT / "inputs.json").read_text())
    fetch(inputs, cache)
    dest.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=dest.parent) as folder:
        study = Path(folder) / "study"
        shutil.copytree(
            ROOT / "study", study, ignore=shutil.ignore_patterns("__pycache__")
        )
        build(inputs, cache, study)
        Path(folder).rename(dest)
    print(f"Ready: {dest / 'study'}")


if __name__ == "__main__":
    main()
