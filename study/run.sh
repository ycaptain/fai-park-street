#!/bin/sh
set -eu
cd "$(dirname "$0")"
export OMP_NUM_THREADS=4 OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1

(
    cd campus
    python3 routes.py dev
    python3 routes.py test
    python3 fit.py test
    python3 example.py
)
(
    cd balanced430
    python3 ucs.py
    python3 ablate.py
    python3 policy.py
)

python3 policy_search.py
python3 analyze.py
sh extra.sh
python3 verify.py

python3 cohort.py
python3 robustness.py
python3 guard.py
python3 candidates.py
python3 decision_tests.py
python3 article_tables.py
python3 decomposition.py > decomposition.json
