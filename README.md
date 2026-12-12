# Park Street transfer study

At Park Street, should a rider take Green E or stay on Red for one more stop and transfer to Orange? Both routes end at Curry Student Center. The replay measures elapsed seconds from the same Red Line arrival.

## Run the study

Use Python 3.10, a POSIX shell and the America/New_York time zone database. Run these commands from the repository root. The tests use small synthetic examples and work without the paper.

    python3 -m venv .venv
    . .venv/bin/activate
    python3 -m pip install -r requirements.txt
    python3 study/test_routes.py -v

For the full replay, download the original PDF. Save its attachment as `code.zip` in this directory. If your reader hides attachments, use Poppler with the path to the downloaded file.

    pdfdetach -savefile code.zip -o code.zip /path/to/Chenzhen_Yao_CS5100_Project.pdf

Choose an unused output directory. The remaining steps run offline.

    python3 prepare.py code.zip ../park-replay
    sh ../park-replay/study/run.sh
    (cd ../park-replay/study && python3 figures.py)

`prepare.py` checks the archive digest and compares the bundled scripts with this checkout. For the earlier PDF marked `e0d4ad1`, it uses the verified scripts inside that attachment. Each paper links to its exact revision on page 7.

## Read the results

The output directory is `../park-replay/study`. To print Tables 1–3 again without fitting any models, run `(cd ../park-replay/study && python3 article_tables.py)`. The three plots are in `figures/`.

| Question | Code | Output |
| --- | --- | --- |
| What was visible when the rider chose? | [Trip reconstruction](study/cohort.py), [arrival estimates](study/campus/routes.py) | `eligible.csv.gz` |
| Which route did each policy choose? | [Uniform-cost search](study/balanced430/ucs.py), [regression](study/campus/fit.py), [feature sets](study/columns.py), [comparisons](study/robustness.py) | `decisions.csv.gz` |
| What did the exact and greedy trees learn? | [Policy search](study/policy_search.py), [evaluation](study/analyze.py) | `analysis.json` |
| When did a different choice save time? | [Candidate groups](study/candidates.py), [threshold sweep](study/decision_tests.py), [switch costs](study/decomposition.py) | `candidates.json`, `decision_tests.json`, `decomposition.json` |
| What if one trip cannot be reconstructed? | [Service checks and bounds](study/guard.py) | `guard.json` |

In `decisions.csv.gz`, 0 means Green and 1 means Orange. Blank travel times are unknown. A saving is the baseline time minus the alternative time. For example, the Full vs. Summary result averages across all paired winter departures. The switch means in `decomposition.json` cover only changed choices with a projected train on both lines.

The appendices cover the [Belgian pilot](study/pilot/replay.py), [deadline penalties](study/balanced430/policy.py) and [Copley Square replay](study/balanced430/transfer/compare.py). The attachment includes the original winter protocol and notes on later exploratory comparisons.

## Data

The PDF contains the station extracts and queries used in the paper. Boston records come from [MBTA LAMP](https://performancedata.mbta.com/). The Belgian pilot uses a subset of [RIDE Silver](https://huggingface.co/datasets/orailix/ride-silver) by Elliker and colleagues under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Refreshing the raw extracts separately requires DuckDB and may fetch revised records.
