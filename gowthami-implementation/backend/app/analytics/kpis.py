# backend/app/analytics/kpis.py   (owner: Gowthami)
"""KPI formulas and statistics. Pure Python/NumPy/SciPy: no database access here.

The SQL in app/db/crud.py only selects the raw rows; every formula lives in this file so it
can be tested against numbers worked out by hand (tests/test_kpis.py).

Definitions (see docs/KPI_DEFINITIONS.md for the full text):
  response time   = arrived_at - reported_at                       (seconds, reported in minutes)
  queue wait      = assigned_at - reported_at                      (seconds, reported in minutes)
  within 8 min    = share of responses with response time <= 8 min
  ETA MAE         = mean |actual_eta_s - predicted_eta_s| over dispatches that have both values
  utilisation     = sum(completed_at - assigned_at) / (units * run_length_s)

Missing values are never replaced by zero: they are dropped and counted separately.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Iterable, Sequence

import numpy as np
from scipy import stats

RESPONSE_TARGET_MIN = 8.0
CONFIDENCE = 0.95


def _finite(values: Iterable[float | None]) -> np.ndarray:
    """Keep real, finite numbers only; None and NaN are dropped, never treated as 0."""
    out = [float(v) for v in values if v is not None and math.isfinite(float(v))]
    return np.asarray(out, dtype=float)


def response_minutes(reported_at: float, arrived_at: float | None) -> float | None:
    """Response time in minutes, or None if the unit has not arrived."""
    if arrived_at is None:
        return None
    if arrived_at < reported_at:
        raise ValueError(f"arrival {arrived_at} precedes report {reported_at}")
    return (arrived_at - reported_at) / 60.0


def queue_wait_minutes(reported_at: float, assigned_at: float | None) -> float | None:
    """Minutes from report to dispatch, or None if the incident was never assigned."""
    if assigned_at is None:
        return None
    if assigned_at < reported_at:
        raise ValueError(f"assignment {assigned_at} precedes report {reported_at}")
    return (assigned_at - reported_at) / 60.0


def average(values: Iterable[float | None]) -> float:
    """Mean of the finite values; NaN when there are none (never a made-up zero)."""
    v = _finite(values)
    return float(v.mean()) if v.size else math.nan


def percentile(values: Iterable[float | None], q: float) -> float:
    """q-th percentile with linear interpolation (NumPy's default). NaN if empty."""
    if not 0 <= q <= 100:
        raise ValueError("q must be between 0 and 100")
    v = _finite(values)
    return float(np.percentile(v, q)) if v.size else math.nan


def share_within(values: Iterable[float | None], limit: float) -> float:
    """Fraction of finite values that are <= limit. NaN if there are none."""
    v = _finite(values)
    return float((v <= limit).mean()) if v.size else math.nan


def eta_mae(pairs: Iterable[tuple[float | None, float | None]]) -> float:
    """Mean absolute error between actual and predicted ETA (seconds).

    Pairs where either side is missing are skipped, so the MAE is only computed on
    dispatches that have both an actual and a predicted value.
    """
    errs = [abs(float(a) - float(p)) for a, p in pairs
            if a is not None and p is not None and math.isfinite(float(a)) and math.isfinite(float(p))]
    return float(np.mean(errs)) if errs else math.nan


def utilisation(busy_seconds: float, n_units: int, run_length_s: float) -> float:
    """Busy time divided by available unit-time. Approximates busy time as dispatch-to-completion.

    Limitation (documented): completed_at is the end of the scene work, so the return journey
    home is not counted as busy. Utilisation is therefore a lower bound on true busyness.
    """
    if n_units <= 0 or run_length_s <= 0:
        raise ValueError("n_units and run_length_s must be positive")
    if busy_seconds < 0:
        raise ValueError("busy_seconds cannot be negative")
    return float(busy_seconds) / (n_units * run_length_s)


@dataclass(frozen=True)
class Summary:
    """Mean, sample standard deviation and a t-based confidence interval over runs."""

    n: int
    mean: float
    sd: float
    ci_low: float
    ci_high: float

    def as_dict(self) -> dict:
        return {"n": self.n, "mean": self.mean, "sd": self.sd,
                "ci_low": self.ci_low, "ci_high": self.ci_high}


def summarise(values: Iterable[float | None], confidence: float = CONFIDENCE) -> Summary:
    """Mean and 95 % t-interval. With fewer than two values the interval is NaN, not zero."""
    v = _finite(values)
    n = int(v.size)
    if n == 0:
        return Summary(0, math.nan, math.nan, math.nan, math.nan)
    mean = float(v.mean())
    if n == 1:
        return Summary(1, mean, math.nan, math.nan, math.nan)
    sd = float(v.std(ddof=1))
    half = float(stats.t.ppf((1 + confidence) / 2, df=n - 1)) * sd / math.sqrt(n)
    return Summary(n, mean, sd, mean - half, mean + half)


@dataclass(frozen=True)
class PairedComparison:
    """Two strategies compared on matching seeds (same seed = same incidents)."""

    n_pairs: int
    mean_difference: float        # a - b
    ci_low: float
    ci_high: float
    t_statistic: float
    p_value: float


def paired_comparison(a: Sequence[float | None], b: Sequence[float | None],
                      confidence: float = CONFIDENCE) -> PairedComparison:
    """Paired t-test on seeds present in both lists. Seeds with a missing value are dropped.

    `a` and `b` must be aligned by seed: a[i] and b[i] come from the same seed.
    """
    if len(a) != len(b):
        raise ValueError("a and b must be aligned by seed (same length)")
    pairs = [(float(x), float(y)) for x, y in zip(a, b)
             if x is not None and y is not None and math.isfinite(float(x)) and math.isfinite(float(y))]
    n = len(pairs)
    if n < 2:
        return PairedComparison(n, math.nan, math.nan, math.nan, math.nan, math.nan)
    diffs = np.array([x - y for x, y in pairs])
    mean = float(diffs.mean())
    sd = float(diffs.std(ddof=1))
    if sd == 0:
        t_stat, p = (math.inf if mean != 0 else 0.0), (0.0 if mean != 0 else 1.0)
    else:
        res = stats.ttest_rel([x for x, _ in pairs], [y for _, y in pairs])
        t_stat, p = float(res.statistic), float(res.pvalue)
    half = float(stats.t.ppf((1 + confidence) / 2, df=n - 1)) * sd / math.sqrt(n)
    return PairedComparison(n, mean, mean - half, mean + half, t_stat, p)
