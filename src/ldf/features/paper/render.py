from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd


@dataclass(frozen=True)
class Column:
    key: str
    title: str
    digits: int | None = None
    scale: float = 1.0
    signed: bool = False
    group: str = ""
    error: str = ""


ESTIMATOR_LABELS = {"book-factor": "portfolio-factor"}


def estimator_label(name: str) -> str:
    return ESTIMATOR_LABELS.get(name, name)


def estimator_gloss(name: str) -> str:
    label = estimator_label(name)
    return f"`{label}`" if label == name else f"`{label}` (`{name}` in the code)"


def _number(value: float, column: Column) -> str:
    number = round(float(value) * column.scale, column.digits) + 0.0
    if not np.isfinite(number):
        return ""
    return f"{number:{'+' if column.signed else ''},.{column.digits}f}"


def _cell(row: pd.Series, column: Column) -> tuple[str, str]:
    if column.digits is None:
        return str(row[column.key]), ""
    value = _number(row[column.key], column)
    if not column.error or not value:
        return value, ""
    return value, _number(row[column.error], Column(column.error, "", column.digits, column.scale))


def markdown_table(frame: pd.DataFrame, columns: list[Column]) -> str:
    titles = [f"{c.group}: {c.title}" if c.group else c.title for c in columns]
    lines = ["| " + " | ".join(titles) + " |", "|" + "|".join("---" for _ in columns) + "|"]
    for _, row in frame.iterrows():
        cells = []
        for column in columns:
            value, error = _cell(row, column)
            cells.append(f"{value} ({error})" if error else value)
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines)


def _latex_text(text: str) -> str:
    return text.replace("%", r"\%").replace("&", r"\&")


def _latex_number(text: str) -> str:
    return "$" + text.replace(",", "{,}") + "$" if text else ""


def latex_table(frame: pd.DataFrame, columns: list[Column]) -> str:
    alignment = "".join("l" if c.digits is None else "r" for c in columns)
    lines = [rf"\begin{{tabular}}{{{alignment}}}", r"\toprule"]
    if any(c.group for c in columns):
        spans, rules, start = [], [], 0
        while start < len(columns):
            group = columns[start].group
            stop = start
            while stop < len(columns) and columns[stop].group == group:
                stop += 1
            width = stop - start
            if group:
                spans.append(rf"\multicolumn{{{width}}}{{c}}{{{_latex_text(group)}}}")
                rules.append(rf"\cmidrule(lr){{{start + 1}-{stop}}}")
            else:
                spans.extend([""] * width)
            start = stop
        lines.append(" & ".join(spans) + r" \\")
        lines.append("".join(rules))
    lines.append(" & ".join(_latex_text(c.title) for c in columns) + r" \\")
    lines.append(r"\midrule")
    for _, row in frame.iterrows():
        cells = []
        for column in columns:
            value, error = _cell(row, column)
            if column.digits is None:
                cells.append(_latex_text(value))
            elif error:
                cells.append(f"{_latex_number(value)} ({_latex_number(error)})")
            else:
                cells.append(_latex_number(value))
        lines.append(" & ".join(cells) + r" \\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    return "\n".join(lines) + "\n"


def write_tables(out: Path, name: str, frame: pd.DataFrame, columns: list[Column]) -> str:
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    (out / f"{name}.tex").write_text(latex_table(frame, columns))
    return markdown_table(frame, columns)
