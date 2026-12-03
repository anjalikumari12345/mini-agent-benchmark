#!/bin/bash
set -e
cp .solution/migrate.py out/migrate.py
env -u MB_ENV -u MB_POOL -u MB_DBHOST -u MB_WAVE python3 out/migrate.py data/legacy.ini out/config.json
