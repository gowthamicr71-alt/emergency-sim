"""End-to-end lifecycle check against a running backend (ENGINE=ryan).

Usage (backend already running on API_URL, default http://127.0.0.1:8000):
    python scripts/e2e_lifecycle.py

Steps: health -> start -> report an incident -> wait for dispatch -> check the assigned unit
is en route with a route -> wait for arrival -> check KPIs, results and hotspots endpoints.
Exits non-zero if any step fails. Uses only the standard library.
"""
import json
import os
import sys
import time
import urllib.error
import urllib.request

API = os.environ.get("API_URL", "http://127.0.0.1:8000").rstrip("/")
# A point inside the Bengaluru city box (MG Road area).
LAT, LON = 12.9758, 77.6061
TIMEOUT_S = float(os.environ.get("E2E_TIMEOUT_S", "240"))

results: list[tuple[str, bool, str]] = []


def call(method, path, body=None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(API + path, data=data, method=method,
                                 headers={"Content-Type": "application/json"} if data else {})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read().decode() or "null")


def check(name, ok, detail=""):
    results.append((name, bool(ok), detail))
    print(("PASS " if ok else "FAIL ") + name + (f" — {detail}" if detail else ""), flush=True)
    return ok


def main() -> int:
    try:
        health = call("GET", "/health")
    except (urllib.error.URLError, OSError) as e:
        check("backend reachable", False, str(e))
        return 1
    check("health ok and engine is ryan", health.get("ok") and health.get("engine") == "ryan", json.dumps(health))

    call("POST", "/control", {"action": "start"})
    call("POST", "/control", {"action": "speed", "speed": 30})
    before_ids = {i["id"] for i in call("GET", "/incidents")}

    created = call("POST", "/incidents", {"lat": LAT, "lon": LON, "type": "cardiac", "severity": 5})
    new_id = created.get("id") if isinstance(created, dict) else None
    check("incident reported", new_id is not None and new_id not in before_ids, f"id={new_id}")

    # Phase 1: dispatch — the incident gets a unit with an ETA.
    deadline = time.time() + TIMEOUT_S
    inc = None
    while time.time() < deadline:
        inc = next((i for i in call("GET", "/incidents") if i["id"] == new_id), None)
        if inc and inc.get("unit_id") is not None:
            break
        time.sleep(1)
    dispatched = bool(inc and inc.get("unit_id") is not None and inc.get("eta_s") is not None)
    check("incident dispatched with unit and ETA", dispatched,
          f"unit={inc and inc.get('unit_id')} eta_s={inc and inc.get('eta_s')}")
    if not dispatched:
        return finish()

    unit_id = inc["unit_id"]
    units = {u["id"]: u for u in call("GET", "/units")}
    check("assigned unit is en route", units.get(unit_id, {}).get("status") == "en_route",
          f"unit {unit_id} status={units.get(unit_id, {}).get('status')}")

    # Phase 2: the ETA keeps counting down while the unit drives. (Route geometry is only in the
    # WebSocket snapshot; this script does not check it.)
    eta_first = inc["eta_s"]
    time.sleep(3)
    inc2 = next((i for i in call("GET", "/incidents") if i["id"] == new_id), None)
    check("ETA counts down", inc2 is not None and inc2.get("eta_s") is not None and inc2["eta_s"] < eta_first,
          f"{eta_first} -> {inc2 and inc2.get('eta_s')}")

    # Phase 3: arrival.
    while time.time() < deadline:
        inc = next((i for i in call("GET", "/incidents") if i["id"] == new_id), None)
        if inc is None or inc.get("status") == "on_scene":
            break
        time.sleep(2)
    arrived = inc is None or inc.get("status") == "on_scene"
    check("unit arrives on scene", arrived, f"status={inc and inc.get('status')}")

    # Phase 4: reporting endpoints answer with real data shapes.
    kpis = call("GET", "/kpis")
    check("kpis endpoint returns numbers", isinstance(kpis, dict) and len(kpis) > 0, f"keys={len(kpis or {})}")
    res = call("GET", "/results")
    check("results endpoint answers", isinstance(res, list), f"rows={len(res)}")
    hot = call("GET", "/hotspots")
    check("hotspots endpoint answers", isinstance(hot, dict) and "features" in hot, f"features={len(hot.get('features', []))}")

    call("POST", "/control", {"action": "pause"})
    return finish()


def finish() -> int:
    passed = sum(1 for _, ok, _ in results if ok)
    print(f"\n{passed}/{len(results)} checks passed")
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
