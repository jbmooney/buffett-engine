"""Odd situations, mechanically, 2016-2025: merger arbitrage and spin-offs, no AI.

Buffett's partnership "workouts" were mostly deals with a price and a date. Can simple rules on every
US deal since 2016 beat the market after costs? Sources (EDGAR full index, every filing):
  - Cash takeovers: the target's SC 14D9 (tender offer) or DEFM14A/DEFM14C (merger vote) or SC 13E3
    (going private). The offer price is read from the filing text ("$X.XX per share in cash").
    Buy at the close after the filing, hold until the stock stops trading (deal paid) or 18 months.
  - Spin-offs: the new company's Form 10-12B. Buy at its 20th trading day, hold 12 months.
Costs: the fund's tiers by 30-day dollar volume (0.5/1/2% a side), 4% a side below $250k a day.

Rules are chosen on deals filed 2016-2020 and tested once on 2021-2025.

    python run_deals_backtest.py      # writes results/deals_backtest.md
"""
from __future__ import annotations

import json
import re
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pandas as pd

import run_sharadar_backtest as b
from buffett import events

OUT = b.RESULTS / "deals_backtest.md"
TAKEOVER_FORMS = {"SC 14D9": "tender offer", "DEFM14A": "merger vote", "DEFM14C": "merger (written consent)",
                  "SC 13E3": "going private"}
SPIN_FORMS = {"10-12B"}
TRAIN_END = pd.Timestamp("2020-12-31")
LIQ = json.loads((b.HERE / "paper" / "fund" / "config.json").read_text())["liquidity"]
CASH_PRICE = re.compile(r"\$\s?(\d{1,4}(?:\.\d{1,4})?)(?:\s+per\s+share)?,?\s+(?:net\s+)?in\s+cash", re.I)


def side_cost(dv: float) -> float:
    if not dv >= LIQ["min_dollar_volume"]:
        return 0.04
    return next(c for floor, c in LIQ["cost_tiers"] if dv >= floor)


def all_filings(forms: set[str]) -> pd.DataFrame:
    out = []
    for y in range(2016, 2026):
        for q in range(1, 5):
            idx = events._index(y, q)
            out.append(idx[idx["form"].isin(forms)])
    return pd.concat(out, ignore_index=True)


def head_text(path: str, nbytes: int = 400_000) -> str:
    """The first part of a filing as plain text: a ranged download and a regex tag strip, because whole deal
    proxies run to tens of megabytes and the offer price is on the first pages."""
    import html
    import requests
    from buffett.fetch import _sec_limiter
    for attempt in range(4):
        _sec_limiter.wait()
        try:
            r = requests.get(f"https://www.sec.gov/Archives/{path}", timeout=60,
                             headers={**events.HEADERS, "Range": f"bytes=0-{nbytes}"})
        except requests.RequestException:
            continue
        if r.status_code in (200, 206):
            raw = r.content[:nbytes * 4].decode("latin-1", "ignore")
            return html.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", raw)))
    return ""


def offer_price(path: str) -> tuple[float, bool]:
    """The cash offer per share: the commonest "$X (per share) in cash" in the first pages. Stock-for-stock
    and asset deals have none and are skipped (cash False)."""
    text = head_text(path)[:150_000]
    prices = [float(x) for x in CASH_PRICE.findall(text) if 0.05 <= float(x) <= 5000]
    if not prices:
        return np.nan, False
    return Counter(prices).most_common(1)[0][0], True


def ticker_for(cik_map: pd.DataFrame, cik: int, when: pd.Timestamp, unadj: pd.DataFrame) -> str | None:
    for t in cik_map.get(cik, []):
        if t in unadj.columns and unadj[t].loc[when - pd.Timedelta(days=10):when + pd.Timedelta(days=10)].notna().any():
            return t
    return None


def takeovers(data: dict, cik_map: dict) -> pd.DataFrame:
    adj, unadj, dv30, act = data["adj"], data["unadj"], data["dv30"], data["actions"]
    f = all_filings(set(TAKEOVER_FORMS))
    f = f.sort_values("filed").drop_duplicates("cik", keep="first")          # first deal filing per company
    f["ticker"] = [ticker_for(cik_map, c, d, unadj) for c, d in zip(f["cik"], f["filed"])]
    f = f.dropna(subset=["ticker"])
    with ThreadPoolExecutor(6) as ex:
        got = list(ex.map(offer_price, f["path"]))
    f["offer"], f["cash"] = [g[0] for g in got], [g[1] for g in got]
    rows = []
    for r in f.itertuples():
        i = adj.index.searchsorted(r.filed, side="right")
        if i >= len(adj) or not np.isfinite(unadj.iat[i, unadj.columns.get_loc(r.ticker)]):
            continue
        t0 = adj.index[i]
        p0, a0 = unadj.at[t0, r.ticker], adj.at[t0, r.ticker]
        stop = t0 + pd.DateOffset(months=18)
        v, last, how = b.exit_value(r.ticker, adj, act, min(stop, adj.index[-1]))
        if np.isfinite(v):
            exit_d, a1 = last, v
        elif stop <= adj.index[-1]:
            exit_d = adj.index[adj.index.searchsorted(stop) - 1]
            a1, how = adj.at[exit_d, r.ticker], "18 months, sold"
        else:
            continue                                                       # still open at the data's end
        c = side_cost(dv30.at[t0, r.ticker])
        rows.append({"filed": r.filed, "form": r.form, "type": TAKEOVER_FORMS[r.form], "ticker": r.ticker,
                     "entry_date": t0, "entry": p0, "offer": r.offer, "cash": r.cash,
                     "spread": r.offer / p0 - 1 if r.offer > 0 else np.nan, "exit_date": exit_d, "how": how,
                     "dollar_volume": dv30.at[t0, r.ticker],
                     "net": (a1 / a0) * (1 - c) / (1 + c) - 1, "days": max((exit_d - t0).days, 1)})
    return pd.DataFrame(rows)


def spinoffs(data: dict, cik_map: dict) -> pd.DataFrame:
    adj, unadj, dv30, act = data["adj"], data["unadj"], data["dv30"], data["actions"]
    f = all_filings(SPIN_FORMS).sort_values("filed").drop_duplicates("cik", keep="first")
    rows = []
    for r in f.itertuples():
        for t in cik_map.get(r.cik, []):
            if t not in adj.columns:
                continue
            s = adj[t].loc[r.filed:r.filed + pd.Timedelta(days=500)].dropna()
            if len(s) < 25:
                continue
            t0 = s.index[20]
            stop = t0 + pd.DateOffset(months=12)
            if stop > adj.index[-1]:
                break
            v, last, how = b.exit_value(t, adj, act, stop)
            a1 = v if np.isfinite(v) else adj[t].loc[:stop].dropna().iloc[-1]
            c = side_cost(dv30.at[t0, t])
            rows.append({"filed": r.filed, "ticker": t, "entry_date": t0, "dollar_volume": dv30.at[t0, t],
                         "net": (a1 / s.iloc[20]) * (1 - c) / (1 + c) - 1, "how": how or "12 months"})
            break
    return pd.DataFrame(rows)


def bench(sym: str) -> pd.Series:
    return b.yahoo(sym)


def window_return(px: pd.Series, t0, t1) -> float:
    return float(px.asof(t1) / px.asof(t0) - 1)


def summarize(d: pd.DataFrame, bil: pd.Series, iwm: pd.Series, label: str) -> str:
    if d.empty:
        return f"| {label} | 0 | | | | | |"
    ann = (1 + d["net"]) ** (365 / d["days"].clip(lower=30)) - 1
    cash = [window_return(bil, a, z) for a, z in zip(d["entry_date"], d["exit_date"])]
    iw = [window_return(iwm, a, z) for a, z in zip(d["entry_date"], d["exit_date"])]
    return (f"| {label} | {len(d)} | {d['net'].median():+.1%} | {d['net'].mean():+.1%} | {d['days'].median():.0f} "
            f"| {ann.median():+.1%} | {(d['net'] - np.array(cash)).mean():+.1%} | {(d['net'] - np.array(iw)).mean():+.1%} "
            f"| {(d['net'] <= -0.2).mean():.0%} |")


def main() -> None:
    data = b.load()
    t = pd.read_parquet(b.DATA / "SHARADAR_TICKERS.parquet")
    t = t[t["table"] == "SEP"]
    t["cik"] = t["secfilings"].str.extract(r"CIK=(\d+)")[0].astype(float)
    cik_map = t.dropna(subset=["cik"]).groupby(t["cik"].dropna().astype(int))["ticker"].apply(list).to_dict()
    bil, iwm = bench("BIL"), bench("IWM")
    saved = b.RESULTS / "deals_backtest_takeovers.csv"
    if "--reuse" in sys.argv and saved.exists():
        tk = pd.read_csv(saved, parse_dates=["filed", "entry_date", "exit_date"])
    else:
        tk = takeovers(data, cik_map)
        tk.to_csv(saved, index=False)
    head = "| Group | Deals | Median net | Mean net | Median days held | Median annualised | Mean vs T-bills | Mean vs IWM | Lost >20% |"
    sep = "|---|---|---|---|---|---|---|---|---|"
    tr, te = tk[tk["filed"] <= TRAIN_END], tk[tk["filed"] > TRAIN_END]
    L = ["# Odd situations, mechanically: merger arbitrage and spin-offs (2016-2025, no AI)", "",
         f"{len(tk)} takeover targets found (first deal filing per company, priced in Sharadar). Offer price read "
         f"from the filing for {tk['offer'].notna().mean():.0%}; cash deals {tk['cash'].mean():.0%}. Returns after "
         "trading costs, held to payout or 18 months; failed delistings count at half the last trade.", "",
         "## Choosing the rule on 2016-2020 deals", "", head, sep]
    rules = {}
    for thr in (0.0, 0.03, 0.05, 0.08, 0.12, 0.20):
        for small in (False, True):
            m = lambda d, thr=thr, small=small: d[d["cash"] & (d["spread"] >= thr) & (d["spread"] <= 0.6)
                                                  & ((d["dollar_volume"] < 5e6) if small else True)]
            name = f"cash deals, spread {thr:.0%}+" + (" , small (<$5M a day)" if small else "")
            rules[name] = m
            L.append(summarize(m(tr), bil, iwm, name))
    L.append(summarize(tr, bil, iwm, "every takeover target (no rule)"))
    # pick the rule with the best mean excess over T-bills on train, at least 40 deals
    def score(name):
        d = rules[name](tr)
        if len(d) < 40:
            return -np.inf
        cash = [window_return(bil, a, z) for a, z in zip(d["entry_date"], d["exit_date"])]
        return (d["net"] - np.array(cash)).mean()
    best = max(rules, key=score)
    L += ["", f"Chosen on 2016-2020: **{best}**.", "", "## Sealed test: deals filed 2021-2025, scored once", "",
          head, sep, summarize(rules[best](te), bil, iwm, best + " (chosen)"),
          summarize(te, bil, iwm, "every takeover target (no rule)"), ""]
    sp = spinoffs(data, cik_map)
    sp.to_csv(b.RESULTS / "deals_backtest_spinoffs.csv", index=False)
    L += ["## Spin-offs: buy on the 20th trading day, hold 12 months", "",
          "| Period | Spin-offs | Median net | Mean net | Mean vs IWM | Share beating IWM | Lost >30% |", "|---|---|---|---|---|---|---|"]
    for lab, d in (("2016-2020", sp[sp["filed"] <= TRAIN_END]), ("2021-2025", sp[sp["filed"] > TRAIN_END])):
        if d.empty:
            continue
        iw = np.array([window_return(iwm, a, a + pd.DateOffset(months=12)) for a in d["entry_date"]])
        L.append(f"| {lab} | {len(d)} | {d['net'].median():+.1%} | {d['net'].mean():+.1%} | {(d['net'] - iw).mean():+.1%} "
                 f"| {(d['net'] > iw).mean():.0%} | {(d['net'] <= -0.3).mean():.0%} |")
    OUT.write_text("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
