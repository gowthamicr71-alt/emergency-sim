"""Race-condition tests for DispatchManager: many threads at the same moment.

Each worker thread does what one dispatcher's HTTP request would do: report an
incident, then try to dispatch. All threads wait at a barrier so they start
together, which makes collisions likely.
"""

from __future__ import annotations

import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

import pytest

from core.exceptions import NoUnitAvailableError, UnitAlreadyAssignedError
from core.incident import Incident, IncidentType
from core.manager import DispatchManager
from core.scheduling import PriorityPolicy
from core.strategies import SmartStrategy, TimedRoute
from core.vehicles import Ambulance

THREADS = 60
UNITS = 3


@dataclass
class FakeRoute:
    total_time_s: float
    edges: list[Any] = field(default_factory=list)


def router(src: int, dst: int, traffic: Any) -> TimedRoute:
    return FakeRoute(60.0)


@dataclass
class RaceResult:
    assigned: dict[int, list[int]]  # unit id -> incident ids it was given
    queued: int
    no_unit: int
    double_booked: int  # UnitAlreadyAssignedError: two threads took the same unit
    other_errors: list[BaseException]


def run_race(use_locks: bool, hook: Callable[[], None] | None) -> RaceResult:
    m = DispatchManager(PriorityPolicy(), SmartStrategy(), router, use_locks=use_locks)
    for unit_id in range(1, UNITS + 1):
        m.add_unit(Ambulance(unit_id=unit_id, current_node=1, home_station_id=1))
    m.critical_section_hook = hook

    barrier = threading.Barrier(THREADS)
    lock = threading.Lock()  # protects the counters below, which every worker updates
    counts = {"no_unit": 0, "double_booked": 0}
    other_errors: list[BaseException] = []
    assigned: dict[int, list[int]] = {u: [] for u in range(1, UNITS + 1)}

    def worker(number: int) -> None:
        case = Incident(
            id=number,
            type=IncidentType.MEDICAL,
            severity=3,
            node_id=5,
            lat=12.9,
            lon=77.48,
            reported_at=0.0,
        )
        barrier.wait()
        try:
            m.report(case)
            result = m.dispatch_next()
            if result is not None:
                with lock:
                    assigned[result.unit.unit_id].append(result.incident.id)
        except NoUnitAvailableError:
            with lock:
                counts["no_unit"] += 1
        except UnitAlreadyAssignedError:
            with lock:
                counts["double_booked"] += 1
        except Exception as error:  # noqa: BLE001 - recorded and asserted on below
            with lock:
                other_errors.append(error)

    threads = [threading.Thread(target=worker, args=(n,)) for n in range(1, THREADS + 1)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=30)
        assert not thread.is_alive(), "a worker thread hung (possible deadlock)"
    return RaceResult(
        assigned, m.queue_length(), counts["no_unit"], counts["double_booked"], other_errors
    )


@pytest.mark.parametrize("hook", [None, lambda: time.sleep(0.005)], ids=["plain", "slowed"])
def test_with_locks_no_unit_is_ever_double_assigned(hook: Callable[[], None] | None) -> None:
    for _ in range(5):  # repeat: a race that only shows sometimes must still never show
        result = run_race(use_locks=True, hook=hook)
        assert result.other_errors == []
        assert result.double_booked == 0
        # Every unit got exactly one incident, and all of them are different.
        assert all(len(incidents) == 1 for incidents in result.assigned.values())
        given = [i for incidents in result.assigned.values() for i in incidents]
        assert len(set(given)) == UNITS
        # No incident was lost: the rest are still waiting in the queue.
        assert result.queued == THREADS - UNITS
        assert result.no_unit == THREADS - UNITS


@pytest.mark.race_demo
def test_demo_without_locks_the_same_unit_is_taken_twice() -> None:
    """DEMO ONLY: shows the bug the locks prevent. Never run the server like this.

    The hook sleeps between "choose an idle unit" and "mark it assigned". Without
    the lock, many threads see the same idle unit in that gap and all try to
    take it. The vehicle's own safety check rejects every taker after the
    first (UnitAlreadyAssignedError), and those incidents are lost: they are no
    longer in the queue and no unit has them.
    """
    result = run_race(use_locks=False, hook=lambda: time.sleep(0.005))
    assert result.double_booked > 0
    given = sum(len(incidents) for incidents in result.assigned.values())
    lost = THREADS - given - result.queued
    assert lost == result.double_booked > 0
