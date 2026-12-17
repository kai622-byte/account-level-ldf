from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class Triangle:
    origins: np.ndarray
    ages: np.ndarray
    values: np.ndarray

    def __post_init__(self) -> None:
        shape = (len(self.origins), len(self.ages))
        if self.values.shape != shape:
            raise ValueError(f"triangle values have shape {self.values.shape}, expected {shape}")

    def observed(self) -> np.ndarray:
        return ~np.isnan(self.values)


@dataclass(frozen=True)
class BookTriangles:
    incurred: Triangle
    open_counts: Triangle
    reported_counts: Triangle
    exposure: np.ndarray | None = None

    @property
    def origins(self) -> np.ndarray:
        return self.incurred.origins

    @property
    def ages(self) -> np.ndarray:
        return self.incurred.ages


@dataclass(frozen=True)
class AccountRows:
    account: np.ndarray
    origin: np.ndarray
    age: np.ndarray
    incurred: np.ndarray
    reported: np.ndarray
    open: np.ndarray
    exposure: np.ndarray | None = None
    case_reserve: np.ndarray | None = None

    def __len__(self) -> int:
        return len(self.account)

    @property
    def closed(self) -> np.ndarray:
        return self.reported - self.open
