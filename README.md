<img src="assets/icon.svg" width="64" height="64" alt="">

# LDf

Developing one account's losses with loss development factors taken from a much larger portfolio, adjusted for the account's own open and closed claims.

## Try the simulator

Compare the account estimate with incurred loss × the portfolio LDF. Open a built-in example, then import your own triangles or LDFs from CSV or paste spreadsheet cells. Change the assumptions and see which method comes closer to the simulated final loss.

- [Download the simulator kit (ZIP)](https://raw.githubusercontent.com/kai622-byte/account-level-ldf/main/downloads/ldf-simulator.zip) with CSV templates, a guide and optional connectors. Extract it and open **ldf-simulator.html**.
- [Save the standalone HTML simulator](https://raw.githubusercontent.com/kai622-byte/account-level-ldf/main/downloads/ldf-simulator.html) for offline use without installation. If the browser shows source code, right-click the link, choose **Save link as**, and keep the `.html` extension.

**To check accuracy against real outcomes**, use inputs from a past valuation and add known final losses in `actual_ultimate`. The **Actuals** tab scores those years separately. A simulation alone cannot establish accuracy on your accounts.

**Privacy.** Imports and calculations stay in your browser. The ZIP includes an optional Python 3.10+ launcher for Claude, a company Copilot gateway or Microsoft 365 Copilot. You review and approve a summary before each send. See the [input guide, assumptions and connector setup](simulator/README.md).

## Research and examples

- [Literature review](docs/research/literature-review.md): what published actuarial work says, and the gap.
- [Methodology](docs/research/methodology.md): the estimator, its assumptions and the proofs, with worked examples and the numerical checks.
- [Proof of the adjustment](docs/research/adjustment-proof.md): the finding proved step by step in one document, with the parts checked in Lean 4 and the parts that rest on paper proofs listed separately.
- [Simulation parameters](docs/research/simulation-parameters.md) and [findings](docs/research/simulation-findings.md): a claim-level simulation study, fixed in advance, that scores the adjustment against benchmarks and selects what the calculator applies. Two corrections to these documents and what was added after the study are in [corrections and addenda](docs/research/corrections-and-addenda.md).
- [Estimator selection across 32 independent seeds](docs/research/replication/report.md) includes test errors, severity comparisons and the fallback diagnostic. See the [reproduction guide](docs/research/replication/README.md) and [corrections and addenda](docs/research/corrections-and-addenda.md).
- [Real portfolios](docs/research/real-book/calibration.md): the method's portfolio-level quantities on other liability occurrence triangles from public statutory statements, with the [reconciliation](docs/research/real-book/reconciliation.md) of the extracted data, a [backtest](docs/research/real-book/backtest.md), the [worked account](docs/research/real-book/worked-account.md) and a [simulated scenario fitted to the real portfolio](docs/research/real-book/fitted-scenario.md). The data and their basis are described in [data/filings](data/filings/README.md).
- [Getting started](docs/getting-started.md): step-by-step instructions to install and run the calculator on Windows or Mac without a terminal, load your own data and read the results.
- [Calculator guide](docs/calculator-guide.md): a local page that takes a portfolio's incurred, open-count and reported-count triangles and one account's history, and returns ultimate loss and ultimate count by year.
- [Revised paper](docs/paper/paper.pdf), 13 December 2026 ([source](docs/paper/paper.tex)), with its generated tables in [docs/paper/tables](docs/paper/tables).

The paper and the notes say portfolio. The code's names say book for the same thing, and so do the study's [protocol](docs/research/simulation-parameters.md) and [findings](docs/research/simulation-findings.md), which are kept as they were written; the estimator shown as `portfolio-factor` is `book-factor` there.

Everything under `examples/` and `results/` is simulated. `data/filings/` holds triangles reproduced from public statutory filings; they are not covered by the MIT license (see [data/filings](data/filings/README.md)).

## Portable module and desktop app (`account-level-ldf`)

- [Desktop calculator and quick start](desktop/README.md) for macOS, Windows and a single offline HTML file. Import portfolio triangles, edit an account, adjust case reserves, save a case and export results.
- [Four reserve scenarios](tools/reserve_scenarios/README.md) compare five reserve settings with the portfolio LDF control at 13 monthly valuations.
- [Download the offline example](https://raw.githubusercontent.com/kai622-byte/account-level-ldf/main/examples/account-level-ldf-example.html). Save the HTML file and open it in a browser to edit a simulated account. The youngest year starts at 17 months.
- [Download the Python ZIP](https://raw.githubusercontent.com/kai622-byte/account-level-ldf/main/downloads/account-level-ldf.zip) for the module, CSV examples and integration guide. The original CSV starts at 12 months.

[The one-file Python module](src/ldf/account_level_ldf.py) runs on Python 3.10+ with no third-party packages. Calibrate a portfolio once, then reuse it for each account. The [integration guide](docs/account-level-ldf.md) covers the inputs, the calculation and a worked example.

```bash
python -S tools/try_example.py --age 17
python -S tools/try_example.py --reserve-percent 20 --reserve-through-age 24
python -S tools/try_example.py --benchmark
```

The optional [reserve adequacy control](docs/account-level-ldf.md#reserve-adequacy-in-uw-workbench) adds a signed percentage of booked case reserves or a fixed amount per open claim. You can limit it to younger ages. Zero preserves the original calculation and the portfolio LDF comparison stays independent.

Account histories typically cover five years and can include up to ten. **When a portfolio update shows few open claims at 120 months or later, use affected account factors with caution.** Check the tail assumptions and remaining files. The [sparse-age calculation](docs/account-level-ldf.md#few-open-claims) keeps a later age's remaining development at that age. The youngest age keeps its direct estimate with a warning if support is low.

With the full development environment installed, `uv run python tools/check_portable.py` compares both implementations across the simulation scenarios at the original ages and at intermediate months. Run `uv run python tools/check_sparse_ages.py` for a separate simulation comparing the current calculator, the study's original pooling and the portfolio LDF on five- and ten-year histories.

## Industry LDFs but no triangles

Use these when you have loss and reported-count LDFs for each age but no portfolio triangles. Enter an outside average claim size if you have one. It is blended with the account's own severity.

The [PyPI package](https://pypi.org/project/account-level-ldf/) includes both calculators as of 0.2.0 (Python 3.10+). To open the LDF-only calculator in your browser, run

```sh
python -m pip install --upgrade account-level-ldf
python -m account_level_ldf
```

In Python, use `from account_level_ldf import ldf_only` and pass your accident years to `ldf_only.estimate`. See the [worked example](package/README.md#ldf-only-calculator). The standalone downloads are also available.

- [Download the LDF-only calculator](https://raw.githubusercontent.com/kai622-byte/account-level-ldf/main/downloads/ldf-only-calculator.html). Save the HTML file and open it in a browser. It works offline and opens with sample figures.
- [Download the Python function](https://raw.githubusercontent.com/kai622-byte/account-level-ldf/main/downloads/ldf_only.py). It is one file for Python 3.9+ with no third-party packages, and gives the same results.

This method does not use open counts and is separate from the estimator in the paper.

## Calculator

New users: follow [Getting started](docs/getting-started.md). From a terminal:

```bash
uv sync
uv run streamlit run src/ldf/features/calculator/app.py
```

## Development

Run `python tools/build_simulator.py` after changing the [simulator](simulator/), its sample data, the desktop calculation engine or the standalone LDF-only calculator. Commit both regenerated simulator downloads with the sources.

After editing the portable module, demo script, CSV examples or integration guide, run `python tools/build_download.py` to refresh the download before testing.

The PyPI build uses the portable module, both LDF-only downloads and the metadata in [package](package/README.md). `python tools/build_package.py` builds the distributions into `dist/pypi`, runs both examples on Python 3.10 and 3.15 and checks the installed HTML against the download. To release, raise the version in `package/pyproject.toml`, then run the **Publish to PyPI** workflow with **Upload to PyPI** ticked.

```bash
uv sync
uv run pytest
uv run ruff check .
uv run ruff format --check .
```

The simulation study:

```bash
uv run ldf-study pilot --books 100 --out results/pilot
uv run ldf-study run --runs all --books 1000 --out results/full
uv run ldf-study report --results results/full --pilot results/pilot \
    --out docs/research/simulation-findings.md --figures docs/research/figures
uv run ldf-study examples --out examples
```

`results/` is ignored by git; the findings regenerate from it.

The paper's tables and figures, and the paper itself (compiled with [tectonic](https://tectonic-typesetting.github.io)):

```bash
uv run ldf-paper figures --results results/full --out docs/paper
uv run ldf-paper drivers --results results/full --out docs/paper
uv run ldf-paper worked-account --examples examples --out docs/paper
uv run ldf-paper closed-form --results results/full --out docs/paper
uv run --locked python docs/research/replication/summarize.py
uv run --locked python docs/research/replication/audit.py
uv run --locked python docs/research/replication/paper_table.py
tectonic docs/paper/paper.tex
```

`drivers` splits each baseline account's departure from the portfolio factor by driver; it rebuilds the account rows from the study's seeds and stops unless they match the stored results. `worked-account` runs the calculator on the example portfolio. `uv run ldf-paper closed-form --results results/full --out docs/paper` checks the closed-form gain of the proof's steps 7 and 8 on simulated account-years and against the stored results.

The real portfolios (the PDFs are not in the repository; `data/filings/manifest.csv` gives each one's source and SHA-256):

```bash
uv run ldf-filings extract --manifest data/filings/manifest.csv --raw data/filings/raw \
    --out data/filings/extracted
uv run ldf-filings validate --data data/filings/extracted \
    --out docs/research/real-book/reconciliation.md
uv run ldf-filings stitch --data data/filings/extracted --out data/filings/stitched
uv run ldf-realbook calibration --data data/filings/extracted --results results/full --out docs
uv run ldf-realbook backtest --data data/filings/extracted --out docs
uv run ldf-realbook worked-account --data data/filings/extracted --out docs
```

The scenario fitted to the real portfolio, added after the study's protocol and outside its selection (the fit takes about half an hour):

```bash
uv run ldf-realbook fit-scenario --data data/filings/extracted \
    --out docs/research/real-book/fitted-scenario.json
uv run ldf-study run --runs R1 --books 1000 --out results/fitted
uv run ldf-realbook fitted-report --results results/fitted --study results/full \
    --data data/filings/extracted --out docs
```

## Lean check

`lean/` is a Lean 4 project (Lake, with Mathlib) that checks the count identities and the algebra of the [proof](docs/research/adjustment-proof.md). It needs [elan](https://github.com/leanprover/elan), which installs the Lean version pinned in `lean/lean-toolchain` on first use.

```bash
cd lean
lake exe cache get          # prebuilt Mathlib, about 9,000 files; skipping it compiles Mathlib from source
lake build                  # checks every theorem
lake env lean Axioms.lean   # prints the axioms each main theorem depends on
```

`lean/.lake/` (the downloaded dependencies and build output) is ignored by git.

## License

MIT, see [LICENSE](LICENSE), for the code and documents. The figures under `data/filings/` are reproduced from public statutory filings and are not covered by it. This is research code. Its results are not actuarial advice for any real portfolio.
