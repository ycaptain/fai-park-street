# Learning Subway Transfer Decisions from Incomplete Train Observations

Source for the CS 5100 Park Street transfer study. The decision is whether to leave the Red Line at Park Street for Green E or stay aboard to Downtown Crossing for Orange. Both routes end at Curry Student Center. The cost is seconds from the same starting event.

## Reproduce the paper

The public repository contains the implementation and instructions. The **original paper PDF** carries the archived station extracts, manifests, pilot queries and a matching copy of the source in one attachment named **code.zip**. Download the original PDF before extracting the attachment. A browser preview may hide attachments. Save it through the PDF reader's Attachments panel or use Poppler from the directory containing the paper.

    pdfdetach -savefile code.zip -o code.zip paper.pdf

Run the following in a fresh checkout with Python 3.10, a POSIX shell and time zone data for America/New_York. The output directory must be new. The package installation needs internet access unless packages are cached. The experiment itself runs offline.

    python3 -m venv .venv
    . .venv/bin/activate
    python3 -m pip install -r requirements.txt
    python3 prepare.py code.zip ../park-replay
    sh ../park-replay/study/run.sh
    (cd ../park-replay/study && python3 figures.py)

The preparation step checks the ZIP checksum and matches each analysis script against this checkout. If the source has changed, use the revision printed in the PDF. Alternatively extract the ZIP into an empty directory, change to study and run the same shell script there. The five original campus study files have separate integrity checks.

For a quick solver test without the paper or transit data, run these after installing the dependencies.

    python3 study/policy_search.py
    (cd study && python3 -c 'from decision_tests import verify_sweep; verify_sweep()')

## Reading the implementation

| Paper | Implementation |
|---|---|
| Paired replay | [Observation and outcome construction](study/cohort.py) and [original time projections](study/campus/routes.py) |
| Route choice | [Priority queue](study/balanced430/ucs.py), [gap regression](study/campus/fit.py), [feature comparison](study/robustness.py) |
| Direct optimization | [Depth-limited policy search](study/policy_search.py), [threshold sweep and transfer sensitivity](study/decision_tests.py) |
| Candidate and coverage analysis | [Subgroup decomposition](study/candidates.py), [service check and missing-outcome bounds](study/guard.py) |
| Threshold errors and the February connection | [Switch costs, day sensitivity and boarding times](study/decomposition.py) |
| Supporting experiments | [Replanning](study/pilot/replay.py), [late penalty sweep](study/balanced430/policy.py), [destination change](study/balanced430/transfer/compare.py) |
| Consistency checks | [Independent totals](study/verify.py), [article tables](study/article_tables.py), [plots](study/figures.py) |

The script checks the principal tables and writes decomposition.json. The switch averages there use only changed decisions with candidates on both lines. The overall comparison includes every paired winter departure. The derived decisions.csv.gz records the choices for eligible departures. A 0 selects Green and a 1 selects Orange. Blank times denote unobserved outcomes. For each comparison, the reported saving is the baseline's realized time minus the alternative's time. Only the explicitly labeled bounds include incomplete journeys. The winter protocol and later exploratory tests are documented separately inside the attachment.

Transit sources include [MBTA LAMP](https://performancedata.mbta.com/) for Boston and [RIDE Silver](https://huggingface.co/datasets/orailix/ride-silver) by Elliker and colleagues for the Belgian pilot. The pilot uses a station and time subset under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Optional raw data refresh scripts require DuckDB and may yield a different archive vintage.
