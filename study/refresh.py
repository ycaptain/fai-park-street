"""Optional public-data refresh, writing exclusively to a new destination."""

import datetime as dt, pathlib, sys, subprocess, concurrent.futures

root = pathlib.Path(sys.argv[1]).resolve()
root.mkdir(exist_ok=False)


def get(d):
    name = str(dt.date(2026, 12, d))
    url = f"https://performancedata.mbta.com/lamp/subway-on-time-performance-v1/{name}-subway-on-time-performance-v1.parquet"
    tmp = root / (name + ".tmp")
    r = subprocess.run(
        ["curl", "-fsSL", "--retry", "2", "--max-time", "45", url, "-o", str(tmp)]
    )
    if r.returncode == 0 and tmp.read_bytes()[:4] == b"PAR1":
        tmp.rename(root / (name + ".parquet"))
        print(name, "ok", flush=True)
    else:
        print(name, "unavailable", flush=True)


with concurrent.futures.ThreadPoolExecutor(3) as pool:
    list(pool.map(get, range(1, 11)))
if any(root.glob("*.parquet")):
    subprocess.run(
        [
            sys.executable,
            str(pathlib.Path(__file__).resolve().parent / "campus/extract.py"),
            "dec",
            str(root),
        ],
        cwd=root,
        check=True,
    )
