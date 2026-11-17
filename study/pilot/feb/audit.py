"""Verify February passenger traces and export audit counts."""

from collections import Counter
from pathlib import Path
import hashlib
import json
import sys

folder = Path(__file__).resolve().parent
sys.path.insert(0, str(folder.parent))
from audit_passenger_traces import check, load_events
from replay import POLICIES

manifest = folder / "queries.json"
digest = hashlib.sha256(manifest.read_bytes()).hexdigest()
assert digest == (folder / "queries.sha256").read_text().strip()
queries = json.loads(manifest.read_text())
rows = json.loads((folder / "results.json").read_text())
assert len(queries) == len({tuple(sorted(q.items())) for q in queries}) == 300
days = Counter(q["day"] for q in queries)
assert set(days) == {f"{d:02d}FEB2025" for d in range(1, 29)}
expected = {(i, policy) for i in range(1, 301) for policy in POLICIES}
assert (
    len(rows) == len(expected) and {(r["query"], r["policy"]) for r in rows} == expected
)
events = load_events(folder / "observations.csv")
boards = 0
for row in rows:
    q = queries[row["query"] - 1]
    assert row["day"] == q["day"]
    boards += check(row, q, events)
counts = {
    p: dict(Counter(r["status"] for r in rows if r["policy"] == p)) for p in POLICIES
}
print(
    json.dumps(
        dict(
            manifest_sha256=digest,
            queries=len(queries),
            operating_days=len(days),
            traces=len(rows),
            boardings=boards,
            outcomes=counts,
        ),
        indent=2,
    )
)
