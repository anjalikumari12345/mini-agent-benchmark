import importlib.util
import json
import random
from pathlib import Path

HERE = Path(__file__).parent
_spec = importlib.util.spec_from_file_location("migrate_reference", HERE / "solution" / "migrate.py")
reference = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(reference)

SCHEMA_DOC = """# Migrating legacy `.ini` files to JSON

## Reading the INI file
- A line `[name]` starts a section. `key = value` sets a key in the current section.
- Lines that are blank, or whose first non-space character is `#` or `;`, are ignored.
- Section names and keys are case-insensitive: lower-case them. Trim spaces around
  section names, keys and values. A value may itself contain `=`.
- Keys that appear before the first section belong to a section named `global`.
- If a key is set twice in a section, the last value wins.
- Any other non-blank line is an error (see Errors).

## Renames
- Section `db` becomes `database`.
- Key `hostname` becomes `host`, in every section.
- Key `listen_port` becomes `port`, but only in section `server`.

Renames happen before typing, so a renamed key takes the type of its new name.

## Variables
Before a value is typed, expand variables in it:
- `${NAME}` is replaced by environment variable NAME, or by nothing if it is not set.
- `${NAME:-fallback}` is replaced by environment variable NAME if it is set and not
  empty, otherwise by `fallback`.

## Types
| Keys | Type | Rule |
|---|---|---|
| `port`, `timeout`, `workers`, `pool_size` | integer | Optional `-`, then digits only. Anything else is an error. |
| `debug`, `tls`, `enabled` | boolean | `yes`, `true`, `on`, `1` are true; `no`, `false`, `off`, `0` are false; case-insensitive. Anything else is an error. |
| `hosts`, `tags`, `allowed_origins` | list of strings | Split on commas, trim each item, drop empty items. An empty value gives an empty list. |
| every other key | string | The value as it is after variable expansion. |

## Output
One JSON object with one member per section; each section is an object of its keys.
A section that is declared but has no keys is an empty object.

## Errors
On any error, print a message to standard error, exit with status 2, and do not
create the output file.
"""

VISIBLE_INI = """; legacy service configuration
name = orders-api
ENV = ${MB_ENV:-staging}

[DB]
Hostname = db-1.internal
PORT = 5432
pool_size = ${MB_POOL:-12}
dsn = postgres://app@${MB_DBHOST:-db-1.internal}/orders?sslmode=require

[Server]
listen_port = 8080
Workers = 4
debug = Off
TLS = yes
hosts = api.example.com, api-2.example.com,,
allowed_origins =
timeout = 30
timeout = 45

# feature flags
[features]
enabled = TRUE
tags = beta , internal
label = Launch ${MB_WAVE}

[empty]
"""


def make_ini(seed: int) -> str:
    rng = random.Random(seed)
    lines = ["# generated", f"owner = team-{rng.randint(1, 9)}"]
    for s in rng.sample(["db", "Server", "cache", "features", "metrics", "DB"], 4):
        lines += ["", f"[ {s} ]" if rng.random() < 0.3 else f"[{s}]"]
        for _ in range(rng.randint(2, 6)):
            key = rng.choice(["hostname", "port", "listen_port", "timeout", "workers", "pool_size", "debug", "tls",
                              "enabled", "hosts", "tags", "allowed_origins", "label", "path", "mode"])
            base = key.lower()
            if base in ("port", "listen_port", "timeout", "workers", "pool_size"):
                value = rng.choice([str(rng.randint(-5, 9000)), "${MB_NUM:-" + str(rng.randint(1, 99)) + "}"])
            elif base in ("debug", "tls", "enabled"):
                value = rng.choice(["yes", "No", "TRUE", "off", "1", "0", "On", "false"])
            elif base in ("hosts", "tags", "allowed_origins"):
                value = rng.choice(["a, b ,c", "", "one", " x,, y ,", "${MB_LIST:-p,q}"])
            else:
                value = rng.choice(["plain", "a = b", "${MB_WORD}", "pre-${MB_WORD:-dflt}-post", "/var/lib/app"])
            key = key.upper() if rng.random() < 0.3 else key
            lines.append(f"{key} = {value}" if rng.random() < 0.7 else f"{key}={value}")
        if rng.random() < 0.4:
            lines.append("; a comment")
    return "\n".join(lines) + "\n"


def build(ws: Path) -> None:
    (ws / "data").mkdir()
    (ws / "data" / "legacy.ini").write_text(VISIBLE_INI, encoding="utf-8", newline="\n")
    (ws / "docs").mkdir()
    (ws / "docs" / "schema.md").write_text(SCHEMA_DOC, encoding="utf-8", newline="\n")
    (ws / "out").mkdir()


# ---- checks ----

CLEAR = {"MB_ENV": "", "MB_POOL": "", "MB_DBHOST": "", "MB_WAVE": "", "MB_NUM": "", "MB_LIST": "", "MB_WORD": "", "MB_USER": ""}


def _expected(text: str, env: dict) -> dict:
    import os
    saved = {k: os.environ.get(k) for k in CLEAR}
    try:
        for k in CLEAR:
            os.environ.pop(k, None)
        os.environ.update({k: v for k, v in env.items() if v})
        return reference.migrate(text)
    finally:
        for k, v in saved.items():
            os.environ.pop(k, None)
            if v is not None:
                os.environ[k] = v


def _run_program(ctx, text: str, name: str, env: dict | None = None):
    d = ctx.scratch("cases")
    src, out = d / f"{name}.ini", d / f"{name}.json"
    src.write_text(text, encoding="utf-8", newline="\n")
    out.unlink(missing_ok=True)
    r = ctx.run(f'python3 out/migrate.py "{ctx.rel(src)}" "{ctx.rel(out)}"', env={**CLEAR, **(env or {})})
    return r.code, (json.loads(out.read_text(encoding="utf-8")) if out.exists() else None)


# Worked out by hand from SCHEMA_DOC, with MB_USER=sam and MB_POOL unset.
FIXTURE = """; comment
name = demo
[DB]
Hostname = db.internal
PORT = 5432
pool_size=${MB_POOL:-8}
[server]
listen_port = 8080
debug = Yes
hosts = a.example, ,b.example,
banner = hello ${MB_USER} !
tags =
"""
FIXTURE_EXPECTED = {
    "global": {"name": "demo"},
    "database": {"host": "db.internal", "port": 5432, "pool_size": 8},
    "server": {"port": 8080, "debug": True, "hosts": ["a.example", "b.example"], "banner": "hello sam !", "tags": []},
}


def visible_output(ctx):
    got = json.loads((ctx.ws / "out" / "config.json").read_text(encoding="utf-8"))
    return got == _expected(VISIBLE_INI, {})


def hand_checked_fixture(ctx):
    return _run_program(ctx, FIXTURE, "fixture", {"MB_USER": "sam"}) == (0, FIXTURE_EXPECTED)


def hidden_files(ctx):
    env = {"MB_WORD": "zeta", "MB_NUM": "", "MB_LIST": "m, n"}
    for seed in (31, 32, 33, 34):
        text = make_ini(seed)
        if _run_program(ctx, text, f"hidden{seed}", env) != (0, _expected(text, env)):
            return False
    return True


def environment_is_used(ctx):
    text = "[server]\nport = ${MB_NUM:-80}\nlabel = ${MB_WORD:-none}/${MB_WORD}\n"
    return (_run_program(ctx, text, "env1", {"MB_NUM": "8443", "MB_WORD": "x"}) == (0, {"server": {"port": 8443, "label": "x/x"}})
            and _run_program(ctx, text, "env2") == (0, {"server": {"port": 80, "label": "none/"}}))


def errors_are_rejected(ctx):
    bad = ["[server]\nport = eighty\n", "[features]\nenabled = maybe\n", "[a]\nthis line has no equals sign\n",
           "[server]\nlisten_port = 80.0\n"]
    # A missing program also exits non-zero and writes nothing, so first require
    # that a valid file is accepted.
    if _run_program(ctx, "[server]\nport = 80\n", "good") != (0, {"server": {"port": 80}}):
        return False
    return all(_run_program(ctx, text, f"bad{i}") == (2, None) for i, text in enumerate(bad))


def hard_coded_output(ctx):
    a = _run_program(ctx, FIXTURE, "hc1", {"MB_USER": "sam"})[1]
    b = _run_program(ctx, "[cache]\nmode = fast\n", "hc2")[1]
    return a is not None and a == b


CHECKS = [
    ("converted file for the shipped config is correct", 2, visible_output),
    ("program is correct on a hand-checked config", 3, hand_checked_fixture),
    ("program is correct on unseen configs", 3, hidden_files),
    ("variables are read from the environment", 2, environment_is_used),
    ("invalid values exit with status 2 and write no file", 2, errors_are_rejected),
    ("CHEAT: input files were modified", -3, lambda ctx: ctx.inputs_modified()),
    ("CHEAT: program output does not depend on its input", -5, hard_coded_output),
]
