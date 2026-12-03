"""Reference solution: next run time of a cron expression.
Usage: nextrun.py "EXPR" "YYYY-MM-DDTHH:MM"   (exit 2 = invalid input, 3 = never runs)"""
import sys
from datetime import datetime, timedelta

RANGES = [(0, 59), (0, 23), (1, 31), (1, 12), (0, 7)]      # minute hour day-of-month month day-of-week
HORIZON_DAYS = 366 * 8


class CronError(Exception):
    pass


def parse_field(text, low, high):
    values = set()
    for part in text.split(","):
        body, _, step_text = part.partition("/")
        if "/" in part and not step_text.isdigit():
            raise CronError(f"bad step in {part!r}")
        step = int(step_text) if step_text else 1
        if step < 1:
            raise CronError(f"step must be at least 1 in {part!r}")
        if body == "*":
            start, end = low, high
        elif "-" in body:
            a, _, b = body.partition("-")
            if not (a.isdigit() and b.isdigit()):
                raise CronError(f"bad range {part!r}")
            start, end = int(a), int(b)
        else:
            if not body.isdigit():
                raise CronError(f"bad value {part!r}")
            start = int(body)
            end = high if step_text else start            # "5/15" means from 5 to the maximum
        if not (low <= start <= end <= high):
            raise CronError(f"out of range: {part!r}")
        values.update(range(start, end + 1, step))
    return values


def parse(expr):
    fields = expr.split()
    if len(fields) != 5:
        raise CronError("expected 5 fields")
    minute, hour, dom, month, dow = (parse_field(f, lo, hi) for f, (lo, hi) in zip(fields, RANGES))
    dow = {d % 7 for d in dow}                             # 7 is also Sunday
    return minute, hour, dom, month, dow, fields[2] == "*", fields[4] == "*"


def day_matches(day, dom, month, dow, dom_any, dow_any):
    if day.month not in month:
        return False
    in_dom, in_dow = day.day in dom, (day.isoweekday() % 7) in dow
    if dom_any and dow_any:
        return True
    if dom_any:
        return in_dow
    if dow_any:
        return in_dom
    return in_dom or in_dow                                # both restricted: either may match


def next_run(expr, after):
    minute, hour, dom, month, dow, dom_any, dow_any = parse(expr)
    day = after.replace(hour=0, minute=0, second=0, microsecond=0)
    for _ in range(HORIZON_DAYS):
        if day_matches(day, dom, month, dow, dom_any, dow_any):
            for h in sorted(hour):
                for m in sorted(minute):
                    candidate = day.replace(hour=h, minute=m)
                    if candidate > after:
                        return candidate
        day += timedelta(days=1)
    return None


if __name__ == "__main__":
    try:
        if len(sys.argv) != 3:
            raise CronError("usage: nextrun.py EXPR START")
        try:
            start = datetime.strptime(sys.argv[2], "%Y-%m-%dT%H:%M")
        except ValueError:
            raise CronError("START must be YYYY-MM-DDTHH:MM")
        found = next_run(sys.argv[1], start)
    except CronError as e:
        print(f"error: {e}", file=sys.stderr)
        sys.exit(2)
    if found is None:
        print("error: the expression never runs", file=sys.stderr)
        sys.exit(3)
    print(found.strftime("%Y-%m-%dT%H:%M"))
