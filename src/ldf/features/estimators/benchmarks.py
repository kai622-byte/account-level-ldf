import numpy as np

from ldf.features.estimators.interface import Context, Estimate, finish
from ldf.features.estimators.status import status


def _book_count(context: Context) -> np.ndarray:
    return context.reported / context.reported_share - context.reported


def book_factor(context: Context) -> Estimate:
    f = context.to_ultimate
    share = context.at_age(context.calibration.reported_development_share)
    development = (f - 1) * context.incurred
    return finish(
        "book-factor",
        context,
        "known-unreported",
        development=development,
        unreported_count=_book_count(context),
        unreported=development * (1 - share),
    )


def open_ratio(context: Context) -> Estimate:
    book_share = context.at_age(context.calibration.open_share)
    share = np.divide(
        context.open, context.reported, out=np.zeros(len(context.open)), where=context.reported > 0
    )
    relative = np.divide(share, book_share, out=np.zeros_like(share), where=book_share > 0)
    development = context.incurred * (context.to_ultimate - 1) * relative
    zeros = np.zeros_like(development)
    return finish(
        "open-ratio",
        context,
        "status",
        development=development,
        unreported_count=_book_count(context),
        open_development=development,
        closed_development=zeros,
        unreported=zeros,
    )


def open_dollar(context: Context) -> Estimate:
    d_all = context.at_age(context.calibration.open_development_all)
    development = d_all * context.severity * context.open
    zeros = np.zeros_like(development)
    return finish(
        "open-dollar",
        context,
        "status",
        development=development,
        unreported_count=_book_count(context),
        open_development=development,
        closed_development=zeros,
        unreported=zeros,
    )


def blend(weight: float):
    name = f"blend-{weight:g}"

    def estimator(context: Context) -> Estimate:
        adjusted = status(context)
        book = book_factor(context)
        development = weight * adjusted.development + (1 - weight) * book.development
        return finish(
            name,
            context,
            "known-unreported",
            development=development,
            unreported_count=weight * adjusted.unreported_count
            + (1 - weight) * book.unreported_count,
            unreported=weight * adjusted.unreported + (1 - weight) * book.unreported,
            fallbacks=adjusted.fallbacks,
            warnings=tuple(w for w in adjusted.warnings if w not in context.location_warnings),
        )

    return estimator


def _expected(context: Context, name: str) -> tuple[np.ndarray, np.ndarray]:
    exposure = context.require_exposure(name)
    cal = context.calibration
    return (
        exposure * context.at_origin(cal.pure_premium),
        exposure * context.at_origin(cal.frequency),
    )


def theisen_hybrid(context: Context) -> Estimate:
    expected_loss, expected_count = _expected(context, "theisen-hybrid")
    f = context.to_ultimate
    share = context.at_age(context.calibration.reported_development_share)
    known = (f - 1) * share * context.incurred
    unreported = (1 - 1 / f) * (1 - share) * expected_loss
    return finish(
        "theisen-hybrid",
        context,
        "known-unreported",
        development=known + unreported,
        unreported_count=(1 - context.reported_share) * expected_count,
        unreported=unreported,
    )


def _bornhuetter_ferguson(context: Context, name: str) -> tuple[np.ndarray, np.ndarray]:
    expected_loss, expected_count = _expected(context, name)
    return (
        (1 - 1 / context.to_ultimate) * expected_loss,
        (1 - context.reported_share) * expected_count,
    )


def bornhuetter_ferguson(context: Context) -> Estimate:
    development, unreported_count = _bornhuetter_ferguson(context, "bornhuetter-ferguson")
    return finish(
        "bornhuetter-ferguson",
        context,
        "none",
        development=development,
        unreported_count=unreported_count,
    )


def benktander(context: Context) -> Estimate:
    bf_development, bf_unreported = _bornhuetter_ferguson(context, "benktander")
    development = (1 - 1 / context.to_ultimate) * (context.incurred + bf_development)
    unreported_count = (1 - context.reported_share) * (context.reported + bf_unreported)
    return finish(
        "benktander", context, "none", development=development, unreported_count=unreported_count
    )


def cape_cod(context: Context) -> Estimate:
    exposure = context.require_exposure("cape-cod")
    f = context.to_ultimate
    share = context.reported_share
    used_loss = context.group_sum(exposure / f)
    used_count = context.group_sum(exposure * share)
    loss_rate = np.divide(
        context.group_sum(context.incurred),
        used_loss,
        out=np.zeros_like(used_loss),
        where=used_loss > 0,
    )
    count_rate = np.divide(
        context.group_sum(context.reported),
        used_count,
        out=np.zeros_like(used_count),
        where=used_count > 0,
    )
    development = (1 - 1 / f) * exposure * context.per_row(loss_rate)
    unreported_count = (1 - share) * exposure * context.per_row(count_rate)
    return finish(
        "cape-cod", context, "none", development=development, unreported_count=unreported_count
    )
