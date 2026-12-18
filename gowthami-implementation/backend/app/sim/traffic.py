# ============================================================================
# MARKED COPY of Macario's file. Owner: Macario. Copied here only so Gowthami's
# modules can run and be tested before the team repository is merged.
# Do not edit this copy for Gowthami's work; send changes to Macario instead.
# ============================================================================
# backend/app/sim/traffic.py   (owner: Macario)
"""Traffic: rush-hour congestion, temporary jams and traffic-signal state machines.

Congestion is a number c >= 1 per directed road that multiplies its travel time
(1 = free flow, 3 = heavy jam). It has two parts:

  * a smooth daily rush-hour pattern, the same shape every day:
        c(road, t) = 1 + day_scale * sensitivity(road) * (1.0 * bump(h, 9.0, 4) + 1.2 * bump(h, 18.5, 5))
        bump(h, centre, width) = cos(pi * |h - centre| / width)  if |h - centre| < width / 2, else 0
    with day_scale 1.0 on weekdays and 0.5 at weekends;
  * random jams on single roads (a Poisson process) plus jams added by hand with add_jam().

All randomness comes from one random.Random seeded with the run's seed, so the same
seed always gives the same traffic. Nothing here touches the global random state.

The graph only needs `adj: dict[u, dict[v, (length_m, base_s)]]`; that is Ryan's
RoadGraph interface, and the fake engine's SyntheticRoadGraph has the same shape.
"""
from __future__ import annotations

import math
import random
from typing import Iterable

RED_PENALTY_S = 8.0          # an emergency unit slows to cross a red or amber junction safely
CHANGE_THRESHOLD = 0.20      # update() reports roads whose congestion moved by more than 20 %
JAM_FACTOR_RANGE = (1.0, 10.0)
JAM_MINUTES_MAX = 240.0
DAY_SCALE = {"weekday": 1.0, "weekend": 0.5}


def bump(h: float, centre: float, width: float) -> float:
    """Half a cosine wave: 1 at the centre hour, 0 at centre +/- width/2."""
    d = abs(h - centre)
    return math.cos(math.pi * d / width) if d < width / 2 else 0.0


class Signal:
    """Moore finite-state machine: RED -> GREEN -> AMBER -> RED, plus an override input.

    The light shown depends only on the state. `override` comes from the green
    corridor: while it is set the signal is held GREEN. When it is released the
    signal carries on cycling from the start of GREEN.
    """

    DURATION: dict[str, float] = {"RED": 30.0, "GREEN": 30.0, "AMBER": 5.0}
    NEXT: dict[str, str] = {"RED": "GREEN", "GREEN": "AMBER", "AMBER": "RED"}
    STATES: tuple[str, ...] = ("RED", "GREEN", "AMBER")

    def __init__(self, node: int, offset: float = 0.0) -> None:
        if offset < 0:
            raise ValueError("signal offset must be >= 0")
        self.node = node
        self.state = "RED"
        self.elapsed = 0.0
        self.override = False
        self.step(offset)                   # junctions start at different points of the cycle

    def set_override(self, on: bool) -> None:
        """Green-corridor request. Turning it on shows GREEN at once."""
        self.override = bool(on)
        if self.override:
            self.state, self.elapsed = "GREEN", 0.0

    def step(self, dt: float) -> None:
        """Advance the timer by dt seconds, changing state as many times as needed."""
        if dt < 0:
            raise ValueError("dt must be >= 0")
        if self.override:                   # held green; timer restarts when released
            self.state, self.elapsed = "GREEN", 0.0
            return
        self.elapsed += dt
        while self.elapsed >= self.DURATION[self.state]:
            self.elapsed -= self.DURATION[self.state]
            self.state = self.NEXT[self.state]


class TrafficModel:
    """Congestion per road, jams and signals for one simulation run."""

    def __init__(self, graph, seed: int, day_type: str = "weekday",
                 jams_per_hour: float = 6.0, n_signals: int = 40) -> None:
        if day_type not in DAY_SCALE:
            raise ValueError(f"day_type must be one of {sorted(DAY_SCALE)}, got {day_type!r}")
        if jams_per_hour < 0:
            raise ValueError("jams_per_hour must be >= 0")
        self.graph = graph
        self.seed = seed
        self.rng = random.Random(seed + 2000)   # private generator: no global random state
        self.day_type = day_type
        self.day_scale = DAY_SCALE[day_type]
        self.edges: list[tuple[int, int]] = sorted((u, v) for u in graph.adj for v in graph.adj[u])
        self._edge_set = set(self.edges)
        self.sensitivity = {e: self.rng.uniform(0.5, 1.5) for e in self.edges}
        self.factor: dict[tuple[int, int], float] = {e: 1.0 for e in self.edges}
        self.jams: dict[tuple[int, int], tuple[float, float]] = {}   # edge -> (factor, end time)
        self.jams_per_hour = jams_per_hour
        self.next_jam: float | None = None
        self.last_t: float | None = None
        self.signals: dict[int, Signal] = self._place_signals(n_signals)

    # ------------------------------------------------------------------ setup
    def _place_signals(self, n_signals: int) -> dict[int, Signal]:
        """Signals at junctions where 3 or more roads leave, chosen with the seeded generator."""
        major = sorted(n for n in self.graph.adj if len(self.graph.adj[n]) >= 3)
        if not major or n_signals <= 0:
            return {}
        chosen = self.rng.sample(major, k=min(n_signals, len(major)))
        return {n: Signal(n, offset=self.rng.uniform(0.0, 65.0)) for n in sorted(chosen)}

    # ------------------------------------------------------------------ congestion
    def rush(self, t: float) -> float:
        """Rush-hour strength at sim time t (before day scaling and road sensitivity)."""
        h = (t / 3600.0) % 24
        return 1.0 * bump(h, 9.0, 4.0) + 1.2 * bump(h, 18.5, 5.0)

    def congestion(self, u: int, v: int, t: float) -> float:
        """Current congestion factor of road (u, v); always >= 1.0.

        The value is the one computed by the last update(t); t is accepted so the
        signature matches the RoadGraph weight function.
        """
        return max(1.0, self.factor.get((u, v), 1.0))

    def update(self, t: float) -> set[tuple[int, int]]:
        """Recompute every road at time t; return the roads that changed by more than 20 %."""
        if self.last_t is not None and t < self.last_t:
            raise ValueError(f"time went backwards: {t} < {self.last_t}")
        dt = 0.0 if self.last_t is None else t - self.last_t
        self.last_t = t
        self._spawn_random_jams(t)
        base = self.rush(t) * self.day_scale
        changed: set[tuple[int, int]] = set()
        for e in self.edges:
            new = 1.0 + base * self.sensitivity[e]
            jam = self.jams.get(e)
            if jam is not None:
                factor, end = jam
                if t < end:
                    new = max(new, factor)
                else:
                    del self.jams[e]            # the jam has cleared
            old = self.factor[e]
            if abs(new - old) / old > CHANGE_THRESHOLD:
                changed.add(e)
            self.factor[e] = max(1.0, new)
        for s in self.signals.values():
            s.step(dt)
        return changed

    def _spawn_random_jams(self, t: float) -> None:
        """Random jams arrive as a Poisson process with jams_per_hour as the rate."""
        if self.jams_per_hour <= 0 or not self.edges:
            return
        mean_gap = 3600.0 / self.jams_per_hour
        if self.next_jam is None:
            self.next_jam = t + self.rng.expovariate(1.0 / mean_gap)
        while t >= self.next_jam:
            e = self.edges[self.rng.randrange(len(self.edges))]
            self.jams[e] = (self.rng.uniform(3.0, 5.0), self.next_jam + self.rng.uniform(600, 1200))
            self.next_jam += self.rng.expovariate(1.0 / mean_gap)

    def add_jam(self, u: int, v: int, factor: float, minutes: float, t: float) -> None:
        """Jam road (u, v) with the given factor for `minutes` from sim time t.

        It shows up as a changed road on the next update(), which is what triggers
        re-routing in the engine.
        """
        if (u, v) not in self._edge_set:
            raise ValueError(f"road ({u}, {v}) is not in the graph")
        lo, hi = JAM_FACTOR_RANGE
        if not lo <= factor <= hi:
            raise ValueError(f"jam factor must be between {lo} and {hi}, got {factor}")
        if not 0 < minutes <= JAM_MINUTES_MAX:
            raise ValueError(f"jam minutes must be in (0, {JAM_MINUTES_MAX}], got {minutes}")
        self.jams[(u, v)] = (float(factor), float(t) + float(minutes) * 60.0)

    def congested_edges(self, min_factor: float = 2.0) -> list[tuple[int, int, float]]:
        """Roads at or above min_factor, as (u, v, factor), in a stable order."""
        return [(u, v, f) for (u, v), f in sorted(self.factor.items()) if f >= min_factor]

    # ------------------------------------------------------------------ signals
    def signal_penalty(self, node: int, t: float) -> float:
        """Extra seconds a unit loses at this junction right now (0 if green or no signal)."""
        s = self.signals.get(node)
        return 0.0 if s is None or s.state == "GREEN" else RED_PENALTY_S

    def preempt(self, nodes: Iterable[int]) -> None:
        """Green-corridor request, sent every tick: hold these junctions green, release the rest."""
        wanted = set(nodes)
        for n, s in self.signals.items():
            s.set_override(n in wanted)

    def signal_states(self) -> list[tuple[int, str]]:
        """(node, state) for every signal, for the snapshot."""
        return [(n, s.state) for n, s in self.signals.items()]


def corridor_nodes(graph, vehicles: Iterable, signals: dict[int, Signal],
                   radius_m: float = 300.0) -> list[int]:
    """Signal junctions within radius_m ahead of every en-route vehicle.

    Ryan's engine has its own version of this; the fake engine uses this one so the
    green corridor can be shown and tested without his code.
    """
    nodes: list[int] = []
    for v in vehicles:
        if v.status != "en_route":
            continue
        dist = 0.0
        ahead = v.path[v.path_index:]
        for a, b in zip(ahead, ahead[1:]):
            dist += graph.adj[a][b][0]
            if dist > radius_m:
                break
            if b in signals:
                nodes.append(b)
    return nodes
