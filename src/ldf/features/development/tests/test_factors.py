import chainladder as cl
import numpy as np
import pytest

from ldf.features.development import BookInputError, fit_development
from ldf.shared import BookTriangles, Triangle
from ldf.shared.worked_examples import three_by_three_book


def _raa_book() -> BookTriangles:
    raa = cl.load_sample("raa")
    values = raa.values[0, 0]
    origins = np.array([int(str(o)[:4]) for o in raa.origin])
    ages = np.array(raa.development, dtype=int)
    tri = Triangle(origins, ages, values)
    return BookTriangles(incurred=tri, open_counts=tri, reported_counts=tri)


def test_volume_weighted_factors_match_chainladder_on_the_raa_sample():
    raa = cl.load_sample("raa")
    expected = cl.Development(average="volume").fit(raa).ldf_.values[0, 0, 0]
    fitted = fit_development(_raa_book())
    np.testing.assert_allclose(fitted.age_to_age, expected, rtol=0, atol=1e-10)


def test_worked_example_factors_ultimates_and_severities():
    dev = fit_development(three_by_three_book())
    np.testing.assert_allclose(dev.to_ultimate, [2.0, 1.25, 1.0])
    np.testing.assert_allclose(dev.reported_share, [0.8, 1.0, 1.0])
    np.testing.assert_allclose(dev.ultimate_loss, [1000.0, 1000.0, 1100.0])
    np.testing.assert_allclose(dev.ultimate_count, [10.0, 10.0, 10.0])
    np.testing.assert_allclose(dev.severity, [100.0, 100.0, 110.0])


def test_tail_factor_scales_every_age_to_ultimate_factor():
    plain = fit_development(three_by_three_book())
    tailed = fit_development(three_by_three_book(), tail_incurred=1.05)
    np.testing.assert_allclose(tailed.to_ultimate, plain.to_ultimate * 1.05)


def test_triangles_with_different_accident_years_are_rejected_naming_the_label():
    book = three_by_three_book()
    shifted = Triangle(np.array([1, 2, 4]), book.ages, book.open_counts.values)
    with pytest.raises(BookInputError, match="accident year 4"):
        fit_development(
            BookTriangles(book.incurred, shifted, book.reported_counts),
        )


def test_triangles_with_different_ages_are_rejected_naming_the_label():
    book = three_by_three_book()
    shifted = Triangle(book.origins, np.array([12, 24, 48]), book.reported_counts.values)
    with pytest.raises(BookInputError, match="age 48"):
        fit_development(BookTriangles(book.incurred, book.open_counts, shifted))


def test_blank_inside_the_observed_region_is_rejected_naming_the_cell():
    book = three_by_three_book()
    values = book.incurred.values.copy()
    values[1, 0] = np.nan
    incurred = Triangle(book.origins, book.ages, values)
    with pytest.raises(BookInputError, match=r"incurred.*accident year 2.*age 12"):
        fit_development(BookTriangles(incurred, book.open_counts, book.reported_counts))


def test_zero_inside_the_observed_region_is_data():
    book = three_by_three_book()
    values = book.open_counts.values.copy()
    values[0, 2] = 0.0
    open_counts = Triangle(book.origins, book.ages, values)
    fit_development(BookTriangles(book.incurred, open_counts, book.reported_counts))


def test_open_count_above_reported_is_rejected_naming_the_cell():
    book = three_by_three_book()
    values = book.open_counts.values.copy()
    values[2, 0] = 9.0
    open_counts = Triangle(book.origins, book.ages, values)
    with pytest.raises(BookInputError, match=r"open.*accident year 3.*age 12"):
        fit_development(BookTriangles(book.incurred, open_counts, book.reported_counts))


def test_negative_open_count_is_rejected_naming_the_cell():
    book = three_by_three_book()
    values = book.open_counts.values.copy()
    values[0, 1] = -1.0
    open_counts = Triangle(book.origins, book.ages, values)
    with pytest.raises(BookInputError, match=r"open.*accident year 1.*age 24"):
        fit_development(BookTriangles(book.incurred, open_counts, book.reported_counts))


def _book_with_last_incurred(value: float) -> BookTriangles:
    book = three_by_three_book()
    values = book.incurred.values.copy()
    values[0, 2] = value
    return BookTriangles(
        Triangle(book.origins, book.ages, values), book.open_counts, book.reported_counts
    )


def test_last_factor_above_threshold_with_unit_tail_warns_that_a_tail_is_needed():
    assert any("tail" in w for w in fit_development(_book_with_last_incurred(808.0)).warnings)
    assert not fit_development(_book_with_last_incurred(800.0)).warnings
    assert not fit_development(_book_with_last_incurred(808.0), tail_incurred=1.02).warnings


def test_accident_years_or_ages_out_of_order_are_rejected():
    book = three_by_three_book()

    def reordered(origins, ages):
        return BookTriangles(
            *(
                Triangle(origins, ages, t.values)
                for t in (book.incurred, book.open_counts, book.reported_counts)
            )
        )

    with pytest.raises(BookInputError, match="accident years must increase"):
        fit_development(reordered(np.array([3, 2, 1]), book.ages))
    with pytest.raises(BookInputError, match="ages must increase"):
        fit_development(reordered(book.origins, np.array([12, 36, 24])))
