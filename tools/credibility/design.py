"""Use the portable calibration, then score paired allocations in batches."""

from dataclasses import dataclass

import numpy as np

from ldf import account_level_ldf as model

from .simulate import OUT, RUNS, SIZES


def profile(triangles, size, years, tails, minimum=1):
    """Fit a square triangle ending at the common valuation date."""
    data = np.asarray(triangles)[:, -years:, :years]
    rows = [
        model.PortfolioYear(
            2016 + 10 - years + i,
            *(tuple(row[: years - i].tolist()) for row in data[:, i]),
            exposure=size * 200.0,
        )
        for i in range(years)
    ]
    return model.calibrate(
        tuple(range(12, 12 * years + 1, 12)),
        rows,
        minimum_support=minimum,
        tail_incurred=float(tails[0]),
        tail_count=float(tails[1]),
    )


def coefficients(triangles, size, years, tails):
    # One claim is enough to recover the unshrunk, signed open-claim rate.
    # Reverse the origin diagonal so the first observation is 12 months old.
    fit = profile(triangles, size, years, tails)
    ages = list(fit.by_age.values())
    origins = list(fit.by_year.values())[::-1]
    severity = np.array([r.severity for r in origins])
    d = np.array([a.open_development for a in ages])
    support = np.array([a.support for a in ages])
    loss, _, opened = triangles[:, -years:, :years]
    open_base = np.nansum(severity[::-1, None] * opened, axis=0)
    positive = np.nansum(np.maximum(loss, 0), axis=0)
    assert np.all(positive > 0) and np.all(open_base[support > 0] > 0)
    # With no opens the calculator already assigns the balance by incurred.
    rate = d * open_base / positive + np.array([a.incurred_rate for a in ages])
    return np.stack(
        [
            support,
            severity,
            d,
            rate,
            [r.frequency for r in origins],
            [a.reported_share for a in ages],
            [a.loss_factor for a in ages],
        ]
    )


@dataclass(frozen=True)
class Projection:
    # All annual amounts have shape (portfolio, account, age), in simulator units.
    support: np.ndarray
    base: np.ndarray
    change: np.ndarray
    portfolio: np.ndarray
    truth: np.ndarray
    opened: np.ndarray
    years: int

    @property
    def terminal(self):
        return np.arange(1, self.support.shape[1] + 1) == self.years

    @property
    def sparse(self):
        mask = (self.support > 0) & (self.support < 10)
        mask[:, 0] = False
        return mask

    def errors(self, z):
        """Apply the annual floor after blending, before summing accident years."""
        return np.maximum(self.base + self.change * z[:, None, :], 0.0) - self.truth


def projection(coef, accounts, length, exposure=True):
    """Vary only the allocation of the remaining balance at later ages."""
    support, severity, d, rate, frequency, share, loss = coef[:, :, None, :length]
    incurred, reported, opened, measured, truth = accounts[:, :, :, :length]
    prior = measured * frequency if exposure else np.ones_like(measured)
    k = 10 if exposure else 0
    scale = (reported.sum(axis=2) + k) / ((prior * share).sum(axis=2) + k)
    unreported = severity * scale[:, :, None] * prior * (1 - share)
    by_open = d * severity * opened
    by_incurred = rate * np.maximum(incurred, 0)
    # The youngest age is warning-only. Zero support uses incurred at later ages.
    by_incurred[:, :, 0] = by_open[:, :, 0]
    change = np.where(support > 0, by_open - by_incurred, 0.0)
    return Projection(
        support[:, 0, :].astype(int),
        incurred + unreported + by_incurred,
        change,
        incurred * loss,
        truth,
        opened,
        coef.shape[-1],
    )


def batches(split, tail_source, *, totals=False):
    for run in RUNS:
        tails = np.load(OUT / f"{split}-{run}-tails.npy")
        for size in SIZES:
            with np.load(OUT / f"{split}-{run}-{size}.npz") as samples:
                books = samples["books"]
                accounts = samples["accounts"].swapaxes(0, 1)
            for years, pair in zip((5, 10), tails, strict=True):
                factors = pair if tail_source == "pilot" else (1, 1)
                coef = np.stack(
                    [coefficients(book, size, years, factors) for book in books], axis=1
                )
                if totals:
                    for length in sorted({5, years}):
                        yield run, size, projection(coef, accounts, length)
                else:
                    yield run, size, projection(coef, accounts, years)
