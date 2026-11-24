"""Fail if SQL is built by formatting or joining strings.

This is a simple guard used by pre-commit and CI (docs/SECURITY.md,
"Injection"). All SQL must use the SQLAlchemy ORM or ``text()`` with bound
parameters such as ``:incident_id``.

The file is parsed with Python's own ``ast`` module, so a whole string is
checked even when it spans several lines or contains quote characters. The
check is deliberately simple: it does not follow variables, so bandit (rule
B608) runs as a second, independent check.

Usage:
    python scripts/check_sql_formatting.py [FILE ...]
With no arguments it scans the core, sim, db, server and scripts folders.
"""

from __future__ import annotations

import ast
import re
import sys
from pathlib import Path

# Phrases that mark a string as SQL. Single words such as FROM or UPDATE are
# not enough, because they also appear in ordinary English messages.
_LOOKS_LIKE_SQL = re.compile(
    r"\bSELECT\b.+\bFROM\b"
    r"|\bINSERT\s+INTO\b"
    r"|\bUPDATE\b.+\bSET\b"
    r"|\bDELETE\s+FROM\b"
    r"|\b(CREATE|DROP|ALTER)\s+(TABLE|VIEW|INDEX|TRIGGER|FUNCTION|ROLE|DATABASE)\b",
    re.IGNORECASE | re.DOTALL,
)
_DEFAULT_DIRS = ("core", "sim", "db", "server", "scripts")


def _constant_text(node: ast.AST) -> str:
    """Join every piece of fixed string text found inside ``node``."""
    return " ".join(
        child.value
        for child in ast.walk(node)
        if isinstance(child, ast.Constant) and isinstance(child.value, str)
    )


def _is_formatted_string(node: ast.AST) -> bool:
    """Return True if ``node`` builds a string from changeable parts."""
    if isinstance(node, ast.JoinedStr):  # f"... {x} ..."
        return any(isinstance(part, ast.FormattedValue) for part in node.values)
    if isinstance(node, ast.BinOp):  # "..." % x   or   "..." + x
        return isinstance(node.op, (ast.Mod, ast.Add))
    return (  # "...".format(x)
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr == "format"
    )


def find_violations(path: Path) -> list[str]:
    """Return 'file:line: code' strings for every formatted SQL string in ``path``."""
    source = path.read_text(encoding="utf-8")
    lines = source.splitlines()
    bad_lines = {
        node.lineno
        for node in ast.walk(ast.parse(source, filename=str(path)))
        if isinstance(node, (ast.JoinedStr, ast.BinOp, ast.Call))
        and _is_formatted_string(node)
        and _LOOKS_LIKE_SQL.search(_constant_text(node))
    }
    return [f"{path}:{number}: {lines[number - 1].strip()}" for number in sorted(bad_lines)]


def main(argv: list[str]) -> int:
    """Scan the given files (or default folders) and return a process exit code."""
    if argv:
        files = [Path(arg) for arg in argv if arg.endswith(".py")]
    else:
        files = [p for d in _DEFAULT_DIRS if Path(d).is_dir() for p in Path(d).rglob("*.py")]

    problems = [problem for file in files for problem in find_violations(file)]
    for problem in problems:
        print(f"String-formatted SQL is forbidden: {problem}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
