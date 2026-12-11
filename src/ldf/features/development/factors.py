from dataclasses import dataclass

import numpy as np

from ldf.shared import BookTriangles, Triangle

TAIL_WARNING_THRESHOLD = 1.005


class BookInputError(ValueError):
    pass


@dataclass(frozen=True)
class Development:
    origins: np.ndarray
    ages: np.ndarray
    latest_age_index: np.ndarray
    age_to_age: np.ndarray
    count_age_to_age: np.ndarray
    tail_incurred: float
    tail_count: float
    to_ultimate: np.ndarray
    count_to_ultimate: np.ndarray
    reported_share: np.ndarray
    ultimate_loss: np.ndarray
    ultimate_count: np.ndarray
    severity: np.ndarray
    warnings: tuple[str, ...]


def observed_lengths(n_origins: int, n_ages: int) -> np.ndarray:
    return np.minimum(n_ages, n_origins - np.arange(n_origins))


def validate_book(book: BookTriangles) -> None:
    named = (
        ("incurred", book.incurred),
        ("open counts", book.open_counts),
        ("reported counts", book.reported_counts),
    )
    _check_labels(named)
    for kind, labels in (("accident years", book.origins), ("ages", book.ages)):
        if np.any(np.diff(np.asarray(labels)) <= 0):
            raise BookInputError(f"{kind} must increase along the triangle without repeats")
    n_origins, n_ages = book.incurred.values.shape
    if n_ages > n_origins:
        raise BookInputError(
            f"the triangles have {n_ages} ages but only {n_origins} accident years; "
            "ages beyond the oldest accident year cannot be developed"
        )
    lengths = observed_lengths(n_origins, n_ages)
    inside = np.arange(n_ages)[None, :] < lengths[:, None]
    for name, triangle in named:
        _check_region(name, triangle, inside)
    _check_open_counts(book, inside)
    if book.exposure is not None:
        if len(book.exposure) != n_origins:
            raise BookInputError(
                f"portfolio exposure has {len(book.exposure)} values for {n_origins} accident years"
            )
        exposure = np.asarray(book.exposure, dtype=float)
        bad = ~(np.isfinite(exposure) & (exposure > 0))
        if bad.any():
            raise BookInputError(
                f"portfolio exposure for accident year "
                f"{book.origins[np.argmax(bad)]} must be a positive number"
            )


def _check_labels(named) -> None:
    reference_name, reference = named[0]
    for name, triangle in named[1:]:
        for kind, ours, theirs in (
            ("accident year", list(triangle.origins), list(reference.origins)),
            ("age", list(triangle.ages), list(reference.ages)),
        ):
            if ours == theirs:
                continue
            position = next(
                (p for p, (a, b) in enumerate(zip(ours, theirs, strict=False)) if a != b),
                min(len(ours), len(theirs)),
            )
            mine = ours[position] if position < len(ours) else "nothing"
            other = theirs[position] if position < len(theirs) else "nothing"
            raise BookInputError(
                f"{name} has {kind} {mine} where {reference_name} has {kind} {other}"
            )


def _check_region(name: str, triangle: Triangle, inside: np.ndarray) -> None:
    blank = np.isnan(triangle.values)
    for mask, problem in ((blank & inside, "is blank"), (~blank & ~inside, "lies outside")):
        if mask.any():
            i, k = np.argwhere(mask)[0]
            where = "inside the observed region" if problem == "is blank" else "the observed region"
            raise BookInputError(
                f"{name} at accident year {triangle.origins[i]}, age {triangle.ages[k]} "
                f"{problem} {where}"
            )


def _check_open_counts(book: BookTriangles, inside: np.ndarray) -> None:
    open_ = np.where(inside, book.open_counts.values, 0.0)
    reported = np.where(inside, book.reported_counts.values, 0.0)
    for mask, problem in (
        (open_ < 0, "is negative"),
        (open_ > reported, "exceeds the reported count"),
    ):
        if mask.any():
            i, k = np.argwhere(mask)[0]
            raise BookInputError(
                f"open count at accident year {book.origins[i]}, age {book.ages[k]} {problem}"
            )


def _age_to_age(values: np.ndarray, lengths: np.ndarray, name: str, ages) -> np.ndarray:
    n_ages = values.shape[1]
    factors = np.empty(n_ages - 1)
    for k in range(n_ages - 1):
        rows = lengths >= k + 2
        base = values[rows, k].sum()
        if base <= 0:
            raise BookInputError(
                f"{name} at age {ages[k]} sum to {base:g} across accident years observed at "
                f"age {ages[k + 1]}; the age-to-age factor is undefined"
            )
        factors[k] = values[rows, k + 1].sum() / base
    return factors


def _to_ultimate(age_to_age: np.ndarray, tail: float) -> np.ndarray:
    return tail * np.append(np.cumprod(age_to_age[::-1])[::-1], 1.0)


def fit_development(
    book: BookTriangles, tail_incurred: float = 1.0, tail_count: float = 1.0
) -> Development:
    validate_book(book)
    incurred = book.incurred.values
    reported = book.reported_counts.values
    n_origins, n_ages = incurred.shape
    lengths = observed_lengths(n_origins, n_ages)
    latest = lengths - 1
    rows = np.arange(n_origins)
    age_to_age = _age_to_age(incurred, lengths, "incurred", book.ages)
    count_age_to_age = _age_to_age(reported, lengths, "reported counts", book.ages)
    to_ultimate = _to_ultimate(age_to_age, tail_incurred)
    count_to_ultimate = _to_ultimate(count_age_to_age, tail_count)
    ultimate_loss = incurred[rows, latest] * to_ultimate[latest]
    ultimate_count = reported[rows, latest] * count_to_ultimate[latest]
    if np.any(ultimate_count <= 0):
        i = int(np.argmax(ultimate_count <= 0))
        raise BookInputError(
            f"accident year {book.origins[i]} has no reported claims, so it has no severity"
        )
    warnings = []
    if n_ages > 1 and tail_incurred == 1.0 and age_to_age[-1] > TAIL_WARNING_THRESHOLD:
        warnings.append(
            f"the last incurred age-to-age factor is {age_to_age[-1]:.4f} with a tail of 1.000; "
            "a tail factor is probably needed"
        )
    return Development(
        origins=book.origins,
        ages=book.ages,
        latest_age_index=latest,
        age_to_age=age_to_age,
        count_age_to_age=count_age_to_age,
        tail_incurred=tail_incurred,
        tail_count=tail_count,
        to_ultimate=to_ultimate,
        count_to_ultimate=count_to_ultimate,
        reported_share=1.0 / count_to_ultimate,
        ultimate_loss=ultimate_loss,
        ultimate_count=ultimate_count,
        severity=ultimate_loss / ultimate_count,
        warnings=tuple(warnings),
    )
