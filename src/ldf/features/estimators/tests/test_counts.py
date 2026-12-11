import pytest

from ldf.features.estimators import EstimatorSettings, unreported_counts


def test_credibility_relativity_moves_between_exposure_and_pooled_counts(calibration, two_rows):
    a = 4.0 * 1.0 + 3.0 * 0.8
    for k, expected in (
        (1e12, 1.0),
        (1e-12, 7.0 / a),
        (10.0, (a / (a + 10)) * 7.0 / a + 10 / (a + 10)),
    ):
        result = unreported_counts(calibration, two_rows, EstimatorSettings(credibility=k))
        assert result.relativity[0] == pytest.approx(expected, rel=1e-9)
        assert result.count[1] == pytest.approx(expected * 3.0 * 0.2, rel=1e-9)
        assert result.count[0] == pytest.approx(0.0)
        assert not result.fallbacks


def test_without_exposure_the_pooled_count_is_used_and_recorded(calibration, make_rows):
    account = make_rows(
        origin=[2, 3], age=[24, 12], incurred=[300.0, 200.0], reported=[4, 3], open=[1, 2]
    )
    result = unreported_counts(calibration, account, EstimatorSettings())
    assert result.count[1] == pytest.approx(0.2 * 7 / 1.8)
    assert any("pooled" in f for f in result.fallbacks)


def test_account_exposure_without_book_exposure_falls_back_to_pooled_and_warns(two_rows):
    from ldf.features.development import calibrate
    from ldf.shared.worked_examples import three_by_three_book

    cal = calibrate(three_by_three_book(), minimum_support=1)
    result = unreported_counts(cal, two_rows, EstimatorSettings())
    assert result.count[1] == pytest.approx(0.2 * 7 / 1.8)
    assert any("portfolio" in w and "exposure" in w for w in result.warnings)


def test_no_exposure_and_no_reported_claims_gives_zero_unreported_and_warns(calibration, make_rows):
    account = make_rows(origin=[2, 3], age=[24, 12], incurred=[0, 0], reported=[0, 0], open=[0, 0])
    result = unreported_counts(calibration, account, EstimatorSettings())
    assert list(result.count) == [0.0, 0.0]
    assert any("no reported claims" in w for w in result.warnings)
