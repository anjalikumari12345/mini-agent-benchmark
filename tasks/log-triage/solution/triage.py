"""Reference solution: summarise web access logs. Usage: triage.py LOG_DIR REPORT_JSON"""
import gzip
import json
import math
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

LINE = re.compile(r'^(\S+) (\S+) "([A-Z]+) (\S+) HTTP/1\.[01]" (\d{3}) (\d+) (\d+)$')


def read_lines(log_dir):
    for f in sorted(Path(log_dir).iterdir()):
        if not f.is_file() or not f.name.startswith("access.log"):
            continue
        opener = gzip.open if f.name.endswith(".gz") else open
        with opener(f, "rt", encoding="utf-8") as fh:
            yield from fh


def triage(log_dir):
    total = malformed = errors = 0
    by_ip, times, per_path = Counter(), [], defaultdict(list)
    for raw in read_lines(log_dir):
        line = raw.strip()
        if not line:
            continue
        m = LINE.match(line)
        if not m:
            malformed += 1
            continue
        ip, _, _, target, status, _, ms = m.groups()
        path = target.split("?", 1)[0]
        if path == "/healthz":
            continue
        total += 1
        times.append(int(ms))
        per_path[path].append(int(ms))
        if 500 <= int(status) <= 599:
            errors += 1
            by_ip[ip] += 1

    top = sorted(by_ip.items(), key=lambda kv: (-kv[1], kv[0]))[:3]
    busy = {p: sum(v) / len(v) for p, v in per_path.items() if len(v) >= 20}
    slowest = min(busy, key=lambda p: (-busy[p], p)) if busy else None
    p95 = sorted(times)[math.ceil(0.95 * len(times)) - 1] if times else None
    return {
        "total_requests": total,
        "malformed_lines": malformed,
        "server_errors": errors,
        "top_error_ips": [{"ip": ip, "errors": n} for ip, n in top],
        "slowest_path": slowest,
        "p95_ms": p95,
    }


if __name__ == "__main__":
    report = triage(sys.argv[1])
    Path(sys.argv[2]).write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
