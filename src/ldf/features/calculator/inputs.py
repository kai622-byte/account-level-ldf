import numpy as np
import pandas as pd

from ldf.features.development import BookInputError, validate_book
from ldf.shared import AccountRows, BookTriangles, Triangle

MAX_ACCOUNT_ROWS = 10
TRIANGLE_SHEETS = {
    "incurred": ("incurred", "reported incurred", "book_incurred"),
    "open_counts": ("open_counts", "open counts", "open", "book_open_counts"),
    "reported_counts": ("reported_counts", "reported counts", "reported", "book_reported_counts"),
}
EXPOSURE_SHEETS = ("exposure", "book_exposure")
ACCOUNT_COLUMNS = {
    "origin": ("accident_year", "accident year", "year", "origin"),
    "age": ("age", "age_months", "age in months"),
    "incurred": ("reported_incurred", "incurred", "reported incurred"),
    "reported": ("reported_count", "reported", "reported count"),
    "open": ("open_count", "open", "open count"),
    "exposure": ("exposure",),
    "case_reserve": ("case_reserve", "case reserve"),
}


class InputError(ValueError):
    pass


def _number(label, what: str) -> float:
    try:
        return float(label)
    except TypeError, ValueError:
        raise InputError(f"{what} label {label!r} is not a number") from None


def triangle_from_frame(frame: pd.DataFrame, name: str) -> Triangle:
    frame = frame.dropna(how="all").dropna(axis=1, how="all")
    origins = np.array([int(_number(v, f"{name} accident year")) for v in frame.iloc[:, 0]])
    ages = np.array([int(_number(c, f"{name} age")) for c in frame.columns[1:]])
    try:
        values = frame.iloc[:, 1:].apply(pd.to_numeric, errors="raise").to_numpy(dtype=float)
    except (TypeError, ValueError) as error:
        raise InputError(f"{name} holds a value that is not a number: {error}") from None
    return Triangle(origins, ages, values)


def exposure_from_frame(frame: pd.DataFrame, origins: np.ndarray) -> np.ndarray:
    frame = frame.dropna(how="all")
    years = [int(_number(v, "exposure accident year")) for v in frame.iloc[:, 0]]
    values = pd.to_numeric(frame.iloc[:, 1], errors="coerce").to_numpy(dtype=float)
    by_year = dict(zip(years, values, strict=True))
    missing = [int(o) for o in origins if int(o) not in by_year]
    if missing:
        raise InputError(f"portfolio exposure has no value for accident year {missing[0]}")
    return np.array([by_year[int(o)] for o in origins])


def _book(frames: dict[str, pd.DataFrame], exposure: pd.DataFrame | None) -> BookTriangles:
    triangles = {
        key: triangle_from_frame(frames[key], key.replace("_", " ")) for key in TRIANGLE_SHEETS
    }
    book = BookTriangles(**triangles)
    if exposure is not None:
        book = BookTriangles(**triangles, exposure=exposure_from_frame(exposure, book.origins))
    try:
        validate_book(book)
    except BookInputError as error:
        raise InputError(str(error)) from None
    return book


def read_book_csv(incurred, open_counts, reported_counts, exposure=None) -> BookTriangles:
    frames = {
        "incurred": pd.read_csv(incurred),
        "open_counts": pd.read_csv(open_counts),
        "reported_counts": pd.read_csv(reported_counts),
    }
    return _book(frames, None if exposure is None else pd.read_csv(exposure))


def read_book_workbook(source) -> BookTriangles:
    sheets = pd.read_excel(source, sheet_name=None)
    lowered = {name.strip().lower(): frame for name, frame in sheets.items()}
    frames = {}
    for key, aliases in TRIANGLE_SHEETS.items():
        found = next((lowered[a] for a in aliases if a in lowered), None)
        if found is None:
            raise InputError(f"the workbook has no sheet named {aliases[0]!r}")
        frames[key] = found
    exposure = next((lowered[a] for a in EXPOSURE_SHEETS if a in lowered), None)
    return _book(frames, exposure)


def account_from_frame(frame: pd.DataFrame) -> AccountRows:
    frame = frame.dropna(how="all")
    columns = {c.strip().lower(): c for c in frame.columns}
    picked = {}
    for key, aliases in ACCOUNT_COLUMNS.items():
        found = next((columns[a] for a in aliases if a in columns), None)
        if found is None and key not in {"exposure", "case_reserve"}:
            raise InputError(f"the account rows have no {aliases[0]!r} column")
        picked[key] = found
    n_rows = len(frame)
    if not 1 <= n_rows <= MAX_ACCOUNT_ROWS:
        raise InputError(f"the account needs one to {MAX_ACCOUNT_ROWS} rows; {n_rows} were given")
    values = {}
    for key, column in picked.items():
        if column is None:
            continue
        if key == "case_reserve":
            # Leave unknown balances distinct from a known zero reserve.
            text = frame[column].astype("string").str.strip()
            blank = text.isna() | text.eq("")
            amounts = pd.to_numeric(text, errors="coerce").to_numpy(dtype=float)
            invalid = ~blank & ~np.isfinite(amounts)
            if invalid.any():
                row = int(np.flatnonzero(invalid)[0]) + 1
                raise InputError(f"account row {row} needs a finite number in {column!r}")
            values[key] = np.where(blank, None, amounts)
            continue
        series = pd.to_numeric(frame[column], errors="coerce")
        if series.isna().any():
            if key == "exposure" and series.isna().all():
                continue
            row = int(np.flatnonzero(series.isna().to_numpy())[0]) + 1
            raise InputError(f"account row {row} has a blank or non-numeric {column!r}")
        values[key] = series.to_numpy(dtype=float)
    for key in ("origin", "age"):
        fractional = values[key] != np.round(values[key])
        if fractional.any():
            row = int(np.flatnonzero(fractional)[0]) + 1
            raise InputError(f"account row {row} has a {picked[key]!r} that is not a whole number")
    origin = values["origin"].astype(int)
    duplicated = pd.Series(origin).duplicated()
    if duplicated.any():
        raise InputError(f"accident year {origin[duplicated.to_numpy()][0]} appears twice")
    return AccountRows(
        account=np.zeros(n_rows, dtype=int),
        origin=origin,
        age=values["age"].astype(int),
        incurred=values["incurred"],
        reported=values["reported"],
        open=values["open"],
        exposure=values.get("exposure"),
        case_reserve=values.get("case_reserve"),
    )


def read_account_csv(source) -> AccountRows:
    return account_from_frame(pd.read_csv(source, keep_default_na=False, na_values=[""]))


def check_account(book: BookTriangles, account: AccountRows) -> None:
    origins = set(int(o) for o in book.origins)
    ages = np.asarray(book.ages)
    for year, age, reported, open_ in zip(
        account.origin, account.age, account.reported, account.open, strict=True
    ):
        if int(year) not in origins:
            raise InputError(
                f"account accident year {year} is not among the portfolio's accident years, so no "
                "portfolio severity exists to scale by"
            )
        if age < ages[0]:
            raise InputError(
                f"account age {age} for accident year "
                f"{year} is below the first triangle age {ages[0]}"
            )
        if reported < 0:
            raise InputError(f"account reported count for accident year {year} is negative")
        if open_ < 0:
            raise InputError(f"account open count for accident year {year} is negative")
        if open_ > reported:
            raise InputError(
                f"account open count for accident year {year} exceeds the reported count"
            )
    if account.exposure is not None and np.any(account.exposure < 0):
        raise InputError("account exposure is negative")
    if account.case_reserve is not None and np.shape(account.case_reserve) != (len(account),):
        raise InputError("provide one case reserve per account year or leave it blank")
