#!/usr/bin/env python3
"""AlphaTrace — free-float history backfill.   Python 3.8+ (standard library only)

Every run of the Fundamentals job committed fundamentals/STOCKS_FLOAT.csv. Git keeps every one of those versions, so the
shares outstanding and free-float shares of each stock can be read back for every date the job ran. This script walks that
history once and writes the changes into fundamentals/float_history.csv:

    Symbol,Date,Shares Outstanding,Float Shares,Source

One row per stock per CHANGE (a move of more than 0.5% in either number); unchanged weeks add nothing. Rows already in the
file (from the weekly job) are kept. The app pulls this file with Shares/Float and weighs every index day with the float that
was in force that day.

  python float_backfill.py            (needs the full git history: actions/checkout with fetch-depth: 0)
"""
import csv, io, os, subprocess, sys

SRC = "fundamentals/STOCKS_FLOAT.csv"
OUT = "fundamentals/float_history.csv"
HEAD = ["Symbol", "Date", "Shares Outstanding", "Float Shares", "Source"]


def num(x):
    try:
        v = float(str(x).replace(",", "").strip())
        return v if v == v and v > 0 else None
    except Exception:
        return None


def changed(a, b):
    if not a and not b: return False
    if not a or not b: return True
    return abs(a / b - 1) > 0.005


def git(*args):
    return subprocess.run(["git"] + list(args), capture_output=True, check=True).stdout


def main():
    try:
        log = git("log", "--reverse", "--format=%H %cs", "--", SRC).decode().split("\n")
    except Exception as e:
        print("git log failed:", e); return 1
    log = [l.split() for l in log if l.strip()]
    print("%d versions of %s in the history" % (len(log), SRC))
    rows = {}   # (sym, date) -> [so, ff, source]
    for sha, date in log:
        try: text = git("show", "%s:%s" % (sha, SRC)).decode("utf-8", "replace")
        except Exception: continue
        rd = list(csv.reader(io.StringIO(text)))
        if not rd: continue
        h = [c.strip().lower() for c in rd[0]]
        try: iS, iO, iF = h.index("symbol"), h.index("shares outstanding"), h.index("float shares")
        except ValueError: continue
        for r in rd[1:]:
            if len(r) <= max(iS, iO, iF) or not r[iS].strip(): continue
            so, ff = num(r[iO]), num(r[iF])
            if not so and not ff: continue
            rows[(r[iS].strip().upper(), date)] = [so, ff, "git"]
    if os.path.exists(OUT):
        with open(OUT, newline="", encoding="utf-8") as fh:
            rd = list(csv.reader(fh))
        for r in rd[1:]:
            if len(r) >= 4 and r[0].strip():
                rows[(r[0].strip().upper(), r[1].strip())] = [num(r[2]), num(r[3]), (r[4] if len(r) > 4 else "job") or "job"]
    by = {}
    for (sym, date), v in rows.items(): by.setdefault(sym, []).append((date, v))
    out = []
    for sym in sorted(by):
        last = None
        for date, (so, ff, src) in sorted(by[sym]):
            if last is None or changed(so, last[0]) or changed(ff, last[1]):
                out.append([sym, date, int(round(so)) if so else "", int(round(ff)) if ff else "", src]); last = (so, ff)
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh); w.writerow(HEAD); w.writerows(out)
    print("float_history.csv: %d rows for %d stocks" % (len(out), len(by)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
