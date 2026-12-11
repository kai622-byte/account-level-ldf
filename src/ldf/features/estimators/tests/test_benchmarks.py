import pytest

from ldf.features.estimators import estimate

BF = [380.0, 365.0]
BF_COUNT = [4.0, 3.6]


def test_bornhuetter_ferguson_matches_hand_calculation(calibration, two_rows):
    result = estimate("bornhuetter-ferguson", calibration, two_rows)
    assert list(result.loss) == pytest.approx(BF)
    assert list(result.count) == pytest.approx(BF_COUNT)


def test_benktander_matches_hand_calculation(calibration, two_rows):
    result = estimate("benktander", calibration, two_rows)
    assert list(result.loss) == pytest.approx([376.0, 382.5])
    assert list(result.count) == pytest.approx([4.0, 3.72])


def test_cape_cod_matches_hand_calculation(calibration, two_rows):
    result = estimate("cape-cod", calibration, two_rows)
    elr = 500.0 / 47.0
    assert list(result.loss) == pytest.approx([300 + 0.2 * 40 * elr, 200 + 0.5 * 30 * elr])
    assert list(result.count) == pytest.approx([4.0, 3 + 0.2 * 30 * 7 / 64])


def test_theisen_hybrid_matches_hand_calculation(calibration, two_rows):
    assert list(calibration.reported_development_share[:2]) == pytest.approx([0.6, 1.0])
    result = estimate("theisen-hybrid", calibration, two_rows)
    assert list(result.loss) == pytest.approx([375.0, 386.0])
    assert list(result.count) == pytest.approx(BF_COUNT)


def test_book_factor_and_blend(calibration, two_rows):
    book = estimate("book-factor", calibration, two_rows)
    assert list(book.loss) == pytest.approx([375.0, 400.0])
    assert list(book.count) == pytest.approx([4.0, 3.75])
    status = estimate("status", calibration, two_rows)
    half = estimate("blend-0.5", calibration, two_rows)
    assert list(half.loss) == pytest.approx(list(0.5 * status.loss + 0.5 * book.loss))


def test_exposure_benchmarks_refuse_rows_without_exposure(calibration, make_rows):
    from ldf.features.estimators import EstimatorInputError

    account = make_rows(origin=[3], age=[12], incurred=[100.0], reported=[2.0], open=[1.0])
    with pytest.raises(EstimatorInputError, match="exposure"):
        estimate("bornhuetter-ferguson", calibration, account)
