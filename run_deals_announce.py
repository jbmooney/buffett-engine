"""Announcement-day merger arbitrage (2016-2025, no AI, free data).

run_deals_backtest.py bought takeover targets after the first deal document (DEFM14A / SC 14D9), weeks or months
after the deal was announced, when most of the spread is gone. This buys earlier: at the first close after the
target's own 8-K reporting item 1.01 (entry into a material definitive agreement), the filing that announces the
merger agreement. Same deals, same offer prices, same exits (paid out at delisting, or sold after 18 months) and
the fund's trading costs.

Rule chosen on deals announced 2016-2020, scored once on 2021-2025.

Known bias, disclosed in the report: the deal list starts from deals that reached a definitive proxy or a
14D-9, so deals that broke between announcement and that filing are missing. They are few (tender offers file
the 14D-9 within about ten business days; mergers file the definitive proxy about two months in) but each one
loses, so the report gives a bound for them.

Usage: python run_deals_announce.py
"""
from __future__ import annotations

import json
import time
from pathlib import Path

import numpy as np
import pandas as pd
import requests

import run_sharadar_backtest as b
from buffett import events
from buffett.fetch import _sec_limiter
from run_deals_backtest import (TAKEOVER_FORMS, TRAIN_END, all_filings, bench, side_cost, summarize,
                                window_return)

SUBS = Path.home() / ".cache" / "stage1" / "subs"
OUT = b.RESULTS / "deals_announcement.md"
LOOKBACK = 150        # days before the first deal document in which to look for the announcement 8-K


def _get_json(url: str) -> dict | None:
    for attempt in range(5):
        _sec_limiter.wait()
        try:
            r = requests.get(url, headers=events.HEADERS, timeout=60)
        except requests.RequestException:
            time.sleep(2 ** attempt)
            continue
        if r.status_code == 200:
            return r.json()
        if r.status_code == 404:
            return None
        time.sleep(2 ** attempt)
    raise RuntimeError(f"SEC kept failing: {url}")


def eightks(cik: int) -> pd.DataFrame:
    """Every 8-K (and 8-K/A) the company filed, with its item numbers, from the EDGAR submissions API."""
    SUBS.mkdir(parents=True, exist_ok=True)
    f = SUBS / f"{cik}.json"
    if f.exists():
        return pd.read_json(f, convert_dates=["date"])
    j = _get_json(f"https://data.sec.gov/submissions/CIK{cik:010d}.json")
    parts = []
    if j:
        parts.append(j["filings"]["recent"])
        for extra in j["filings"].get("files", []):
            if extra.get("filingTo", "9999") >= "2015-06-01":
                e = _get_json(f"https://data.sec.gov/submissions/{extra['name']}")
                if e:
                    parts.append(e)
    rows = []
    for p in parts:
        for form, date, items, acc in zip(p["form"], p["filingDate"], p["items"], p["accessionNumber"]):
            if form in ("8-K", "8-K/A"):
                rows.append({"form": form, "date": date, "items": items, "acc": acc})
    d = pd.DataFrame(rows, columns=["form", "date", "items", "acc"])
    d.to_json(f, orient="records", date_format="iso")
    d["date"] = pd.to_datetime(d["date"])
    return d


def announcement(cik: int, first_doc: pd.Timestamp) -> pd.Timestamp | None:
    """Filing date of the latest original 8-K with item 1.01 in the LOOKBACK days up to the first deal document."""
    d = eightks(cik)
    if d.empty:
        return None
    d = d[(d["form"] == "8-K") & d["items"].astype(str).str.contains(r"\b1\.01\b")
          & (d["date"] <= first_doc) & (d["date"] >= first_doc - pd.Timedelta(days=LOOKBACK))]
    return d["date"].max() if len(d) else None


def deals() -> pd.DataFrame:
    """The takeover list run_deals_backtest.py built, with each target's CIK put back."""
    tk = pd.read_csv(b.RESULTS / "deals_backtest_takeovers.csv", parse_dates=["filed", "entry_date", "exit_date"])
    f = all_filings(set(TAKEOVER_FORMS)).sort_values("filed").drop_duplicates("cik", keep="first")
    t = pd.read_parquet(b.DATA / "SHARADAR_TICKERS.parquet")
    t = t[t["table"] == "SEP"]
    t["cik"] = t["secfilings"].str.extract(r"CIK=(\d+)")[0].astype(float)
    pairs = set(zip(t["ticker"], t["cik"].fillna(-1).astype(int)))
    m = tk.merge(f[["cik", "filed", "form"]], on=["filed", "form"], how="left")
    m = m[[(tic, int(c)) in pairs for tic, c in zip(m["ticker"], m["cik"].fillna(-1))]]
    return m.drop_duplicates(["ticker", "filed"])


def main() -> None:
    data = b.load()
    adj, unadj, dv30, act = data["adj"], data["unadj"], data["dv30"], data["actions"]
    d = deals()
    print(f"{len(d)} deals with a CIK; fetching 8-K lists", flush=True)
    d["announced"] = [announcement(int(c), f) for c, f in zip(d["cik"], d["filed"])]
    found = d.dropna(subset=["announced"]).copy()
    rows = []
    for r in found.itertuples():
        i = adj.index.searchsorted(r.announced, side="right")
        if i >= len(adj) or r.ticker not in adj.columns or not np.isfinite(unadj.iat[i, unadj.columns.get_loc(r.ticker)]):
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
            continue
        dv = dv30.at[t0, r.ticker]
        c = side_cost(dv)
        rows.append({"announced": r.announced, "filed": r.filed, "form": r.form, "ticker": r.ticker,
                     "entry_date": t0, "entry": p0, "offer": r.offer, "cash": bool(r.cash),
                     "spread": r.offer / p0 - 1 if r.offer > 0 else np.nan,
                     "later_spread": r.spread, "lead_days": (r.filed - r.announced).days,
                     "exit_date": exit_d, "how": how, "dollar_volume": dv,
                     "net": (a1 / a0) * (1 - c) / (1 + c) - 1, "days": max((exit_d - t0).days, 1)})
    x = pd.DataFrame(rows)
    x.to_csv(b.RESULTS / "deals_announcement.csv", index=False)

    bil, iwm = bench("BIL"), bench("IWM")
    head = "| Group | Deals | Median net | Mean net | Median days held | Median annualised | Mean vs T-bills | Mean vs IWM | Lost >20% |"
    sep = "|---|---|---|---|---|---|---|---|---|"
    tr, te = x[x["announced"] <= TRAIN_END], x[x["announced"] > TRAIN_END]

    def excess(dd: pd.DataFrame) -> float:
        cash = [window_return(bil, a, z) for a, z in zip(dd["entry_date"], dd["exit_date"])]
        return float((dd["net"] - np.array(cash)).mean())

    def ex_top5(dd: pd.DataFrame) -> float:
        return float(dd["net"].drop(dd["net"].nlargest(5).index).mean()) if len(dd) > 10 else np.nan

    rules = {}
    for lo in (0.0, 0.03, 0.05, 0.08, 0.12):
        for hi in (0.25, 0.6):
            for small in (False, True):
                name = f"cash deals, spread {lo:.0%} to {hi:.0%}" + (", small (<$5M a day)" if small else "")
                rules[name] = (lambda dd, lo=lo, hi=hi, small=small:
                               dd[dd["cash"] & (dd["spread"] >= lo) & (dd["spread"] <= hi)
                                  & ((dd["dollar_volume"] < 5e6) if small else True)])
    L = ["# Announcement-day merger arbitrage (2016-2025, no AI)", "",
         f"Of {len(d)} takeover targets from the earlier deals test, {len(found)} had their own 8-K with item 1.01 "
         f"(merger agreement) in the {LOOKBACK} days before the first deal document, and {len(x)} could be priced "
         "and closed out. Entry at the first close after that 8-K's filing date; offer price from the deal "
         "document; held to payout (delisting) or 18 months; fund trading costs both ways; failed delistings at half "
         f"the last trade. Median lead over the old entry: {x['lead_days'].median():.0f} days. Median spread at "
         f"announcement entry {x.loc[x['cash'], 'spread'].median():+.1%} vs {x.loc[x['cash'], 'later_spread'].median():+.1%} "
         "at the old (later) entry, for cash deals.", "",
         "## Choosing the rule on deals announced 2016-2020", "", head, sep]
    scored = {}
    for name, m in rules.items():
        dd = m(tr)
        L.append(summarize(dd, bil, iwm, name))
        scored[name] = excess(dd) if len(dd) >= 40 else -np.inf
    L.append(summarize(tr, bil, iwm, "every target (no rule)"))
    best = max(scored, key=scored.get)
    bt, bs = rules[best](tr), rules[best](te)
    L += ["", f"Chosen on 2016-2020 (best mean excess over T-bills, at least 40 deals): **{best}**.", "",
          "## Sealed test: deals announced 2021-2025, scored once", "", head, sep,
          summarize(bs, bil, iwm, best + " (chosen)"), summarize(te, bil, iwm, "every target (no rule)"), "",
          "## Robustness", "",
          "| Period | Deals | Mean net | Mean without the 5 best | Median | Share that lost money | Worst |",
          "|---|---|---|---|---|---|---|"]
    for lab, dd in (("2016-2020 (train)", bt), ("2021-2025 (test)", bs)):
        if len(dd):
            L.append(f"| {lab} | {len(dd)} | {dd['net'].mean():+.1%} | {ex_top5(dd):+.1%} | {dd['net'].median():+.1%} "
                     f"| {(dd['net'] < 0).mean():.0%} | {dd['net'].min():+.0%} ({dd.loc[dd['net'].idxmin(), 'ticker']}) |")
    L += ["", "By year announced (chosen rule):", "", "| Year | Deals | Mean net | Mean vs T-bills | Lost >20% |", "|---|---|---|---|---|"]
    allr = rules[best](x)
    for y, dd in allr.groupby(allr["announced"].dt.year):
        L.append(f"| {y} | {len(dd)} | {dd['net'].mean():+.1%} | {excess(dd):+.1%} | {(dd['net'] <= -0.2).mean():.0%} |")
    # what a fund that only did this would earn: deals overlap, so turn per-deal results into a yearly figure by
    # giving each deal an equal slot and assuming idle money in T-bills (an upper bound on how fast money turns).
    L += ["", "## Leak audit and biases", "",
          "- Entry uses only the 8-K's filing date (public by that day's close at the latest); the fill is the next close.",
          "- The offer price comes from the later deal document. If the bid was raised in between, that later price "
          "overstates the spread seen on announcement day: it can change which deals pass the spread rule (a small "
          "look-ahead), though not the returns, which come from market prices.",
          "- Survivorship: deals that broke before a definitive proxy or 14D-9 are missing. If 3% of announced deals "
          "broke that early and each lost 30%, the true mean per deal is about 1 point lower than shown.",
          "- Rule chosen on 2016-2020 only; the 2021-2025 rows were computed once, after the choice.", ""]
    OUT.write_text("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
