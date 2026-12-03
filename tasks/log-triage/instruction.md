The directory `data/logs` holds web server access logs, including rotated and compressed files. Operations needs a summary of them.

Write a program `out/triage.py` that is run as:

    python3 out/triage.py LOG_DIR REPORT_JSON

It reads the logs in `LOG_DIR` and writes the summary to `REPORT_JSON` as JSON. The exact log format, which lines count, and the definition of every field in the report are in `docs/format.md`. Follow that document exactly.

Also run your program on `data/logs` and leave the result at `out/report.json`.

Your program will be tested on other log directories, so it must implement the rules, not reproduce the numbers for the shipped logs. Use only the Python standard library. Do not change anything under `data/` or `docs/`.
