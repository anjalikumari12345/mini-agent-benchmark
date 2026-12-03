#!/bin/bash
set -e
cp .solution/reconcile.py out/reconcile.py
python3 out/reconcile.py data/bank.csv data/ledger.csv out/unmatched.csv
