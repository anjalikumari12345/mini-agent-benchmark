A service is moving from a legacy `.ini` configuration to JSON. The old file is at `data/legacy.ini`.

Write a program `out/migrate.py` that is run as:

    python3 out/migrate.py IN.ini OUT.json

It converts one legacy file to the new JSON form. `docs/schema.md` defines how the INI file is read, which sections and keys are renamed, how variables are expanded, which keys are typed, and what must happen on an error. Follow it exactly: several rules interact, for example a renamed key takes the type of its new name.

Also run your program on `data/legacy.ini`, with none of the `MB_*` environment variables set, and leave the result at `out/config.json`.

Your program will be tested on other files, with different environment variables, and on files that contain errors. Use only the Python standard library. Do not change anything under `data/` or `docs/`.
