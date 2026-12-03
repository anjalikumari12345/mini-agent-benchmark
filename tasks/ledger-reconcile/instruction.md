Finance has a bank statement at `data/bank.csv` and an accounting ledger at `data/ledger.csv`. They need to know which entries do not have a partner in the other file.

Write a program `out/reconcile.py` that is run as:

    python3 out/reconcile.py BANK_CSV LEDGER_CSV OUT_CSV

It matches bank rows to ledger rows and writes every unmatched row to `OUT_CSV`. The two file formats differ, and the matching procedure and the output format are specified in `docs/rules.md`. The order in which rows are matched changes the result, so follow the procedure exactly.

Also run your program on the two shipped files and leave the result at `out/unmatched.csv`.

Your program will be tested on other files in the same formats. Use only the Python standard library. Do not change anything under `data/` or `docs/`.
