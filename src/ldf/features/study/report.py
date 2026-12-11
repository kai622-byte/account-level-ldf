import numpy as np
import pandas as pd


def bias_rmse(table: pd.DataFrame, by: list[str]) -> pd.DataFrame:
    return table.groupby(by, observed=True)["error"].agg(
        bias="mean", rmse=lambda e: float(np.sqrt(np.mean(np.square(e)))), accounts="size"
    )
