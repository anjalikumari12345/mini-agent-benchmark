The scheduling team needs a command-line tool that answers one question: given a cron expression and a point in time, when does the expression next run?

Write a program `out/nextrun.py` that is run as:

    python3 out/nextrun.py "EXPR" "START"

and prints the first run time strictly after START. The supported expression syntax, the rule for combining day of month with day of week, the output format, and the required exit status for invalid input and for expressions that never run are all defined in `docs/cron.md`. A few worked examples are in `docs/examples.txt`.

This dialect differs from some cron implementations in small ways, so follow `docs/cron.md` and not your memory of cron. The tool will be tested on many expressions that are not in the examples, including invalid ones. It must answer each call within a few seconds.

Use only the Python standard library, with no third-party cron packages. Do not change anything under `docs/`.
