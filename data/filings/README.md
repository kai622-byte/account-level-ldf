# Schedule P data from public statutory statements

This directory holds triangles reproduced from statutory annual statements that the companies post on their investor sites. They are the only real data in the repository; everything under `examples/` and `results/` is simulated.

**Not covered by the repository's MIT license.** The files under `extracted/` and `stitched/` reproduce figures from public statutory filings of the companies named in `manifest.csv`. The repository's license covers the code that reads them, not the figures. The statements carry no reuse terms that were found; cite the statement, not this repository, when using the figures.

## What is here

| Path | Content | Tracked |
|---|---|---|
| `manifest.csv` | One row per statement: entity, NAIC company code, pool and pool percentage, statement year, source URL, SHA-256 of the PDF, and the PDF page of each Schedule P part | yes |
| `tabular_discount.csv` | Tabular discount on other liability, occurrence, from note 32 of each statement, with its page | yes |
| `raw/` | The PDFs, at the paths the manifest gives | no (git-ignored) |
| `extracted/schedule_p_triangles.csv` | Parts 2H, 3H, 4H and 5H (sections 1A, 2A, 3A), one row per cell, every statement, Prior row included | yes |
| `extracted/schedule_p_columns.csv` | Part 1H, all 36 columns, and columns 11 and 12 of Parts 2H and 3H | yes |
| `stitched/` | Portfolio triangles by carrier and year-end in the calculator's layout, Prior row dropped | yes |

`stitched/<carrier>_<year>_incurred.csv` is case-incurred, Part 2H less Part 4H. `..._open_counts.csv` is Part 5H section 2A and `..._reported_counts.csv` section 3A. A `<year>` earlier than the latest is the triangle of that one statement, used for the backtest.

## Basis

- **Line.** Schedule P line H, section 1: other liability, occurrence.
- **Amounts.** Thousands of dollars, as printed. Losses and defense and cost containment expenses, net of reinsurance, at the entity's share of its intercompany pool: 25.20% for The Travelers Indemnity Company and 24.79% for St. Paul Fire and Marine Insurance Company (TRV Reinsurance Pool), 41.50% for Hartford Fire Insurance Company. Parts 2H and 4H are gross of tabular discount; Part 1H is net of it.
- **Counts.** Direct and assumed, per claim (Schedule P interrogatory 6 of every statement used).
- **Counts are not on the basis of the amounts.** Four members of the TRV Reinsurance Pool report losses in proportion to their pool percentages, and claim counts that are not: divided by the pool percentage, the 2025 reported count of accident year 2016 is 29,925 for The Travelers Indemnity Company against 19,556, 19,774 and 17,851 for three other members (`docs/research/real-book/reconciliation.md`). Net loss per reported count is therefore not a severity, and it is not a measure of case reserve adequacy.
- **Prior row.** Each statement has a Prior row for accident years older than its ten. It is kept in `extracted/` and dropped from `stitched/`.

## Regenerating

Download each PDF from its `source_url` to `raw/<file>`, then:

```bash
uv run ldf-filings extract --manifest data/filings/manifest.csv --raw data/filings/raw \
    --out data/filings/extracted
uv run ldf-filings validate --data data/filings/extracted \
    --out docs/research/real-book/reconciliation.md
uv run ldf-filings stitch --data data/filings/extracted --out data/filings/stitched
```

`extract` stops if a PDF's SHA-256 differs from the manifest. `validate` prints the reconciliation table and stops on any failed check. The PDFs are read as text only; nothing in them is executed, and `raw/` holds no code.

Two notes could not be read as text (the 2022 statements of both Travelers pool members have a font encoding that does not extract); their tabular discount was read from a rendered image of the page named in `tabular_discount.csv`.
