# backend/tests/test_kpis.py   (owner: Gowthami)
"""KPI formulas checked against values worked out by hand, plus the linear-maths check."""
import math

import numpy as np
import pytest

from app.analytics import kpis as K
from app.ml.linear_math import (add_intercept, gradient_descent, normal_equation,
                                verify_against_sklearn)


def test_response_minutes_hand_value():
    assert K.response_minutes(600.0, 1080.0) == pytest.approx(8.0)


def test_response_before_report_is_an_error():
    with pytest.raises(ValueError):
        K.response_minutes(600.0, 500.0)


def test_missing_arrival_is_none_not_zero():
    assert K.response_minutes(600.0, None) is None


def test_average_ignores_missing_values():
    assert K.average([2.0, None, 4.0, math.nan]) == pytest.approx(3.0)


def test_average_of_nothing_is_nan():
    assert math.isnan(K.average([None]))


def test_share_within_eight_minutes():
    assert K.share_within([5.0, 8.0, 9.0, 12.0], 8.0) == pytest.approx(0.5)


def test_eta_mae_skips_pairs_with_a_missing_side():
    pairs = [(100.0, 90.0), (200.0, None), (None, 50.0)]
    assert K.eta_mae(pairs) == pytest.approx(10.0)


def test_utilisation_hand_value():
    # 690 busy seconds over 18 units for 3600 s: 690 / 64800
    assert K.utilisation(690.0, 18, 3600.0) == pytest.approx(690.0 / 64800.0)


def test_utilisation_rejects_negative_busy_time():
    with pytest.raises(ValueError):
        K.utilisation(-1.0, 1, 10.0)


def test_summarise_t_interval_hand_value():
    s = K.summarise([1.0, 2.0, 3.0])
    assert s.mean == pytest.approx(2.0)
    assert s.sd == pytest.approx(1.0)
    # t(0.975, df=2) = 4.302653; half-width = 4.302653 * 1 / sqrt(3)
    half = 4.302653 / math.sqrt(3)
    assert s.ci_low == pytest.approx(2.0 - half, rel=1e-5)
    assert s.ci_high == pytest.approx(2.0 + half, rel=1e-5)


def test_summarise_single_value_has_no_interval():
    s = K.summarise([5.0])
    assert s.n == 1 and math.isnan(s.ci_low)


def test_paired_comparison_identical_gives_zero_difference():
    pc = K.paired_comparison([1.0, 2.0, 3.0], [1.0, 2.0, 3.0])
    assert pc.mean_difference == 0.0
    assert pc.p_value == 1.0


def test_paired_comparison_needs_aligned_lists():
    with pytest.raises(ValueError):
        K.paired_comparison([1.0, 2.0], [1.0])


def test_normal_equation_recovers_known_line():
    x = np.arange(10, dtype=float)
    y = 3.0 + 2.0 * x
    beta = normal_equation(add_intercept(x.reshape(-1, 1)), y)
    assert beta == pytest.approx([3.0, 2.0], abs=1e-9)


def test_gradient_descent_matches_normal_equation_on_standardised_data():
    rng = np.random.default_rng(0)
    x = rng.normal(size=(200, 2))
    y = 1.0 + x @ np.array([2.0, -1.0]) + rng.normal(scale=0.01, size=200)
    ne = normal_equation(add_intercept(x), y)
    gd = gradient_descent(add_intercept((x - x.mean(0)) / x.std(0)), y, 0.1, 20000)
    # Compare predictions, which do not depend on the standardisation
    pred_ne = add_intercept(x) @ ne
    pred_gd = add_intercept((x - x.mean(0)) / x.std(0)) @ gd
    assert np.max(np.abs(pred_ne - pred_gd)) < 1e-3


def test_linear_math_agrees_with_sklearn():
    rng = np.random.default_rng(1)
    x = rng.normal(size=(300, 3))
    y = 5.0 + x @ np.array([1.5, -2.0, 0.5]) + rng.normal(scale=0.1, size=300)
    out = verify_against_sklearn(x, y)
    assert out["max_abs_diff_ne_vs_sklearn"] < 1e-8
    assert out["max_abs_diff_gd_vs_sklearn"] < 1e-3
