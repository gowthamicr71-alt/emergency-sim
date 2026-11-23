"""Fail if SQL is built with f-strings or %-formatting.

This is a simple, readable guard used by pre-commit and CI (docs/SECURITY.md,
"Injection"). All SQL must use the SQLAlchemy ORM or ``text()`` with bound
parameters such as ``:incident_id``.

Usage:
    python scripts/check_sql_formatting.py [FILE ...]
With no arguments it scans the core, sim, db, server and scripts folders.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

# SQL keywords that suggest a string is a query.
_SQL_WORDS = r"(SELECT|INSERT|UPDATE|DELETE|CREATE|DROP|ALTER|WHERE|FROM)\b"

# Text inside one string literal: anything except a quote character.
_IN_STR = r"""[^"']*"""

# 1) f-string that contains SQL and a {placeholder}:  f"SELECT ... {x}"
_FSTRING_SQL = re.compile(r"""\bf["']""" + _IN_STR + _SQL_WORDS + _IN_STR + r"\{", re.IGNORECASE)
# 2) %-formatting applied to a SQL string:  "SELECT ... %s" % x
_PERCENT_SQL = re.compile(
    r"""["']""" + _IN_STR + _SQL_WORDS + _IN_STR + r"""%[sd]["']\s*%""", re.IGNORECASE
)
# 3) .format() on a SQL string:  "SELECT ... {}".format(x)
_FORMAT_SQL = re.compile(
    r"""["']""" + _IN_STR + _SQL_WORDS + _IN_STR + r"""\{[^"']*["']\.format\(""", re.IGNORECASE
)

_PATTERNS = (_FSTRING_SQL, _PERCENT_SQL, _FORMAT_SQL)
_DEFAULT_DIRS = ("core", "sim", "db", "server", "scripts")


def find_violations(path: Path) -> list[str]:
    """Return 'file:line: text' strings for every suspicious SQL line in ``path``."""
    problems: list[str] = []
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if any(pattern.search(line) for pattern in _PATTERNS):
            problems.append(f"{path}:{number}: {line.strip()}")
    return problems


def main(argv: list[str]) -> int:
    """Scan the given files (or default folders) and return a process exit code."""
    if argv:
        files = [Path(arg) for arg in argv if arg.endswith(".py")]
    else:
        files = [p for d in _DEFAULT_DIRS if Path(d).is_dir() for p in Path(d).rglob("*.py")]

    this_file = Path(__file__).resolve()
    problems: list[str] = []
    for file in files:
        if file.resolve() == this_file:  # this file contains the patterns themselves
            continue
        problems.extend(find_violations(file))

    for problem in problems:
        print(f"String-formatted SQL is forbidden: {problem}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
