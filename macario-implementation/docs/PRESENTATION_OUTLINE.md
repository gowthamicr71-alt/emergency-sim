# Presentation outline — Macario's part (about 6 minutes, 7 slides)

1. **My role** — traffic, signals, the server and the dashboard: everything between Ryan's engine and
   the user's screen. One architecture picture (docs/ARCHITECTURE.md).
2. **Entities and OOP** — the abstract `Vehicle` with three subclasses (class diagram). The lifecycle
   state machine, and why a failed check leaves the unit unchanged.
3. **Traffic model** — the rush-hour formula (half-cosine peaks at 09:00 and 18:30; weekends at half
   strength). Random and manual jams. The "> 20 % change" signal that drives re-routing. Seeded, so
   it is reproducible.
4. **Traffic signals** — the Moore FSM diagram: RED 30 s, GREEN 30 s, AMBER 5 s, plus an override.
   The green corridor about 300 m ahead of en-route units.
5. **Server** — the REST and WebSocket table. The async design (no locks needed). Slow clients are
   dropped. The engine is chosen by configuration (fake engine during development).
6. **Live demo** — follow DEMO_CHECKLIST.md steps 2–8.
7. **Testing and honesty** — test count and what it covers (TESTING.md). Contract tests keep the
   snapshot shape fixed between teammates. Limitations: synthetic grid and illustrative stations in
   this folder; the fake engine is not the real dispatcher.

Likely viva questions to prepare:
* Why is `status` a read-only property, and what happens on an illegal transition?
* Why `async def` handlers rather than `def`?
* How does the traffic model stay reproducible?
* How would you load-test the WebSocket (tools/LoadTester.java)?
* What changes when Ryan's engine replaces the fake one? (One environment variable plus the contract
  tests.)
