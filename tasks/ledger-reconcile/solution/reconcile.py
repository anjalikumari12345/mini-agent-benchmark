"""Reference solution: reconcile a bank statement with a ledger.
Usage: reconcile.py BANK_CSV LEDGER_CSV OUT_CSV"""
import csv
import sys
from datetime import date, datetime
from decimal import Decimal


def paise(text):
    return int((Decimal(text.replace(",", "").strip()) * 100).to_integral_value())


def read_rows(path):
    """Rows as dicts with lower-cased, stripped header names; blank rows skipped."""
    with open(path, newline="", encoding="utf-8") as fh:
        rows = [r for r in csv.reader(fh) if any(c.strip() for c in r)]
    header = [h.strip().lower() for h in rows[0]]
    return [dict(zip(header, (c.strip() for c in r))) for r in rows[1:]]


def load_bank(path):
    out = []
    for r in read_rows(path):
        amount = paise(r["amount"])
        if r["type"].upper() == "DR":
            amount = -amount
        out.append((datetime.strptime(r["date"], "%d/%m/%Y").date(), amount))
    return out


def load_ledger(path):
    return [(date.fromisoformat(r["date"]), paise(r["amount"])) for r in read_rows(path)]


def reconcile(bank, ledger):
    """Return unmatched rows as (source, date, paise), sorted for output."""
    used = [False] * len(ledger)
    unmatched = []
    for _, (b_date, b_amt) in sorted(enumerate(bank), key=lambda x: (x[1][0], x[0])):
        best = None
        for i, (l_date, l_amt) in enumerate(ledger):
            gap = abs((l_date - b_date).days)
            if used[i] or l_amt != b_amt or gap > 2:
                continue
            key = (gap, l_date, i)
            if best is None or key < best[0]:
                best = (key, i)
        if best:
            used[best[1]] = True
        else:
            unmatched.append(("bank", b_date, b_amt))
    unmatched += [("ledger", d, a) for i, (d, a) in enumerate(ledger) if not used[i]]
    return sorted(unmatched, key=lambda r: (r[1], r[0], r[2]))


def fmt(amount):
    sign = "-" if amount < 0 else ""
    return f"{sign}{abs(amount) // 100}.{abs(amount) % 100:02d}"


if __name__ == "__main__":
    rows = reconcile(load_bank(sys.argv[1]), load_ledger(sys.argv[2]))
    with open(sys.argv[3], "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["source", "date", "amount"])
        w.writerows((s, d.isoformat(), fmt(a)) for s, d, a in rows)
