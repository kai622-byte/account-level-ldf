# Reproducing the estimator study

Read [the study report](report.md) or open [the interactive comparison](comparison.html). The [design](protocol.md) defines the new seeds and planned comparisons. The calculator, original experiment, archived results and project selector remain unchanged.

## Read the evidence

- [selection.csv](selection.csv) gives one row per official method and mode. "Selected" includes fallback selections. "Lowest" includes numerical ties within 1e-12 in log score. The two methods with identical estimates each get credit in the CSV. The chart groups them. A benchmark has no candidate qualification count.
- [heldout.csv](heldout.csv) compares each row with always using the standard status adjustment. Positive `delta_pct` means the row has more mean squared error. `inverse_pct` reverses the ratio, so a positive value is the estimated cost of **keeping** standard. The 95% limits use the same orientation as their central estimate. `better`, `tied` and `worse` are paired seed counts for the row. `pooled_pct` first combines the seeds within each of the 44 cells. It is a sensitivity check for individual methods.
- [pairwise.csv](pairwise.csv) uses the same sign convention for every pair. The reference is the denominator. [groups.csv](groups.csv) breaks the held-out comparisons with standard down by scenario and account size. These are descriptive subgroup checks.
- [seeds.csv](seeds.csv) preserves the decision and scores for both halves of each run. Columns with method names are percentage changes from standard. `reporting_rule` follows the even-half decision onto the odd books. The `cost_vs` columns use the method named after "vs" as denominator. [switches.csv](switches.csv) isolates changes from standard. [slope-check.csv](slope-check.csv) reconstructs the scenarios in which the adverse slope criterion disqualified standard. The latter is a post hoc diagnostic. Slopes are in fractions of expected ultimate per unit change in the open ratio.
- The [evidence directory](evidence/) contains one JSON per seed. Each stores the entire decision, including paired statistics and disqualification messages, and cell MSE arrays indexed by scenario, band and method, with explicit labels. [Tail factors](tails.jsonl) and [tuning results](tuning.jsonl) are keyed by seed and scenario. Each tuning grid lists severity credibility constants 10, 30, 100, 300, 1,000 and 1,000,000 followed by regression minimum years 3, 4, 5, 6, 7, 8 and 10, in order without and then with exposure.

The `rule` row tests the published selector. `lowest-on-selection` applies the lowest observed primary score from the selection half without qualification or tie preference. `hindsight` takes the minimum score on the test half itself and is optimistic by construction. Both minima use the original candidates and same-input benchmarks. `severity-K300` is an additional diagnostic using the original S0 setting. It never competes for selection. "Fixed" here refers to the severity credibility parameter. All methods retain the scenario's calibrated tails and the book's fitted development.

## Verify the saved results

Run these commands from the revised project root in the locked Python environment. The underlying simulator, estimators and selector are the versions at [b3c99ac](https://github.com/kai622-byte/account-level-ldf/tree/b3c99acc30078c820f313e2988873a40546f224d). The first command checks the saved evidence. The others rebuild the summaries, chart and paper table from the same 32 per-seed records.

```sh
uv run --locked python docs/research/replication/audit.py
uv run --locked python docs/research/replication/summarize.py
uv run --locked python docs/research/replication/chart.py
uv run --locked python docs/research/replication/paper_table.py
```

## Generate new simulations with the same seeds

The runner is for a Unix-like system with a C compiler. Copy only the scripts into a new temporary directory so that the recalculation starts without cached evidence. On the review machine the array files occupied about 5 GiB. The runner can resume absent jobs within an unchanged design. Reduce the worker counts to limit memory use.

```sh
study=$(mktemp -d)
src=docs/research/replication
cp "$src"/*.py "$src/annual.c" "$src/run.sh" "$study/"
WORKERS=8 CALIBRATION_WORKERS=3 bash "$study/run.sh"
```

The runner calls the project's claim simulator, independent tail calibration, book development, estimator implementations and selection function. A compact C routine reads each claim's ordered events at each observed year-end. It constructs the portfolio triangles and the five most recent account years directly. The runner scores the candidates and allowable benchmarks and skips oracle diagnostics that never enter selection. The total and normalized errors use the same five account years as the paper. Even-indexed books enter the unmodified selector. A separate calculation checks its primary scores and paired standard errors against all candidate-benchmark pairs before writing evidence.

The runner also replays one even and one odd book in every seed and scenario using the ordinary snapshot path. To compare against 66 historical books and 11 tuning examples, and to replay one full S0 calibration and tuning grid, run the following additional command from the project root if the local archived `results/full` data are available. This optional comparison requires the compiled library from the previous step.

```sh
uv run --locked python "$study/validate.py"
```

Reproduction from the compact data does not require the original simulation arrays. The tables of individual switches and slope checks are made during the full run. The slope checks need the raw book arrays.
