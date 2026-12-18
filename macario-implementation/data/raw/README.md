# Raw source data (not in the repository)

`opencity_signal_pdfs/` held the Bengaluru Traffic Police signal-timing PDFs used for the signal-timing
tables and `docs/SIGNAL_JUNCTION_INVENTORY.md`. They are **not committed**, because their licence has not
been confirmed.

Get them from OpenCity: https://data.opencity.in/dataset/bengaluru-city-traffic-signal-data
and save them as `macario-implementation/data/raw/opencity_signal_pdfs/*.pdf` if you need to re-check a
transcription. The dashboard and the tests do not need them.
