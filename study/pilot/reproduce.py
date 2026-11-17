import json
from pathlib import Path
from replay import run

folder = Path("feb")
run(
    folder / "observations.csv",
    json.loads((folder / "queries.json").read_text()),
    folder / "results.json",
)
