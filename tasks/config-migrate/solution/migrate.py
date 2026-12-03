"""Reference solution: convert a legacy INI file to JSON. Usage: migrate.py IN.ini OUT.json"""
import json
import os
import re
import sys

INT_KEYS = {"port", "timeout", "workers", "pool_size"}
BOOL_KEYS = {"debug", "tls", "enabled"}
LIST_KEYS = {"hosts", "tags", "allowed_origins"}
TRUE, FALSE = {"yes", "true", "on", "1"}, {"no", "false", "off", "0"}
VAR = re.compile(r"\$\{([A-Za-z_][A-Za-z0-9_]*)(?::-([^}]*))?\}")


class ConfigError(Exception):
    pass


def expand(value):
    def sub(m):
        name, default = m.group(1), m.group(2)
        current = os.environ.get(name, "")
        if default is None:
            return current
        return current if current else default
    return VAR.sub(sub, value)


def convert(key, value):
    if key in INT_KEYS:
        if not re.fullmatch(r"-?\d+", value):
            raise ConfigError(f"{key}: not an integer: {value!r}")
        return int(value)
    if key in BOOL_KEYS:
        low = value.lower()
        if low in TRUE:
            return True
        if low in FALSE:
            return False
        raise ConfigError(f"{key}: not a boolean: {value!r}")
    if key in LIST_KEYS:
        return [part.strip() for part in value.split(",") if part.strip()]
    return value


def migrate(text):
    out, section = {}, "global"
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line[0] in "#;":
            continue
        if line.startswith("[") and line.endswith("]"):
            section = line[1:-1].strip().lower()
            if section == "db":
                section = "database"
            out.setdefault(section, {})
            continue
        if "=" not in line:
            raise ConfigError(f"not a key = value line: {raw!r}")
        key, value = (part.strip() for part in line.split("=", 1))
        key = key.lower()
        if key == "hostname":
            key = "host"
        elif key == "listen_port" and section == "server":
            key = "port"
        out.setdefault(section, {})[key] = convert(key, expand(value))
    return out


if __name__ == "__main__":
    try:
        with open(sys.argv[1], encoding="utf-8") as fh:
            result = migrate(fh.read())
    except ConfigError as e:
        print(f"error: {e}", file=sys.stderr)
        sys.exit(2)
    with open(sys.argv[2], "w", encoding="utf-8") as fh:
        json.dump(result, fh, indent=2, sort_keys=True)
        fh.write("\n")
