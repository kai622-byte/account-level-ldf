import re
from dataclasses import dataclass

import numpy as np
import pandas as pd

LINE_OF_BUSINESS = "OTHER LIABILITY - OCCURRENCE"
PRIOR = "Prior"
TOTALS = "Totals"
_ROW = re.compile(r"^\s*(\d{1,2})\.\s+(Prior|Totals|\d{4})(.*)$")
_TOKEN = re.compile(r"XXX|\(?\d[\d,]*(?:\.\d+)?\)?")
_YEAR = re.compile(r"^(?:19|20)\d{2}$")
_STATEMENT = re.compile(r"ANNUAL STATEMENT FOR THE YEAR (\d{4}) OF THE (.+?)\s*$")

PART1_BLOCKS = (
    tuple(range(1, 13)),
    tuple(range(13, 26)),
    tuple(range(26, 37)),
)
PART1_LABELS = {
    1: "premiums earned, direct and assumed",
    2: "premiums earned, ceded",
    3: "premiums earned, net",
    4: "loss payments, direct and assumed",
    5: "loss payments, ceded",
    6: "defense and cost containment payments, direct and assumed",
    7: "defense and cost containment payments, ceded",
    8: "adjusting and other payments, direct and assumed",
    9: "adjusting and other payments, ceded",
    10: "salvage and subrogation received",
    11: "total net paid",
    12: "number of claims reported, direct and assumed",
    13: "case basis losses unpaid, direct and assumed",
    14: "case basis losses unpaid, ceded",
    15: "bulk and IBNR losses unpaid, direct and assumed",
    16: "bulk and IBNR losses unpaid, ceded",
    17: "case basis defense and cost containment unpaid, direct and assumed",
    18: "case basis defense and cost containment unpaid, ceded",
    19: "bulk and IBNR defense and cost containment unpaid, direct and assumed",
    20: "bulk and IBNR defense and cost containment unpaid, ceded",
    21: "adjusting and other unpaid, direct and assumed",
    22: "adjusting and other unpaid, ceded",
    23: "salvage and subrogation anticipated",
    24: "total net losses and expenses unpaid",
    25: "number of claims outstanding, direct and assumed",
    26: "total losses and loss expenses incurred, direct and assumed",
    27: "total losses and loss expenses incurred, ceded",
    28: "total losses and loss expenses incurred, net",
    29: "loss and loss expense percentage, direct and assumed",
    30: "loss and loss expense percentage, ceded",
    31: "loss and loss expense percentage, net",
    32: "nontabular discount, loss",
    33: "nontabular discount, loss expense",
    34: "intercompany pooling participation percentage",
    35: "net balance sheet reserves after discount, losses unpaid",
    36: "net balance sheet reserves after discount, loss expenses unpaid",
}
TRIANGLE_PARTS = {
    "2H": ("incurred_net", 2),
    "3H": ("paid_net", 2),
    "4H": ("bulk_ibnr_net", 0),
}
PART3_EXTRA = {11: "closed_with_payment", 12: "closed_without_payment"}
PART2_EXTRA = {11: "one_year_development", 12: "two_year_development"}
PART5_SECTIONS = {
    "SECTION 1A": "closed_with_payment",
    "SECTION 2A": "outstanding",
    "SECTION 3A": "reported",
}


class ParseError(ValueError):
    pass


@dataclass(frozen=True)
class Block:
    labels: tuple[str, ...]
    values: np.ndarray


def number(token: str) -> float:
    if token == "XXX":
        return np.nan
    negative = token.startswith("(")
    value = float(token.strip("()").replace(",", ""))
    return -value if negative else value


def statement_header(text: str) -> tuple[int, str]:
    for line in text.splitlines()[:3]:
        match = _STATEMENT.search(line)
        if match:
            return int(match.group(1)), match.group(2).strip()
    raise ParseError("the page does not start with an annual statement header")


def blocks(lines: list[str]) -> list[Block]:
    found: list[Block] = []
    labels: list[str] = []
    rows: list[list[float]] = []
    previous = 0

    def close() -> None:
        if not rows:
            return
        width = max(len(r) for r in rows)
        table = np.full((len(rows), width), np.nan)
        for i, row in enumerate(rows):
            table[i, : len(row)] = row
        found.append(Block(tuple(labels), table))

    for line in lines:
        match = _ROW.match(line)
        if not match:
            continue
        index = int(match.group(1))
        if index <= previous:
            close()
            labels, rows = [], []
        previous = index
        labels.append(match.group(2))
        rows.append([number(t) for t in _TOKEN.findall(match.group(3))])
    close()
    return found


def _after(lines: list[str], title: str) -> list[str]:
    for i, line in enumerate(lines):
        if line.strip().upper().startswith(title.upper()):
            return lines[i + 1 :]
    raise ParseError(f"no line starts with {title!r}")


def _header_years(lines: list[str]) -> list[int]:
    years = []
    for line in lines:
        if _ROW.match(line):
            break
        token = line.strip()
        if _YEAR.match(token):
            years.append(int(token))
    return years


def _accident_rows(block: Block, statement_year: int, n_years: int) -> np.ndarray:
    expected = [PRIOR] + [str(statement_year - n_years + 1 + k) for k in range(n_years)]
    labels = [label for label in block.labels if label != TOTALS]
    if labels != expected:
        raise ParseError(f"rows are {labels}, expected {expected}")
    return block.values[: len(expected)]


def _check_header(lines: list[str], statement_year: int, n_years: int, what: str) -> None:
    years = _header_years(lines)
    expected = [statement_year - n_years + 1 + k for k in range(n_years)]
    if years[:n_years] != expected:
        raise ParseError(f"{what}: column years are {years[:n_years]}, expected {expected}")


def _triangle_frame(values, statement_year, n_years, part, measure) -> pd.DataFrame:
    first = statement_year - n_years + 1
    records = []
    for i in range(values.shape[0]):
        accident = PRIOR if i == 0 else str(first + i - 1)
        for k in range(n_years):
            value = values[i, k]
            below = i > 0 and k < i - 1
            if below != np.isnan(value):
                raise ParseError(
                    f"part {part} {measure}: accident year {accident}, valuation year "
                    f"{first + k} is {'filled' if below else 'blank'}"
                )
            if below:
                continue
            records.append(
                {
                    "part": part,
                    "measure": measure,
                    "accident_year": accident,
                    "valuation_year": first + k,
                    "value": value,
                }
            )
    return pd.DataFrame(records)


def parse_part1(text: str, statement_year: int, n_years: int = 10) -> pd.DataFrame:
    lines = text.splitlines()
    title = f"SCHEDULE P - PART 1H - SECTION 1 - {LINE_OF_BUSINESS}"
    found = blocks(_after(lines, title))
    if len(found) != len(PART1_BLOCKS):
        raise ParseError(f"part 1H has {len(found)} row blocks, expected {len(PART1_BLOCKS)}")
    first = statement_year - n_years + 1
    records = []
    for block, columns in zip(found, PART1_BLOCKS, strict=True):
        values = _accident_rows(block, statement_year, n_years)
        if values.shape[1] != len(columns):
            raise ParseError(
                f"part 1H columns {columns[0]} to {columns[-1]} have {values.shape[1]} values"
            )
        for i in range(values.shape[0]):
            accident = PRIOR if i == 0 else str(first + i - 1)
            for column, value in zip(columns, values[i], strict=True):
                records.append(
                    {
                        "part": "1H",
                        "accident_year": accident,
                        "column": column,
                        "label": PART1_LABELS[column],
                        "value": value,
                    }
                )
    return pd.DataFrame(records)


def parse_triangle_part(
    text: str, part: str, statement_year: int, n_years: int = 10
) -> tuple[pd.DataFrame, pd.DataFrame]:
    measure, extra = TRIANGLE_PARTS[part]
    lines = text.splitlines()
    _check_header(lines[1:], statement_year, n_years, f"part {part}")
    title = f"SCHEDULE P - PART {part} - SECTION 1 - {LINE_OF_BUSINESS}"
    found = blocks(_after(lines, title))
    if not found:
        raise ParseError(f"part {part} has no rows")
    values = _accident_rows(found[0], statement_year, n_years)
    if values.shape[1] != n_years + extra:
        raise ParseError(f"part {part} rows have {values.shape[1]} values")
    triangle = _triangle_frame(values[:, :n_years], statement_year, n_years, part, measure)
    names = {"2H": PART2_EXTRA, "3H": PART3_EXTRA}.get(part, {})
    first = statement_year - n_years + 1
    records = [
        {
            "part": part,
            "accident_year": PRIOR if i == 0 else str(first + i - 1),
            "column": column,
            "label": name,
            "value": values[i, n_years + column - 11],
        }
        for i in range(values.shape[0])
        for column, name in names.items()
    ]
    return triangle, pd.DataFrame(records)


def parse_part5(text: str, statement_year: int, n_years: int = 10) -> pd.DataFrame:
    lines = text.splitlines()
    title = f"SCHEDULE P - PART 5H - {LINE_OF_BUSINESS}"
    if not any(line.strip().upper().startswith(title) for line in lines[:4]):
        raise ParseError(f"the page is not {title}")
    frames = []
    for section, measure in PART5_SECTIONS.items():
        rest = _after(lines, section)
        _check_header(rest, statement_year, n_years, f"part 5H {section}")
        found = blocks(rest)
        if not found:
            raise ParseError(f"part 5H {section} has no rows")
        values = _accident_rows(found[0], statement_year, n_years)
        if values.shape[1] != n_years:
            raise ParseError(f"part 5H {section} rows have {values.shape[1]} values")
        frames.append(_triangle_frame(values, statement_year, n_years, "5H", measure))
    return pd.concat(frames, ignore_index=True)
