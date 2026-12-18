import pandas as pd
from pandas.io.formats.style import Styler

WHOLE = 0
FACTOR = 4
COUNT = 1

DECIMALS = {
    "age-to-ultimate factor": FACTOR,
    "loss link to age": FACTOR,
    "loss link after age": FACTOR,
    "count link to age": FACTOR,
    "count link after age": FACTOR,
    "share of counts reported F": FACTOR,
    "portfolio open share": FACTOR,
    "development per open claim d": FACTOR,
    "rate on positive incurred": FACTOR,
    "portfolio open claims": WHOLE,
    "pooled open claims": WHOLE,
    "column residual": WHOLE,
    "severity S": WHOLE,
    "chain-ladder ultimate": WHOLE,
    "difference on the latest diagonal": WHOLE,
    "reported incurred": WHOLE,
    "case reserve": 2,
    "base ultimate loss": 2,
    "reserve adjustment": 2,
    "reserve impact": 2,
    "reported count": WHOLE,
    "open count": WHOLE,
    "exposure": WHOLE,
    "ultimate loss": WHOLE,
    "ultimate count": COUNT,
    "loss factor": FACTOR,
    "portfolio loss factor": FACTOR,
    "count factor": FACTOR,
    "portfolio count factor": FACTOR,
    "reported": WHOLE,
    "development on open claims": WHOLE,
    "development on positive incurred": WHOLE,
    "development on closed claims": WHOLE,
    "not-yet-reported claims": WHOLE,
    "not-yet-reported count": COUNT,
    "portfolio-factor ultimate loss": WHOLE,
}


def _formatter(decimals: int):
    def format_value(value) -> str:
        if pd.isna(value):
            return ""
        if round(float(value), decimals) == 0:
            value = 0.0
        return f"{value:,.{decimals}f}"

    return format_value


def styled(frame: pd.DataFrame) -> Styler:
    formats = {
        column: _formatter(DECIMALS[column]) for column in frame.columns if column in DECIMALS
    }
    return frame.style.format(formats)
