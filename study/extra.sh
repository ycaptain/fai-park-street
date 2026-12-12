#!/bin/sh
set -eu
cd "$(dirname "$0")"
export OMP_NUM_THREADS=4 OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1

python3 sensitivity.py
(
    cd pilot
    python3 reproduce.py
    python3 feb/audit.py > feb/audit.json
    python3 summarize_replay.py feb/results.json feb/queries.json > feb/summary.md
)
(
    cd balanced430/transfer
    python3 routes.py dev
    python3 compare.py
)
(cd campus && python3 service.py)
