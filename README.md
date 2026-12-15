# Park Street to Northeastern: Green or Orange?

You're on the Red Line pulling into Park Street. Do you get off for the Green Line E branch or stay on for one more stop and switch to Orange at Downtown Crossing?

For my CS 5100 project, I used MBTA train records to replay both trips from the same Red Line arrival. The clock stops at Curry Student Center, so the [replay](study/campus/routes.py) includes the walk to campus:

| Route | Get off at | Assumed walk to Curry |
| --- | --- | --- |
| Green E from Park Street | Northeastern University | 6 minutes |
| Orange from Downtown Crossing | Ruggles | 9 minutes |

That gives Green a three-minute advantage on foot. Can a shorter wait for Orange make up for it? The study compares rules for choosing a route using only information available when the Red Line reaches Park Street. Later train records tell us how long each trip would have taken.

## Set up and run the tests

The tests use small examples and need no transit data. From the repository root, use Python 3.10 and a POSIX shell with the `America/New_York` time zone database available.

```sh
python3.10 -m venv .venv
. .venv/bin/activate
python3 -m pip install -r requirements.txt
python3 study/test_routes.py -v
```

## Reproduce the paper

With the environment above active, run these commands from the repository root on macOS or Linux. You need `curl` and about 1 GB for the download cache, plus room for the results. Choose a new output directory. No paper download or account is required.

```sh
python3 reproduce.py ../park-replay
sh ../park-replay/study/run.sh
(cd ../park-replay/study && python3 figures.py)
```

The first command downloads 618 MBTA service days and one month of Belgian train events. It checks each file against its SHA-256 digest and rebuilds the station extracts and pilot queries. The analysis and plotting commands run offline.

Downloads are cached in `~/.cache/fai-park-street`. Use `--cache PATH` to change that location. If a download fails, rerun the same command to reuse verified files. A checksum mismatch stops preparation so a revised source cannot silently change the study.

A successful run prints `Checks passed.` The winter comparison covers 9,463 paired departures. Table 1 reports a mean saving of 23.40 seconds over the point ETA rule.

## Read the results

Look in `../park-replay/study` for the files below and in its `figures/` subdirectory for the three plots. To print Tables 1–3 again without refitting the models:

```sh
(cd ../park-replay/study && python3 article_tables.py)
```

| Question | Code | Output |
| --- | --- | --- |
| What was visible when the rider chose? | [Trip reconstruction](study/cohort.py), [arrival estimates](study/campus/routes.py) | `eligible.csv.gz` |
| Which route did each policy choose? | [Uniform-cost search](study/balanced430/ucs.py), [regression](study/campus/fit.py), [feature sets](study/columns.py), [comparisons](study/robustness.py) | `decisions.csv.gz` |
| What did the exact and greedy trees learn? | [Policy search](study/policy_search.py), [evaluation](study/analyze.py) | `analysis.json` |
| When did a different choice save time? | [Candidate groups](study/candidates.py), [threshold sweep](study/decision_tests.py), [switch costs](study/decomposition.py) | `candidates.json`, `decision_tests.json`, `decomposition.json` |
| What if one trip cannot be reconstructed? | [Service checks and bounds](study/guard.py) | `guard.json` |

To check the February example, refit the 65-column model, and verify the additional winter comparisons, run this from the repository root after the replay.

```sh
python3 study/check_paper.py ../park-replay/study
```

This checks all 9,463 winter choices and prints the path through tree 74, the exact and greedy policies’ gains and losses, the comparisons excluding January 19, and Summary versus corrected ETA. The tree inspection uses the pinned scikit-learn version.

In `decisions.csv.gz`, `0` means Green and `1` means Orange. A blank travel time means the trip couldn’t be reconstructed. Positive savings mean the alternative was faster by that many seconds.

The two averages answer different questions. **Full vs. Summary** counts every paired winter departure, including trips where both policies chose the same route. The **switch averages** in `decomposition.json` count only trips where the choice changed and both lines had a projected train.

The appendices cover the [Belgian pilot](study/pilot/replay.py), [deadline penalties](study/balanced430/policy.py) and [Copley Square replay](study/balanced430/transfer/compare.py). See the [winter protocol](study/campus/protocol.md) and [exploratory analysis notes](study/extension.md) for the order of these comparisons.

## Data

Boston records come from [MBTA LAMP](https://performancedata.mbta.com/). The Belgian pilot uses a subset of [RIDE Silver](https://huggingface.co/datasets/orailix/ride-silver) by Elliker and colleagues under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). DuckDB filters the February 2025 records to 16 stations. The [input manifest](inputs.json) lists the Boston service dates and checksums.
