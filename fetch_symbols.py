#!/usr/bin/env python3
"""AlphaTrace - fetch the WHOLE price history of a few symbols from Yahoo Finance, one small file per symbol.
Python 3.8+,  pip install yfinance

The app starts this job when you ask it to pull particular symbols (Data -> GitHub -> Pull particular symbols, or the ⟳ on a Vault row),
waits for it, then downloads only these small files - so one symbol costs a few hundred KB, not the yearly files.

USAGE   python fetch_symbols.py --symbols "KALYANIFRG, RELIANCE, ^NSEI, ^NSEBANK" [--out ohlcv/symbols]
        NSE stocks are fetched as <SYMBOL>.NS (BSE <SYMBOL>.BO if NSE has nothing); a code starting with ^, or holding a dot or =, is used as is.

OUTPUT  ohlcv/symbols/<SAFE>.csv     stocks:  Date,Adj Close,Close,High,Low,Open,Volume,Symbol   (the app's "Import OHLCV CSV" format)
                                     indices: Date,Adj Close,Close,High,Low,Open,Volume,SYMBOL  (the global markets format)
        ohlcv/symbols/index.json     {"<symbol as asked>": {"file": ..., "kind": "stock"|"index", "yahoo": ..., "first": ..., "last": ..., "rows": n, "at": ...}}
        Close is Yahoo's split-adjusted close (what the app uses); Adj Close also removes dividends and is kept for reference.
"""
import argparse, csv, datetime as dt, json, os, re, sys, time

def safe(s): return re.sub(r"[^A-Za-z0-9_.-]+", "_", s.strip()).strip("_") or "X"

def frame_rows(df):
    out = []
    if df is None or len(df) == 0: return out
    if hasattr(df.columns, "levels"):
        try: df = df.droplevel(1, axis=1)
        except Exception: pass
    for idx, r in df.iterrows():
        try:
            c = float(r["Close"]); 
            if not (c == c) or c <= 0: continue
            g = lambda k: (float(r[k]) if k in r and r[k] == r[k] else c)
            out.append([idx.strftime("%Y-%m-%d"), "%.4f" % g("Adj Close"), "%.4f" % c, "%.4f" % g("High"), "%.4f" % g("Low"), "%.4f" % g("Open"), str(int(r["Volume"])) if "Volume" in r and r["Volume"] == r["Volume"] else "0"])
        except Exception: continue
    return out

def fetch(yf, code):
    for attempt in range(3):
        try:
            df = yf.download(code, period="max", interval="1d", auto_adjust=False, progress=False, threads=False)
            rows = frame_rows(df)
            if rows: return rows
        except Exception as e:
            print("  retry", code, e)
        time.sleep(2 + 3 * attempt)
    return []

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--symbols", required=True); ap.add_argument("--out", default="ohlcv/symbols")
    a = ap.parse_args(); import yfinance as yf
    want = [s.strip() for s in re.split(r"[,\s;]+", a.symbols) if s.strip()][:60]
    os.makedirs(a.out, exist_ok=True); ip = os.path.join(a.out, "index.json")
    try: idx = json.load(open(ip))
    except Exception: idx = {}
    now = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"); bad = []
    for s in want:
        is_code = s.startswith("^") or "." in s or "=" in s
        tries = [s] if is_code else [s.upper() + ".NS", s.upper() + ".BO"]
        rows, used = [], None
        for code in tries:
            rows = fetch(yf, code)
            if rows: used = code; break
        if not rows:
            print("nothing for", s); bad.append(s); continue
        kind = "index" if s.startswith("^") else "stock"
        name = s.upper() if kind == "stock" else s
        fn = safe(s) + ".csv"
        with open(os.path.join(a.out, fn), "w", newline="") as f:
            w = csv.writer(f); w.writerow(["Date", "Adj Close", "Close", "High", "Low", "Open", "Volume", "Symbol" if kind == "stock" else "SYMBOL"])
            for r in rows: w.writerow(r + [name])
        idx[s] = {"file": fn, "kind": kind, "yahoo": used, "first": rows[0][0], "last": rows[-1][0], "rows": len(rows), "at": now}
        print(s, "->", used, len(rows), "rows", rows[0][0], "to", rows[-1][0])
    json.dump(idx, open(ip, "w"), indent=1, sort_keys=True)
    if bad: print("No data for:", ", ".join(bad))
    if bad and len(bad) == len(want): sys.exit(1)

if __name__ == "__main__": main()
