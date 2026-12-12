# Park Street to Northeastern: Green or Orange?

You're on the Red Line pulling into Park Street. Do you get off for the Green Line E branch or stay on for one more stop and switch to Orange at Downtown Crossing?

For my CS 5100 project, I used MBTA train records to replay both trips from the same Red Line arrival. The clock stops at Curry Student Center, so the [replay](study/campus/routes.py) includes the walk to campus:

| Route | Get off at | Assumed walk to Curry |
| --- | --- | --- |
| Green E from Park Street | Northeastern University | 6 minutes |
| Orange from Downtown Crossing | Ruggles | 9 minutes |

That gives Green a three-minute advantage on foot. Can a shorter wait for Orange make up for it? The study compares rules for choosing a route using only information available when the Red Line reaches Park Street. Later train records tell us how long each trip would have taken.

## Run the tests

The tests use small examples and need no transit data. From the repository root, use Python 3.10 and a POSIX shell with the `America/New_York` time zone database available.

```sh
python3 -m venv .venv
. .venv/bin/activate
python3 -m pip install -r requirements.txt
python3 study/test_routes.py -v
```

## Reproduce the paper

You'll need the original project PDF. The station extracts are in its **`code.zip` attachment**, which isn't in this repository. Save the attachment in the repository root. If your PDF reader doesn't show it, use Poppler:

```sh
pdfdetach -savefile code.zip -o code.zip /path/to/Chenzhen_Yao_CS5100_Project.pdf
```

Choose a directory that doesn't exist yet. These steps run offline:

```sh
python3 prepare.py code.zip ../park-replay
sh ../park-replay/study/run.sh
(cd ../park-replay/study && python3 figures.py)
```

[prepare.py](prepare.py) checks the SHA-256 checksum of `code.zip` before extracting it. Both versions of the paper include their own scripts and data. The commands above run that copy, so you can use the [latest checkout](https://github.com/ycaptain/fai-park-street) without matching it to a particular commit.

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

In `decisions.csv.gz`, `0` means Green and `1` means Orange. A blank travel time means the trip couldn’t be reconstructed. Positive savings mean the alternative was faster by that many seconds.

The two averages answer different questions. **Full vs. Summary** counts every paired winter departure, including trips where both policies chose the same route. The **switch averages** in `decomposition.json` count only trips where the choice changed and both lines had a projected train.

The appendices cover the [Belgian pilot](study/pilot/replay.py), [deadline penalties](study/balanced430/policy.py) and [Copley Square replay](study/balanced430/transfer/compare.py). The attachment includes the original winter protocol and notes on later exploratory comparisons.

## Data

The PDF contains the station extracts and queries used in the paper. Boston records come from [MBTA LAMP](https://performancedata.mbta.com/). The Belgian pilot uses a subset of [RIDE Silver](https://huggingface.co/datasets/orailix/ride-silver) by Elliker and colleagues under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Refreshing the raw extracts separately requires DuckDB and may fetch revised records.
