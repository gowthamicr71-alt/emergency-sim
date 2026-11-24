# Bug log

Every bug fixed follows the protocol: failing test → root cause → fix → full suite green.

| Date | Symptom | Root cause | Fix | Test |
|---|---|---|---|---|
| 2026-11-24 | SQL guard missed triple-quoted, multi-line, quoted and `+`-joined SQL, and flagged plain English such as "route from A" | It matched raw text one line at a time and stopped at any quote character, so it never saw a whole string | Parse the file with `ast` and check complete string expressions for SQL phrases | `test_guard_flags_multiline_quoted_and_concatenated_sql`, `test_guard_ignores_plain_english_containing_sql_words` |
| 2026-11-24 | Pinned requirements did not install on Python 3.11 | Pins were chosen from a Python 3.12 environment; osmnx 2.2.0 needs 3.12 or newer, and numpy and networkx were also newer than the 3.11 resolution allows | Pin osmnx 2.1.2, numpy 2.4.6, networkx 3.6.1 | `pip install --dry-run --python-version 3.11` failed before and passes after; CI 3.11 job guards it |
