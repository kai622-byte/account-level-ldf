import json
from pathlib import Path

import numpy as np
import pandas as pd

from ldf.features.development import calibrate
from ldf.features.filings import pool_members, read_extracted, read_manifest
from ldf.features.paper import Column, write_tables
from ldf.features.realbook.books import BASIS, CARRIERS, NAMES, PRIMARY, Fitted, fit, load
from ldf.features.realbook.figures import open_share_figure, patterns_figure
from ldf.features.realbook.tails import DECAY, DOUBLE, NONE, TAIL_RULES

BASELINE_RUN = "S0"
COMPARED_AGES = (12, 24, 36, 48, 60)
SENSITIVITY_AGES = (12, 36, 60, 120)
SPLITS = ((0.0, 1.0), (0.0, 1.5), (0.0, 2.0), (0.05, 1.0), (0.1, 1.0))
REFERENCE_YEAR = 2016
SHARE_AGE = 36
RULE_NAMES = {NONE: "No tail", DECAY: "Decay", DOUBLE: "Twice the decay excess"}


def by_age(fitted: Fitted) -> pd.DataFrame:
    cal = fitted.calibration
    dev = cal.development
    return pd.DataFrame(
        {
            "age": [str(a) for a in cal.ages],
            "reported_share": dev.reported_share,
            "open_share": cal.open_share,
            "age_to_age": np.append(dev.age_to_age, fitted.tail_incurred.factor),
            "factor": dev.to_ultimate,
            "open_development": cal.open_development,
            "support": cal.support,
        }
    )


def by_year(fitted: Fitted) -> pd.DataFrame:
    cal = fitted.calibration
    dev = cal.development
    return pd.DataFrame(
        {
            "year": [str(y) for y in cal.origins],
            "age": [str(cal.ages[k]) for k in dev.latest_age_index],
            "ultimate": dev.ultimate_loss,
            "count": dev.ultimate_count,
            "severity": dev.severity,
        }
    )


def tail_sensitivity(real) -> pd.DataFrame:
    rows = []
    for rule in TAIL_RULES:
        fitted = fit(real, rule)
        cal = fitted.calibration
        row = {
            "rule": RULE_NAMES[rule],
            "tail_incurred": fitted.tail_incurred.factor,
            "tail_count": fitted.tail_count.factor,
        }
        for age in SENSITIVITY_AGES:
            k = int(np.searchsorted(cal.ages, age))
            row[f"share_{age}"] = cal.development.reported_share[k]
            row[f"factor_{age}"] = cal.development.to_ultimate[k]
            row[f"d_{age}"] = cal.open_development[k]
        rows.append(row)
    return pd.DataFrame(rows)


def split_sensitivity(real) -> pd.DataFrame:
    base = fit(real)
    cal = base.calibration
    share, opened = cal.development.reported_share, cal.open_share
    rows = []
    for closed, late in SPLITS:
        other = calibrate(
            real.book,
            tail_incurred=base.tail_incurred.factor,
            tail_count=base.tail_count.factor,
            closed_load=closed,
            late_relativity=late,
        )
        shift = -closed * (1 - opened) / opened - (late - 1) * (1 - share) / (share * opened)
        row = {"closed": closed, "late": late}
        for age in COMPARED_AGES:
            k = int(np.searchsorted(cal.ages, age))
            row[f"d_{age}"] = other.open_development[k]
            row[f"limit_{age}"] = cal.open_development[k] + shift[k]
        rows.append(row)
    return pd.DataFrame(rows)


def baseline_parameters(results: Path) -> pd.DataFrame:
    manifest = json.loads((Path(results) / BASELINE_RUN / "manifest.json").read_text())
    parameters = manifest["claim_parameters"]
    return pd.DataFrame(
        {
            "age": parameters["ages"],
            "reported_share": parameters["reported_share"],
            "open_share": parameters["open_share"],
            "factor": parameters["incurred_factor"],
            "open_development": parameters["open_development"],
        }
    )


def against_baseline(fitted: dict[str, Fitted], results: Path) -> pd.DataFrame:
    baseline = baseline_parameters(results).set_index("age")
    rows = []
    for measure, label in (
        ("reported_share", "Share of ultimate counts reported, F"),
        ("open_share", "Open share of reported counts"),
        ("factor", "Case-incurred factor to ultimate, f"),
        ("open_development", "Development per open claim, d"),
    ):
        sources = [(NAMES[c], by_age(fitted[c]).set_index("age")[measure]) for c in CARRIERS]
        sources.append(("Simulated baseline S0", baseline[measure].rename(index=str)))
        for name, series in sources:
            row = {"measure": label, "book": name}
            row |= {f"age_{age}": float(series[str(age)]) for age in COMPARED_AGES}
            rows.append(row)
    return pd.DataFrame(rows)


def open_share_by_year(fitted: dict[str, Fitted], age: int = SHARE_AGE) -> pd.DataFrame:
    columns = {}
    for carrier in CARRIERS:
        real = fitted[carrier].real
        k = int(np.searchsorted(real.ages, age))
        share = real.measures["outstanding"][:, k] / real.measures["reported"][:, k]
        columns[carrier] = pd.Series(share, index=real.origins).dropna()
    table = pd.DataFrame(columns)
    table.insert(0, "year", [str(y) for y in table.index])
    return table.reset_index(drop=True)


def reference_year(fitted: dict[str, Fitted], year: int = REFERENCE_YEAR) -> pd.DataFrame:
    rows = []
    for carrier in CARRIERS:
        real = fitted[carrier].real
        i = int(np.searchsorted(real.origins, year))
        reported = real.measures["reported"][i]
        outstanding = real.measures["outstanding"][i]
        last = int(np.flatnonzero(~np.isnan(reported))[-1])
        k36 = int(np.searchsorted(real.ages, SHARE_AGE))
        rows.append(
            {
                "book": NAMES[carrier],
                "reported_12": reported[0],
                "reported_latest": reported[last],
                "latest_age": str(real.ages[last]),
                "share_12": reported[0] / reported[last],
                "open_12": outstanding[0],
                "open_share_12": outstanding[0] / reported[0],
                "open_share_36": outstanding[k36] / reported[k36],
            }
        )
    return pd.DataFrame(rows)


POOL_ORDER = ("travelers", "st_paul", "travelers_casualty_surety", "standard_fire")
POOL_SHORT = {
    "travelers": "TIC",
    "st_paul": "SPFM",
    "travelers_casualty_surety": "TCSC",
    "standard_fire": "SFIC",
}


def pool_table(data: Path) -> pd.DataFrame:
    manifest = read_manifest(Path(data).parent / "manifest.csv")
    members = pool_members(read_extracted(data), manifest)
    members = members[members["carrier"].isin(POOL_ORDER)]
    lead = POOL_ORDER[0]
    wide = {
        measure: members.pivot(index="accident_year", columns="carrier", values=f"pool_{measure}")
        for measure in ("incurred_net", "reported", "outstanding")
    }
    table = pd.DataFrame({"year": wide["incurred_net"].index})
    table["incurred"] = wide["incurred_net"][lead].to_numpy()
    for carrier in POOL_ORDER[1:]:
        ratio = wide["incurred_net"][carrier] / wide["incurred_net"][lead]
        table[f"ratio_{carrier}"] = ratio.to_numpy()
    for measure in ("reported", "outstanding"):
        for carrier in POOL_ORDER:
            table[f"{measure}_{carrier}"] = wide[measure][carrier].to_numpy()
    return table


def pool_columns() -> list[Column]:
    lead = POOL_SHORT[POOL_ORDER[0]]
    return [
        Column("year", "Year"),
        Column("incurred", lead, 0, group="Incurred over pool share"),
        *[
            Column(f"ratio_{c}", f"{POOL_SHORT[c]} / {lead}", 4, group="Incurred over pool share")
            for c in POOL_ORDER[1:]
        ],
        *[
            Column(f"reported_{c}", POOL_SHORT[c], 0, group="Reported count over pool share")
            for c in POOL_ORDER
        ],
        *[
            Column(f"outstanding_{c}", POOL_SHORT[c], 0, group="Open count over pool share")
            for c in POOL_ORDER
        ],
    ]


AGE_COLUMNS = [
    Column("age", "Age"),
    Column("reported_share", "Reported, F", 3),
    Column("open_share", "Open share", 3),
    Column("age_to_age", "Next factor", 4),
    Column("factor", "To ultimate, f", 3),
    Column("open_development", "Per open claim, d", 3),
    Column("support", "Open claims", 0),
]
YEAR_COLUMNS = [
    Column("year", "Accident year"),
    Column("age", "Latest age"),
    Column("ultimate", "Chain-ladder ultimate", 0),
    Column("count", "Ultimate count", 0),
    Column("severity", "Loss per count", 1),
]
TAIL_COLUMNS = [
    Column("rule", "Tail rule"),
    Column("tail_incurred", "Incurred", 4, group="Tail factor"),
    Column("tail_count", "Count", 4, group="Tail factor"),
    *[Column(f"share_{a}", str(a), 3, group="Reported, F") for a in (12, 60, 120)],
    *[Column(f"factor_{a}", str(a), 3, group="To ultimate, f") for a in (12, 60)],
    *[Column(f"d_{a}", str(a), 2, group="Per open claim, d") for a in SENSITIVITY_AGES],
]
SPLIT_COLUMNS = [
    Column("closed", "c", 2),
    Column("late", "r", 1),
    *[Column(f"d_{a}", str(a), 2, group="Calibrated d") for a in COMPARED_AGES],
    *[Column(f"limit_{a}", str(a), 2, group="Base d shifted as P9 states") for a in COMPARED_AGES],
]
BASELINE_COLUMNS = [
    Column("measure", "Quantity"),
    Column("book", "Portfolio"),
    *[Column(f"age_{a}", str(a), 3) for a in COMPARED_AGES],
]
REFERENCE_COLUMNS = [
    Column("book", "Portfolio"),
    Column("reported_12", "At 12 months", 0, group="Reported count"),
    Column("reported_latest", "Latest", 0, group="Reported count"),
    Column("latest_age", "Latest age"),
    Column("share_12", "12 months over latest, %", 1, 100),
    Column("open_12", "Open at 12", 0),
    Column("open_share_12", "At 12", 1, 100, group="Open share, %"),
    Column("open_share_36", "At 36", 1, 100, group="Open share, %"),
]


def share_columns() -> list[Column]:
    return [
        Column("year", "Accident year"),
        *[Column(c, NAMES[c], 1, 100) for c in CARRIERS],
    ]


def write_calibration(data: Path, results: Path, out: Path) -> dict:
    out = Path(out)
    tables = out / "paper" / "tables"
    books = load(data)
    fitted = {carrier: fit(real) for carrier, real in books.items()}
    ages = {c: by_age(f) for c, f in fitted.items()}
    years = {c: by_year(f) for c, f in fitted.items()}
    tails = {c: tail_sensitivity(books[c]) for c in CARRIERS}
    splits = split_sensitivity(books[PRIMARY])
    compared = against_baseline(fitted, results)
    shares = open_share_by_year(fitted)
    reference = reference_year(fitted)
    pool = pool_table(data)
    sections = {
        "pool": write_tables(tables, "real-pool-members", pool, pool_columns()),
        "compared": write_tables(tables, "real-against-baseline", compared, BASELINE_COLUMNS),
        "shares": write_tables(tables, "real-open-share-by-year", shares, share_columns()),
        "reference": write_tables(tables, "real-reference-year", reference, REFERENCE_COLUMNS),
        "splits": write_tables(tables, "real-split-sensitivity", splits, SPLIT_COLUMNS),
    }
    for carrier in CARRIERS:
        sections[f"age_{carrier}"] = write_tables(
            tables, f"real-calibration-{carrier}", ages[carrier], AGE_COLUMNS
        )
        sections[f"year_{carrier}"] = write_tables(
            tables, f"real-severity-{carrier}", years[carrier], YEAR_COLUMNS
        )
        sections[f"tail_{carrier}"] = write_tables(
            tables, f"real-tail-sensitivity-{carrier}", tails[carrier], TAIL_COLUMNS
        )
    text = [
        "# Calibration on real portfolios",
        "",
        "Generated by `uv run ldf-realbook calibration`. The triangles are in "
        "`data/filings/stitched/`; `docs/research/real-book/reconciliation.md` checks them "
        "against the statements.",
        "",
        "**Basis.** " + BASIS,
        "",
        "**What this can show.** Each portfolio is one portfolio with no accounts in it. It gives "
        "the portfolio-level quantities of the method on real data: the reporting pattern, the "
        "open share, the case-incurred factors and the development per open claim that the column "
        "balance implies. It cannot test whether the adjustment beats the portfolio factor for an "
        "account.",
        "",
        "**Tail.** Reported counts and case-incurred are still rising at 120 months, so a "
        "tail is an assumption. The base rule fits a geometric decay to the excess over one "
        f"of the last four age-to-age factors and extends it without limit ({RULE_NAMES[DECAY]}); "
        "if the four are not all above one or do not decay, the last factor is used once. "
        "The sensitivities are no tail and twice the decay rule's excess. The late-report "
        "relativity r is 1 and the closed-claim load c is 0 unless a table says otherwise.",
        "",
    ]
    for carrier in CARRIERS:
        f = fitted[carrier]
        real = f.real
        statements = ", ".join(str(y) for y in real.statements)
        text += [
            f"## {NAMES[carrier]}",
            "",
            f"Statements {statements}; accident years {real.origins[0]} to {real.origins[-1]}. "
            f"Decay tail: incurred {f.tail_incurred.factor:.4f}, count "
            f"{f.tail_count.factor:.4f}"
            + (" (count tail: the last factor once)." if f.tail_count.fallback else ".")
            + (" (incurred tail: the last factor once)." if f.tail_incurred.fallback else ""),
            "",
            sections[f"age_{carrier}"],
            "",
            "The 'next factor' column is the incurred age-to-age factor from that age, and "
            "at 120 months the tail. Loss per count below is the chain-ladder ultimate net "
            "loss in thousands over the ultimate count; it is the method's unit of account, "
            "not a severity (see the basis).",
            "",
            sections[f"year_{carrier}"],
            "",
            "Sensitivity to the tail:",
            "",
            sections[f"tail_{carrier}"],
            "",
        ]
    text += [
        "## Members of one pool",
        "",
        "Four members of the TRV Reinsurance Pool, 2025 statements, latest year-end: net "
        "incurred (Part 2H) and counts (Part 5H) divided by each member's pool percentage "
        "(TIC, The Travelers Indemnity Company, 25.20%; SPFM, St. Paul Fire and Marine "
        "Insurance Company, 24.79%; TCSC, Travelers Casualty and Surety Company, 20.36%; "
        "SFIC, The Standard Fire Insurance Company, 4.84%). Members that report their share "
        "of one pool give the same quotient. The incurred quotients agree; the count "
        "quotients do not.",
        "",
        sections["pool"],
        "",
        "## Sensitivity to the late-report relativity and the closed-claim load",
        "",
        f"{NAMES[PRIMARY]}, decay tail. The left block recalibrates d at the stated c and r. "
        "The right block shifts the base d (c = 0, r = 1) by the limit of the methodology "
        "note's P9, - c (1 - o) / o - (r - 1) (1 - F) / (F o), with the portfolio's own F and open "
        "share o. The triangles cannot tell these rows apart (P8): every row reproduces the "
        "same column totals.",
        "",
        sections["splits"],
        "",
        "## Against the simulated baseline",
        "",
        "S0 values are the claim-level values of the study's calibration portfolio "
        "(`results/full/S0/manifest.json`). Real values use the decay tail.",
        "",
        sections["compared"],
        "",
        f"## Accident year {REFERENCE_YEAR}",
        "",
        sections["reference"],
        "",
        f"## Open share at {SHARE_AGE} months by accident year",
        "",
        "Percent of reported claims open.",
        "",
        sections["shares"],
        "",
    ]
    figures = out / "paper" / "figures"
    patterns_figure(fitted, baseline_parameters(results), figures / "real-patterns.pdf")
    open_share_figure(shares, SHARE_AGE, figures / "real-open-share.pdf")
    path = out / "research" / "real-book" / "calibration.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(text))
    return {
        "path": str(path),
        "fitted": fitted,
        "compared": compared,
        "shares": shares,
        "reference": reference,
        "pool": pool,
        "splits": splits,
        "tails": tails,
    }
