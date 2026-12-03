# Security checklist

Each requirement from the project brief, how it is enforced, and its status.
Status: ⬜ planned · 🟡 partial · ✅ done (with test / tool that proves it).

| # | Requirement | How it is enforced | Milestone | Status |
|---|---|---|---|---|
| 1 | No secrets in code or Git | `.env` git-ignored; `.env.example` has placeholders only; `detect-secrets` pre-commit hook + `.secrets.baseline` | M0 | ✅ |
| 2 | Required secrets validated at start-up | `server/config.py` rejects missing / `CHANGE_ME` / short (< 32 bytes) `JWT_SECRET` | M7 | ⬜ |
| 3 | Argon2id password hashing, no user enumeration | `server/auth.py`: Argon2id (RFC 9106 settings), salted, damaged hash = wrong password; strength rules; generic login message still to come | M5/M7 | 🟡 |
| 4 | JWT HS256, ≤ 30 min expiry, claims validated, `none` rejected | `server/auth.py`, `algorithms=["HS256"]` fixed | M7 | ⬜ |
| 5 | Role-based access on every non-public route | FastAPI dependency; 401/403 tests per route | M7 | ⬜ |
| 6 | Strict input validation | Pydantic v2, `extra="forbid"`, bounds, enums, bbox check | M7 | ⬜ |
| 7 | No SQL injection | all queries in `db/repository.py` via ORM / expression language (bound parameters; test with `' OR '1'='1`); `scripts/check_sql_formatting.py` in pre-commit + CI; bandit B608 | M0/M5 | ✅ |
| 8 | Rate limiting | slowapi per-IP limits on login and writes | M7 | ⬜ |
| 9 | Request size limits | 16 KB body cap, pagination cap 200, WS message size + per-client queue cap | M7 | ⬜ |
| 10 | CORS allowlist | `CORS_ORIGINS` from env, no `*` with credentials | M7 | ⬜ |
| 11 | No internals in error responses | `server/errors.py` generic 500 with request ID only | M7 | ⬜ |
| 12 | Debug off, Swagger only when `ENV=dev` | app factory | M7 | ⬜ |
| 13 | Concurrency safety | two locks with a documented ordering rule; no I/O or route search under the units lock (engine too, tested); 60-thread race test (`tests/integration/test_race.py`); clock thread reports a crashed tick in `clock.error` and stops (`tests/unit/test_clock.py`) | M4/M6 | ✅ |
| 14 | Pinned dependencies, no known CVEs | exact `==` pins; `pip-audit` in CI | M0 | ✅ |
| 15 | Static analysis clean | `bandit -ll` in CI | M0 | ✅ |
| 16 | Safe file paths | map cache has a fixed name inside `data/` (`sim/loader.py`, tested); log path inside `logs/` still to come | M2/M7 | 🟡 |
| 17 | Least exposure | binds `127.0.0.1` unless `HOST` set; README LAN warning | M7/M8 | 🟡 |

## Database

- The app connects as `dispatch_app`, which owns only its two databases and is not a superuser.
- Database URLs and `ADMIN_PASSWORD` come only from the environment / `.env`, held as
  `SecretStr` so they are not printed by accident.
- `db/seed.py` refuses a missing or weak admin password before writing anything.
- The integration tests refuse to wipe any database whose name does not end in `_test`.

## Accepted pip-audit findings

None.
