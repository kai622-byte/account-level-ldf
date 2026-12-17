import io

import numpy as np
import pandas as pd
import pytest

from ldf.features.calculator.inputs import (
    InputError,
    account_from_frame,
    check_account,
    read_account_csv,
    read_book_csv,
    read_book_workbook,
)
from ldf.shared.worked_examples import three_by_three_book


def _frame(triangle) -> pd.DataFrame:
    frame = pd.DataFrame(triangle.values, columns=[str(a) for a in triangle.ages])
    frame.insert(0, "accident_year", triangle.origins)
    return frame


def _csv(frame: pd.DataFrame) -> io.StringIO:
    return io.StringIO(frame.to_csv(index=False))


def _book_frames():
    book = three_by_three_book()
    return _frame(book.incurred), _frame(book.open_counts), _frame(book.reported_counts)


def test_csv_and_workbook_inputs_read_to_the_same_book():
    incurred, open_counts, reported = _book_frames()
    exposure = pd.DataFrame({"accident_year": [1, 2, 3], "exposure": [100.0, 110.0, 120.0]})
    from_csv = read_book_csv(_csv(incurred), _csv(open_counts), _csv(reported), _csv(exposure))
    buffer = io.BytesIO()
    with pd.ExcelWriter(buffer) as writer:
        incurred.to_excel(writer, sheet_name="incurred", index=False)
        open_counts.to_excel(writer, sheet_name="open_counts", index=False)
        reported.to_excel(writer, sheet_name="reported_counts", index=False)
        exposure.to_excel(writer, sheet_name="exposure", index=False)
    buffer.seek(0)
    from_workbook = read_book_workbook(buffer)
    for name in ("incurred", "open_counts", "reported_counts"):
        np.testing.assert_array_equal(
            getattr(from_csv, name).values, getattr(from_workbook, name).values
        )
    np.testing.assert_array_equal(from_csv.exposure, [100.0, 110.0, 120.0])
    np.testing.assert_array_equal(from_workbook.exposure, from_csv.exposure)


def test_mismatched_triangle_labels_block_naming_the_label():
    incurred, open_counts, reported = _book_frames()
    open_counts = open_counts.rename(columns={"36": "48"})
    with pytest.raises(InputError, match="age 48"):
        read_book_csv(_csv(incurred), _csv(open_counts), _csv(reported))


def test_blank_inside_the_observed_region_blocks_and_zero_is_data():
    incurred, open_counts, reported = _book_frames()
    blanked = incurred.copy()
    blanked.loc[1, "12"] = np.nan
    with pytest.raises(InputError, match=r"accident year 2, age 12 is blank"):
        read_book_csv(_csv(blanked), _csv(open_counts), _csv(reported))
    zeroed = open_counts.copy()
    zeroed.loc[0, "36"] = 0.0
    read_book_csv(_csv(incurred), _csv(zeroed), _csv(reported))


def test_book_open_count_above_reported_blocks_naming_the_cell():
    incurred, open_counts, reported = _book_frames()
    open_counts.loc[2, "12"] = 9.0
    with pytest.raises(InputError, match=r"open count at accident year 3, age 12"):
        read_book_csv(_csv(incurred), _csv(open_counts), _csv(reported))


def _account(**overrides) -> pd.DataFrame:
    base = dict(
        accident_year=[2, 3],
        age=[24, 12],
        reported_incurred=[300.0, 200.0],
        reported_count=[4, 3],
        open_count=[1, 2],
    )
    base.update(overrides)
    return pd.DataFrame(base)


@pytest.mark.parametrize("n_rows", [1, 10])
def test_one_to_ten_account_rows_are_accepted(n_rows):
    frame = pd.DataFrame(
        dict(
            accident_year=range(2000, 2000 + n_rows),
            age=[12] * n_rows,
            reported_incurred=[1.0] * n_rows,
            reported_count=[1] * n_rows,
            open_count=[0] * n_rows,
        )
    )
    assert len(account_from_frame(frame)) == n_rows


def test_eleven_account_rows_are_rejected():
    frame = pd.DataFrame(
        dict(
            accident_year=range(11),
            age=[12] * 11,
            reported_incurred=[1.0] * 11,
            reported_count=[1] * 11,
            open_count=[0] * 11,
        )
    )
    with pytest.raises(InputError, match="one to 10 rows"):
        account_from_frame(frame)


def test_duplicate_account_year_is_rejected():
    with pytest.raises(InputError, match="accident year 3 appears twice"):
        account_from_frame(_account(accident_year=[3, 3]))


def test_account_open_count_negative_or_above_reported_blocks_naming_the_year():
    book = three_by_three_book()
    with pytest.raises(InputError, match="accident year 3 exceeds the reported count"):
        check_account(book, account_from_frame(_account(open_count=[1, 5])))
    with pytest.raises(InputError, match="accident year 2 is negative"):
        check_account(book, account_from_frame(_account(open_count=[-1, 2])))


def test_account_year_absent_from_the_book_blocks():
    with pytest.raises(InputError, match="accident year 7 is not among"):
        check_account(three_by_three_book(), account_from_frame(_account(accident_year=[2, 7])))


def test_account_ages_between_columns_are_accepted_but_below_first_blocks():
    check_account(three_by_three_book(), account_from_frame(_account(age=[24, 17])))
    with pytest.raises(InputError, match="below the first"):
        check_account(three_by_three_book(), account_from_frame(_account(age=[24, 6])))


def test_account_exposure_column_is_optional():
    without = account_from_frame(_account())
    with_exposure = account_from_frame(_account(exposure=[40.0, 30.0]))
    assert without.exposure is None
    np.testing.assert_array_equal(with_exposure.exposure, [40.0, 30.0])


def test_case_reserve_keeps_blank_and_known_zero_distinct():
    assert read_account_csv(_csv(_account())).case_reserve is None
    account = read_account_csv(_csv(_account(case_reserve=["", "0"])))
    assert account.case_reserve.tolist() == [None, 0.0]


@pytest.mark.parametrize("bad", ["not numeric", "nan", "inf", "1e309", "True"])
def test_case_reserve_rejects_non_numeric_and_non_finite_values(bad):
    with pytest.raises(InputError, match="row 2.*case_reserve"):
        read_account_csv(_csv(_account(case_reserve=["", bad])))


@pytest.mark.parametrize("value", [np.nan, 0.0, -100.0])
def test_book_exposure_that_is_blank_zero_or_negative_blocks_naming_the_year(value):
    incurred, open_counts, reported = _book_frames()
    exposure = pd.DataFrame({"accident_year": [1, 2, 3], "exposure": [100.0, 110.0, value]})
    with pytest.raises(InputError, match="portfolio exposure for accident year 3"):
        read_book_csv(_csv(incurred), _csv(open_counts), _csv(reported), _csv(exposure))


def test_account_age_or_year_with_a_fraction_is_rejected():
    with pytest.raises(InputError, match="whole number"):
        account_from_frame(_account(age=[24.9, 12]))
    with pytest.raises(InputError, match="whole number"):
        account_from_frame(_account(accident_year=[2.5, 3]))
