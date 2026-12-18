"""Buffett Engine Fund: $100,000 of paper money run by the engine for 12 months.

  python run_fund.py              # fill due orders, apply sell rules, mark to market, write the weekly report
  python run_fund.py --filings    # also list SEC filings of every holding from the last 8 days (for the weekly review)

Everything lives in paper/fund/:
  config.json        capital, dates, sleeves, trading costs (policy.md explains the rules)
  manual_exits.csv   thesis-break sells decided in a weekly review (one line each, with the evidence)
  state.json         which picks batch each sleeve follows, pending orders, names already sold
  trades.csv         every fill (append-only)
  nav.csv            daily value of the fund, each sleeve and the benchmarks
  report.md          the latest weekly report; weekly/<date>.md keeps a copy of each

Mechanics
  * Three sleeves, each a third of the capital, follow the engine's own picks files in paper/.
    A new picks file for a sleeve rebalances that sleeve to the new targets.
  * Every order fills at the close of the first trading day after it is created (no hindsight).
  * Uninvested cash sits in T-bills (BIL total return). Dividends are reinvested (adjusted close).
  * Trading cost per fill: 0.1% for large caps, 0.5% for small caps (spread and impact).
  * Sell rules, checked at each run's latest close: small caps at the engine's base value,
    Partnership generals and hidden assets at the conservative value. Workouts are held until the deal
    closes; a holding with no price for 10 trading days (acquired or delisted) is cashed out at its last price.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import pandas as pd

from run_paper import daily

HERE = Path(__file__).parent
PAPER = HERE / "paper"
FUND = PAPER / "fund"
TRADE_COLS = ["date", "sleeve", "symbol", "side", "dollars", "price", "shares", "units", "cost", "reason"]


# ---------------------------------------------------------------- inputs

def load_batch(name: str) -> dict:
    return json.loads((PAPER / name).read_text())


def latest_batch(src: str, asof: pd.Timestamp) -> str | None:
    files = [f for f in sorted(PAPER.glob(src)) if pd.Timestamp(json.loads(f.read_text())["date"]) <= asof]
    return max(files, key=lambda f: json.loads(f.read_text())["date"]).name if files else None


def targets(sleeve: str, batch: dict) -> dict[str, float]:
    """Sleeve-relative target weight per symbol."""
    picks = batch["picks"]
    if sleeve == "partnership" or batch.get("weighted"):
        return {p["symbol"]: float(p["weight"]) for p in picks}
    n = max(len(picks), batch.get("slots", 0), 1)
    return {p["symbol"]: 1 / n for p in picks}


def sell_price(sleeve: str, pick: dict) -> float | None:
    """The engine's own exit price for a holding, or None to hold."""
    if sleeve == "smallcap":
        return pick.get("value_base")
    if sleeve == "partnership" and pick.get("play") in ("general", "hidden_asset"):
        return pick.get("conservative_value")
    return None


class Prices:
    def __init__(self, start: pd.Timestamp):
        self.start, self.cache = start - pd.Timedelta(days=10), {}

    def __call__(self, sym: str) -> pd.DataFrame:
        if sym not in self.cache:
            try:
                px = daily(sym, f"{self.start:%Y-%m-%d}")
                now = pd.Timestamp.now(tz="America/New_York")
                if now.hour * 60 + now.minute < 16 * 60 + 30:  # today's bar is not a close yet
                    px = px[px.index < now.tz_localize(None).normalize()]
                self.cache[sym] = px
            except Exception as e:  # delisted or unknown: treated as no price
                print(f"no prices for {sym}: {e}")
                self.cache[sym] = pd.DataFrame(columns=["close", "adjclose"])
        return self.cache[sym]

    def at(self, sym: str, d: pd.Timestamp) -> tuple[float, float, pd.Timestamp] | None:
        """(close, adjclose, date) on d, or the last one before it."""
        px = self(sym)
        px = px[px.index <= d]
        if px.empty:
            return None
        return float(px["close"].iloc[-1]), float(px["adjclose"].iloc[-1]), px.index[-1]


# ---------------------------------------------------------------- the book

class Book:
    def __init__(self, cfg: dict, trades: pd.DataFrame, px: Prices, inception: pd.Timestamp):
        self.cfg, self.trades, self.px, self.inception = cfg, trades, px, inception
        self.bil0 = px.at(cfg["cash_proxy"], inception)[1]

    def holdings(self, sleeve: str, d: pd.Timestamp) -> dict[str, float]:
        t = self.trades[(self.trades["sleeve"] == sleeve) & (self.trades["date"] <= d)]
        u = t.groupby("symbol")["units"].sum()
        return {s: v for s, v in u.items() if v > 1e-9}

    def cash(self, sleeve: str, d: pd.Timestamp) -> float:
        """Cash in dollars on d (held as T-bills)."""
        cfg, bil = self.cfg, self.cfg["cash_proxy"]
        units = cfg["capital"] * cfg["sleeves"][sleeve]["weight"] / self.bil0
        t = self.trades[(self.trades["sleeve"] == sleeve) & (self.trades["date"] <= d)]
        for _, r in t.iterrows():
            flow = (-r["dollars"] if r["side"] == "buy" else r["dollars"]) - r["cost"]
            units += flow / self.px.at(bil, r["date"])[1]
        return units * self.px.at(bil, d)[1]

    def value(self, sleeve: str, d: pd.Timestamp) -> float:
        return self.cash(sleeve, d) + sum(u * self.px.at(s, d)[1] for s, u in self.holdings(sleeve, d).items())

    def fill(self, d: pd.Timestamp, sleeve: str, sym: str, side: str, dollars: float, reason: str,
             at: tuple | None = None) -> None:
        close, adj, _ = at or self.px.at(sym, d)
        cost = abs(dollars) * self.cfg["sleeves"][sleeve]["cost"]
        units = dollars / adj
        row = {"date": d, "sleeve": sleeve, "symbol": sym, "side": side, "dollars": round(dollars, 2),
               "price": round(close, 4), "shares": round(dollars / close, 4),
               "units": units if side == "buy" else -units, "cost": round(cost, 2), "reason": reason}
        self.trades = pd.concat([self.trades, pd.DataFrame([row])], ignore_index=True)
        print(f"{d:%Y-%m-%d} {sleeve:11s} {side:4s} {sym:6s} ${dollars:>10,.0f} @ {close:.2f}  {reason}")

    def sell_all(self, d, sleeve, sym, reason, at=None):
        u = self.holdings(sleeve, d).get(sym, 0)
        if u > 0:
            adj = (at or self.px.at(sym, d))[1]
            self.fill(d, sleeve, sym, "sell", u * adj, reason, at)

    def rebalance(self, d: pd.Timestamp, sleeve: str, batch_name: str, exited: list[str]) -> None:
        batch = load_batch(batch_name)
        tgt = {s: w for s, w in targets(sleeve, batch).items() if s not in exited}
        nav = self.value(sleeve, d)
        band = self.cfg["rebalance_band"] * nav
        held = self.holdings(sleeve, d)
        for s, u in held.items():  # sells first
            cur = u * self.px.at(s, d)[1]
            if s not in tgt:
                self.sell_all(d, sleeve, s, f"not in {batch['batch']}")
            elif cur - tgt[s] * nav > band:
                self.fill(d, sleeve, s, "sell", cur - tgt[s] * nav, f"trim to target ({batch['batch']})")
        for s, w in tgt.items():
            q = self.px.at(s, d)
            if q is None or q[2] < d - pd.Timedelta(days=5):
                print(f"skip {s}: no price on {d:%Y-%m-%d}")
                continue
            cur = held.get(s, 0) * q[1]
            need = w * nav - cur
            cash = self.cash(sleeve, d)
            if need > band and cash > 1:
                amt = min(need, cash / (1 + self.cfg["sleeves"][sleeve]["cost"]))
                self.fill(d, sleeve, s, "buy", amt, f"{batch['batch']} target {w:.1%}")


# ---------------------------------------------------------------- one run

def run(list_filings: bool = False) -> None:
    cfg = json.loads((FUND / "config.json").read_text())
    state_f, trades_f = FUND / "state.json", FUND / "trades.csv"
    state = json.loads(state_f.read_text()) if state_f.exists() else {"applied": {}, "exited": {}, "pending": [],
                                                                       "manual_done": []}
    trades = pd.read_csv(trades_f, parse_dates=["date"]) if trades_f.exists() else pd.DataFrame(columns=TRADE_COLS)
    start = pd.Timestamp(cfg["start"])
    px = Prices(start)
    cal = px("SPY").index
    after_start = cal[cal > start]
    if after_start.empty:
        print("waiting for the first close after the start date")
        return
    inception = pd.Timestamp(state.get("inception", after_start[0]))
    state["inception"] = f"{inception:%Y-%m-%d}"
    asof = min(cal[-1], pd.Timestamp(cfg["end"]) + pd.Timedelta(days=6))
    book = Book(cfg, trades, px, inception)
    next_day = lambda d: cal[cal > d][0] if (cal > d).any() else None

    # 1. New engine output -> rebalance orders; thesis-break exits from the weekly review -> exit orders.
    for sleeve, sc in cfg["sleeves"].items():
        name = latest_batch(sc["source"], asof)
        if name and state["applied"].get(sleeve) != name:
            created = max(pd.Timestamp(load_batch(name)["date"]), start)
            state["pending"].append({"created": f"{created:%Y-%m-%d}", "sleeve": sleeve, "kind": "rebalance",
                                     "batch": name, "reason": f"new picks {name}"})
            state["applied"][sleeve] = name
            state["exited"][sleeve] = []
    manual = pd.read_csv(FUND / "manual_exits.csv")
    for _, m in manual.iterrows():
        key = f"{m['created']}|{m['sleeve']}|{m['symbol']}"
        if key not in state["manual_done"]:
            state["pending"].append({"created": m["created"], "sleeve": m["sleeve"], "kind": "exit",
                                     "symbol": m["symbol"], "reason": f"review: {m['reason']}"})
            state["manual_done"].append(key)

    # 2. Fill every order whose fill day (first close after it was created) has arrived. Exits go first.
    still = []
    for o in sorted(state["pending"], key=lambda o: (o["created"], o["kind"] != "exit")):
        d = next_day(pd.Timestamp(o["created"]))
        if d is None or d > asof:
            still.append(o)
            continue
        if o["kind"] == "exit":
            book.sell_all(d, o["sleeve"], o["symbol"], o["reason"])
            state["exited"].setdefault(o["sleeve"], []).append(o["symbol"])
        else:
            book.rebalance(d, o["sleeve"], o["batch"], state["exited"].get(o["sleeve"], []))
    state["pending"] = still

    # 3. Sell rules at the latest close; stale prices (acquired / delisted) cashed out at the last price.
    for sleeve in cfg["sleeves"]:
        name = state["applied"].get(sleeve)
        picks = {p["symbol"]: p for p in load_batch(name)["picks"]} if name else {}
        pending_syms = {o.get("symbol") for o in state["pending"] if o["sleeve"] == sleeve}
        for s in book.holdings(sleeve, asof):
            q = px.at(s, asof)
            if len(cal[(cal > q[2]) & (cal <= asof)]) >= cfg["stale_days"]:
                book.sell_all(asof, sleeve, s, f"no price since {q[2]:%Y-%m-%d}: cashed out at last close", at=q)
                state["exited"].setdefault(sleeve, []).append(s)
                continue
            target = sell_price(sleeve, picks.get(s, {}))
            if target and q[0] >= target and s not in pending_syms:
                state["pending"].append({"created": f"{asof:%Y-%m-%d}", "sleeve": sleeve, "kind": "exit",
                                         "symbol": s, "reason": f"reached engine value {target:.2f}"})

    trades = book.trades.assign(date=pd.to_datetime(book.trades["date"])).sort_values("date", kind="stable")
    trades.assign(date=trades["date"].dt.strftime("%Y-%m-%d")).to_csv(trades_f, index=False)
    state_f.write_text(json.dumps(state, indent=1) + "\n")
    nav = nav_series(book, cfg, cal, inception, asof)
    nav.to_csv(FUND / "nav.csv", float_format="%.2f")
    text = report(book, cfg, state, nav, asof, filings(book, cfg, asof) if list_filings else None)
    (FUND / "report.md").write_text(text)
    (FUND / "weekly").mkdir(exist_ok=True)
    (FUND / "weekly" / f"{asof:%Y-%m-%d}.md").write_text(text)
    print(text)


def nav_series(book: Book, cfg: dict, cal, inception, asof) -> pd.DataFrame:
    days = cal[(cal >= inception) & (cal <= asof)]
    rows = []
    for d in days:
        r = {"date": d}
        for s in cfg["sleeves"]:
            r[s] = book.value(s, d)
        r["fund"] = sum(r[s] for s in cfg["sleeves"])
        for b in cfg["benchmarks"] + [cfg["cash_proxy"]]:
            r[b] = cfg["capital"] * book.px.at(b, d)[1] / book.px.at(b, inception)[1]
        rows.append(r)
    return pd.DataFrame(rows).set_index("date")


# ---------------------------------------------------------------- outputs

def filings(book: Book, cfg: dict, asof: pd.Timestamp) -> list[str]:
    from buffett import events
    from buffett.fetch import DATA_DIR
    from run_backtest import sec_tickers
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    ciks = sec_tickers()
    idx = events.recent_index(asof + pd.Timedelta(days=1), days=8)
    out = []
    for sleeve in cfg["sleeves"]:
        for s in book.holdings(sleeve, asof):
            cik = ciks.get(s.replace("-", "."))
            own = idx[idx["cik"] == cik] if cik else idx.iloc[:0]
            insider = own[own["form"].isin(["3", "4", "5", "144", "4/A"])]
            if len(insider):
                out.append(f"{s} ({sleeve}): {len(insider)} insider forms (3/4/144)")
            for _, f in own.drop(insider.index).sort_values("filed").iterrows():
                out.append(f"{s} ({sleeve}): {f['form']} filed {f['filed']:%Y-%m-%d} "
                           f"https://www.sec.gov/Archives/{f['path']}")
    return out


def pct(x: float) -> str:
    return f"{x:+.1%}"


def drawdown(s: pd.Series) -> float:
    return float((s / s.cummax() - 1).min())


def report(book: Book, cfg: dict, state: dict, nav: pd.DataFrame, asof, filing_lines) -> str:
    cap = cfg["capital"]
    week = nav[nav.index <= asof - pd.Timedelta(days=7)]
    wk0 = week.iloc[-1] if len(week) else nav.iloc[0]
    last = nav.iloc[-1]
    day_n = len(nav)
    L = [f"# {cfg['name']}: week ending {asof:%Y-%m-%d}", "",
         f"Started with ${cap:,.0f} on {book.inception:%Y-%m-%d}; runs to {cfg['end']} (trading day {day_n}).", "",
         f"**Value ${last['fund']:,.0f}**: {pct(last['fund'] / wk0['fund'] - 1)} this week, "
         f"{pct(last['fund'] / cap - 1)} since the start.", "",
         "| | This week | Since start | Worst drop |", "|---|---|---|---|"]
    for col, label in [("fund", "**Fund**")] + [(s, s) for s in cfg["sleeves"]] + \
            [(b, b) for b in cfg["benchmarks"]] + [(cfg["cash_proxy"], "T-bills (BIL)")]:
        base = cap if col in ["fund"] + cfg["benchmarks"] + [cfg["cash_proxy"]] else cap * cfg["sleeves"][col]["weight"]
        L.append(f"| {label} | {pct(last[col] / wk0[col] - 1)} | {pct(last[col] / base - 1)} | "
                 f"{pct(drawdown(nav[col]))} |")
    L += ["", f"Sleeves are each a third of the fund; sleeve returns are on their own third. "
              f"Benchmarks are ${cap:,.0f} bought the same day.", ""]

    for sleeve, sc in cfg["sleeves"].items():
        name = state["applied"].get(sleeve)
        picks = {p["symbol"]: p for p in load_batch(name)["picks"]} if name else {}
        v = book.value(sleeve, asof)
        cash = book.cash(sleeve, asof)
        L += [f"## {sleeve.title()}: ${v:,.0f} ({max(cash, 0) / v:.0%} in T-bills)", "", sc["label"] + ".",
              f"Following `{name}`." if name else "No picks file yet.", ""]
        held = book.holdings(sleeve, asof)
        if held:
            L += ["| Holding | Value | Weight | Return | Sell at | Price now |", "|---|---|---|---|---|---|"]
            t = book.trades[book.trades["sleeve"] == sleeve]
            rows = []
            for s, u in held.items():
                close, adj, _ = book.px.at(s, asof)
                ts = t[t["symbol"] == s]
                invested = ts.loc[ts.side == "buy", "dollars"].sum() - ts.loc[ts.side == "sell", "dollars"].sum()
                val = u * adj
                tp = sell_price(sleeve, picks.get(s, {}))
                rows.append((val, f"| {s} | ${val:,.0f} | {val / v:.0%} | {pct(val / invested - 1)} | "
                                  f"{f'{tp:.2f}' if tp else 'hold'} | {close:.2f} |"))
            L += [r for _, r in sorted(rows, reverse=True)] + [""]

    recent = book.trades[book.trades["date"] > asof - pd.Timedelta(days=7)]
    L += ["## Trades this week", ""]
    L += [f"- {r.date:%Y-%m-%d} {r.side} {r.symbol} ({r.sleeve}) ${r.dollars:,.0f} at {r.price:.2f}: {r.reason}"
          for r in recent.itertuples()] or ["- None."]
    L += ["", "## Orders for next week", ""]
    L += [f"- {o['kind']} {o.get('symbol') or o.get('batch')} ({o['sleeve']}): {o['reason']}"
          for o in state["pending"]] or ["- None."]
    near = []
    for sleeve in cfg["sleeves"]:
        name = state["applied"].get(sleeve)
        picks = {p["symbol"]: p for p in load_batch(name)["picks"]} if name else {}
        for s in book.holdings(sleeve, asof):
            tp = sell_price(sleeve, picks.get(s, {}))
            if tp:
                gap = tp / book.px.at(s, asof)[0] - 1
                if 0 < gap <= 0.10:
                    near.append(f"- {s} is {gap:.0%} below its sell price {tp:.2f}")
    if near:
        L += ["", "## Close to the sell price", ""] + near
    if filing_lines is not None:
        L += ["", "## New SEC filings by holdings (last 8 days)", ""] + (
            [f"- {x}" for x in filing_lines] or ["- None."])
    L += ["", f"Costs paid so far: ${book.trades['cost'].sum():,.0f}. Paper money; not advice.", ""]
    return "\n".join(L)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--filings", action="store_true")
    run(ap.parse_args().filings)
