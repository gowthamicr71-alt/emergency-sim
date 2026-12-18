# backend/scripts/validate_incidents.py   (owner: Gowthami)
"""Kolmogorov-Smirnov check of the incident generator against its target distributions.

    python scripts/validate_incidents.py

Tests, on draws from IncidentGenerator / service_time with a fixed seed:
  * arrival gaps          ~ Exponential(mean = 3600 / rate_per_hour)
  * service time per type ~ Exponential(mean = spec.mean_service_s)

Writes data/incident_validation.json. These are SYNTHETIC draws from our own generator, so the
test checks the implementation matches the stated model. It does not validate the model against
real emergency data, which this project does not have.
"""
import json
import sys
from pathlib import Path

import numpy as np
from scipy import stats

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))

from app.fake_engine import SyntheticRoadGraph  # noqa: E402
from app.sim.incidents import INCIDENT_SPECS, IncidentGenerator, service_time  # noqa: E402

N = 5000
RATE = 6.0
SEED = 11
ALPHA = 0.05


def main() -> int:
    graph = SyntheticRoadGraph()
    gen = IncidentGenerator(graph, rate_per_hour=RATE, seed=SEED)
    gaps = np.array([gen._gap() for _ in range(N)])
    mean_gap = 3600.0 / RATE
    gap_test = stats.kstest(gaps, "expon", args=(0, mean_gap))
    report = {
        "data_source": "synthetic draws from the generator (checks implementation, not reality)",
        "n_per_test": N, "seed": SEED, "alpha": ALPHA,
        "arrival_gaps": {"target": f"Exponential(mean={mean_gap:.0f} s)",
                         "D": float(gap_test.statistic), "p": float(gap_test.pvalue),
                         "consistent_at_alpha": bool(gap_test.pvalue > ALPHA)},
        "service_times": {},
    }
    # Separate stream: reusing SEED would make service draws identical to the gap draws
    # (same underlying random numbers), which would hide any real difference.
    rng = np.random.default_rng(SEED + 1000)
    for spec in INCIDENT_SPECS:
        draws = np.array([service_time(spec.code, rng) for _ in range(N)])
        t = stats.kstest(draws, "expon", args=(0, spec.mean_service_s))
        report["service_times"][spec.code] = {
            "target": f"Exponential(mean={spec.mean_service_s:.0f} s)",
            "D": float(t.statistic), "p": float(t.pvalue),
            "consistent_at_alpha": bool(t.pvalue > ALPHA),
        }
    out = BACKEND / "data" / "incident_validation.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
