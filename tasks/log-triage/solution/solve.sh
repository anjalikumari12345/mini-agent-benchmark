#!/bin/bash
# Reference solution: install the program and produce the report.
set -e
cp .solution/triage.py out/triage.py
python3 out/triage.py data/logs out/report.json
