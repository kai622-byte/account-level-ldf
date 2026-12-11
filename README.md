<img src="assets/icon.svg" width="64" height="64" alt="">

# LDf

Developing one account's losses with loss development factors taken from a much larger book, adjusted for the account's own open and closed claims.

- [Literature review](docs/research/literature-review.md): what published actuarial work says, and the gap.
- [Methodology](docs/research/methodology.md): the estimator, its assumptions and the proofs, with worked examples and the numerical checks.
- [Proof of the adjustment](docs/research/adjustment-proof.md): the finding proved step by step in one document, with the parts checked in Lean 4 and the parts that rest on paper proofs listed separately.
- [Simulation parameters](docs/research/simulation-parameters.md) and [findings](docs/research/simulation-findings.md): a claim-level simulation study, fixed in advance, that scores the adjustment against benchmarks and selects what the calculator applies.
- [Calculator guide](docs/calculator-guide.md): a local page that takes a book's incurred, open-count and reported-count triangles and one account's history, and returns ultimate loss and ultimate count by year.
- [Paper](docs/paper/paper.pdf): the project written up as a research paper ([source](docs/paper/paper.tex)), with its generated tables in [docs/paper/tables](docs/paper/tables).

The repository holds simulated data only.

## Calculator

```bash
uv sync
uv run streamlit run src/ldf/features/calculator/app.py
```

## Development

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
tectonic docs/paper/paper.tex
```

`drivers` splits each baseline account's departure from the book factor by driver; it rebuilds the account rows from the study's seeds and stops unless they match the stored results. `worked-account` runs the calculator on the example book.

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

MIT, see [LICENSE](LICENSE). This is research code. Its results come from simulated data and are not actuarial advice for any real book.
