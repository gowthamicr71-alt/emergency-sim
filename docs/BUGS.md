# Bug log

Every bug fixed follows the protocol: failing test → root cause → fix → full suite green.

| Date | Symptom | Root cause | Fix | Test |
|---|---|---|---|---|
| 2026-11-24 | SQL guard missed triple-quoted, multi-line, quoted and `+`-joined SQL, and flagged plain English such as "route from A" | It matched raw text one line at a time and stopped at any quote character, so it never saw a whole string | Parse the file with `ast` and check complete string expressions for SQL phrases | `test_guard_flags_multiline_quoted_and_concatenated_sql`, `test_guard_ignores_plain_english_containing_sql_words` |
