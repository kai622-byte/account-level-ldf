import numpy as np

from ldf.shared.types import BookTriangles, Triangle

NAN = np.nan


def three_by_three_book() -> BookTriangles:
    origins = np.array([1, 2, 3])
    ages = np.array([12, 24, 36])
    return BookTriangles(
        incurred=Triangle(
            origins,
            ages,
            np.array([[500.0, 800.0, 1000.0], [500.0, 800.0, NAN], [550.0, NAN, NAN]]),
        ),
        open_counts=Triangle(
            origins, ages, np.array([[3.0, 1.0, 1.0], [5.0, 3.0, NAN], [4.0, NAN, NAN]])
        ),
        reported_counts=Triangle(
            origins, ages, np.array([[8.0, 10.0, 10.0], [8.0, 10.0, NAN], [8.0, NAN, NAN]])
        ),
    )


def two_claim_book() -> BookTriangles:
    origins = np.array([1])
    ages = np.array([12])
    return BookTriangles(
        incurred=Triangle(origins, ages, np.array([[400.0]])),
        open_counts=Triangle(origins, ages, np.array([[1.0]])),
        reported_counts=Triangle(origins, ages, np.array([[2.0]])),
    )
