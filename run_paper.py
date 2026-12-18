"""Paper portfolio: a forward, hindsight-free test of Claude's stock picks.

Each quarter's picks are written to paper/picks_YYYY-QN.json with entry prices and
reasons, then committed to git. The commit timestamp proves the picks predate the
results. This script never edits past picks; it only prices them.

  python run_paper.py              # report performance of every batch vs SPY
  python run_paper.py --record F   # fill in entry prices for picks file F (new batch only)

Rules: equal weight, buy at the last close on the pick date, hold until a later batch
drops the name, total return incl. dividends (Yahoo adjusted close), compared with SPY
bought the same day. Picks are judgment, not advice.
"""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import pandas as pd
import requests

HERE = Path(__file__).parent
PAPER = HERE / "paper"
CHART = "https://query1.finance.yahoo.com/v8/finance/chart/{}"


def daily(symbol: str, start: str) -> pd.DataFrame:
    params = {"period1": int(pd.Timestamp(start).timestamp()) - 7 * 86400,
              "period2": int(time.time()), "interval": "1d"}
    r = requests.get(CHART.format(symbol.replace(".", "-")), params=params,
                     headers={"User-Agent": "Mozilla/5.0"}, timeout=30)
    r.raise_for_status()
    res = r.json()["chart"]["result"][0]
    idx = pd.to_datetime(res["timestamp"], unit="s").normalize()
    q = res["indicators"]["quote"][0]
    return pd.DataFrame({"close": q["close"], "adjclose": res["indicators"]["adjclose"][0]["adjclose"],
                         "volume": q.get("volume")}, index=idx).dropna(subset=["close", "adjclose"])


def record(path: Path) -> None:
    batch = json.loads(path.read_text())
    if any("entry_price" in p for p in batch["picks"]):
        raise SystemExit("entry prices already recorded; past picks are never edited")
    d = batch["date"]
    now = pd.Timestamp.now(tz="America/New_York")
    closed = now.tz_localize(None).normalize() if now.hour * 60 + now.minute < 16 * 60 + 30 else None
    for p in batch["picks"] + [{"symbol": batch["benchmark"]}]:
        px = daily(p["symbol"], d)
        px = px[px.index <= pd.Timestamp(d)]
        if closed is not None:  # during market hours today's bar is not a close yet
            px = px[px.index < closed]
        p["entry_date"] = f"{px.index[-1]:%Y-%m-%d}"
        p["entry_price"] = round(float(px["close"].iloc[-1]), 2)
        p["entry_adjclose"] = float(px["adjclose"].iloc[-1])
        if p["symbol"] == batch["benchmark"]:
            batch["benchmark_entry"] = {k: p[k] for k in ("entry_date", "entry_price", "entry_adjclose")}
    path.write_text(json.dumps(batch, indent=1) + "\n")
    print(f"recorded entry prices for {len(batch['picks'])} picks as of {d}")


def report() -> None:
    lines = ["# Paper portfolio performance", ""]
    for f in sorted(PAPER.glob("picks_*.json")):
        b = json.loads(f.read_text())
        if "benchmark_entry" not in b:
            continue  # entry prices not recorded yet
        rows = []
        for p in b["picks"]:
            px = daily(p["symbol"], p["entry_date"])
            rows.append((p["symbol"], px["adjclose"].iloc[-1] / p["entry_adjclose"] - 1))
        bench = daily(b["benchmark"], b["benchmark_entry"]["entry_date"])
        bret = bench["adjclose"].iloc[-1] / b["benchmark_entry"]["entry_adjclose"] - 1
        if b.get("weighted"):  # partnership batches: explicit weights, the rest in cash at 0%
            port = sum(p["weight"] * r for p, (_, r) in zip(b["picks"], rows))
        else:
            port = sum(r for _, r in rows) / max(len(rows), b.get("slots", 0), 1)  # empty slots = cash
        lines += [f"## {b['batch']} (picked {b['date']})", "",
                  f"Portfolio {port:+.1%} vs {b['benchmark']} {bret:+.1%} → {port - bret:+.1%} "
                  f"as of {bench.index[-1]:%Y-%m-%d}", "", "| Ticker | Return |", "|---|---|"]
        lines += [f"| {s} | {r:+.1%} |" for s, r in sorted(rows, key=lambda x: -x[1])]
        lines.append("")
    (PAPER / "performance.md").write_text("\n".join(lines))
    print("\n".join(lines))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--record")
    a = ap.parse_args()
    record(Path(a.record)) if a.record else report()
