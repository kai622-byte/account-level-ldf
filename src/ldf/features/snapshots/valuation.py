import numpy as np
import pandas as pd

STATUSES = ("unreported", "open", "closed")
STUDY_AGES = np.arange(12, 121, 12)


def snapshot(events: pd.DataFrame, ages: np.ndarray = STUDY_AGES) -> pd.DataFrame:
    ages = np.asarray(ages)
    order = np.lexsort((events["time"].to_numpy(), events["claim"].to_numpy()))
    claim = events["claim"].to_numpy()[order]
    origin = events["origin"].to_numpy()[order]
    time = events["time"].to_numpy()[order]
    incurred = events["incurred"].to_numpy()[order]
    closes = (events["event"] == "close").to_numpy()[order]

    starts = np.flatnonzero(np.r_[True, claim[1:] != claim[:-1]])
    due = time[:, None] <= origin[:, None] + ages[None, :] / 12
    seen = np.add.reduceat(due.astype(np.int64), starts, axis=0)
    reported = seen > 0
    last = np.where(reported, starts[:, None] + seen - 1, 0)

    status = np.where(reported, np.where(closes[last], 2, 1), 0).astype(np.int8)
    n_claims, n_ages = seen.shape
    return pd.DataFrame(
        {
            "claim": np.repeat(claim[starts], n_ages),
            "account": np.repeat(events["account"].to_numpy()[order][starts], n_ages),
            "origin": np.repeat(origin[starts], n_ages),
            "age": np.tile(ages, n_claims),
            "status": pd.Categorical.from_codes(status.ravel(), categories=STATUSES),
            "incurred": np.where(reported, incurred[last], 0.0).ravel(),
        }
    )
