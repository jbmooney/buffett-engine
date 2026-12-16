"""Phase 2: Owner Earnings valuation of the Phase 1 shortlist, plus a buying-window backtest.

Usage:  python run_phase2.py [--min-score 6]
Needs results/ranked_main.csv from run_phase1.py. Outputs go to ./results/.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

from buffett import fetch, normalize, valuation as val

OUT = Path(__file__).parent / "results"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--min-score", type=float, default=6.0,
                    help="Phase 1 score needed to be valued (default 6 = at most one failed test)")
    args = ap.parse_args()

    ranked = pd.read_csv(OUT / "ranked_main.csv")
    short = ranked[ranked.rankable & (ranked.score >= args.min_score)]
    uni = fetch.load_sp500().set_index("Symbol")
    tsy = val.treasury_yield(fetch.fetch_prices("^TNX"))
    spy = val.price_frame(fetch.fetch_prices("SPY"))
    spy_fwd = {k: spy["adjclose"].shift(-k) / spy["adjclose"] - 1 for k in (12, 36)}
    current_rate = max(val.HURDLE, float(tsy.iloc[-1]))

    snaps, months, hist = [], [], []
    for _, r in short.iterrows():
        sym = r.symbol
        facts = fetch.fetch_companyfacts(int(uni.at[sym, "CIK"]))
        panel, _ = normalize.annual_panel(facts, r.sub_industry)
        panel = panel.dropna(subset=["net_income"])
        raw = fetch.fetch_prices(sym)
        px = val.price_frame(raw)
        shares = val.share_history(facts, panel, val.split_events(raw))
        mcap = val.monthly_market_cap(px, shares)

        now = val.value_at(panel, current_rate)
        last_mcap = float(mcap.dropna().iloc[-1]) if mcap.notna().any() else np.nan
        last_price = float(px["close"].iloc[-1]) if not px.empty else np.nan
        iv = now["intrinsic_value"]
        snap = {"symbol": sym, "name": r["name"], "phase1_rank": r["rank"], "phase1_passed": f"{r.passed}/{r.evaluated}",
                **now, "market_cap": last_mcap, "price": last_price, "price_date": px.index[-1] if not px.empty else None,
                "intrinsic_value_per_share": iv / last_mcap * last_price if last_mcap > 0 and iv > 0 else np.nan,
                "discount_to_iv": 1 - last_mcap / iv if iv > 0 else np.nan,
                "iv_at_8pct": val.dcf(now["owner_earnings_base"], now["growth"], 0.08) + now["net_cash"]}

        vh, m = val.backtest(panel, px, mcap, tsy)
        if not m.empty:
            m = m.assign(symbol=sym)
            for k in (12, 36):
                m[f"spy_fwd_{k}m"] = spy_fwd[k].reindex(m.index)
            months.append(m.reset_index(names="month"))
            snap["months_tested"] = len(m)
            snap["first_test_month"] = f"{m.index[0]:%Y-%m}"
            snap["share_months_at_25pct_discount"] = m["buy_25"].mean()
            snap["buy_windows_25pct"] = "; ".join(val.windows(m, "buy_25"))
            snap["buy_windows_50pct"] = "; ".join(val.windows(m, "buy_50"))
            snap["median_historical_discount"] = m["discount"].median()
        hist.append(vh.assign(symbol=sym))
        snaps.append(snap)

    snap = pd.DataFrame(snaps).sort_values("discount_to_iv", ascending=False)
    snap.to_csv(OUT / "phase2_valuation.csv", index=False)
    mm = pd.concat(months)
    mm.to_csv(OUT / "phase2_backtest_months.csv", index=False)
    pd.concat(hist).to_csv(OUT / "phase2_valuation_history.csv", index=False)
    write_report(snap, mm, current_rate)


def summarize(mm: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for label, mask in [("All months", pd.Series(True, index=mm.index)),
                        ("Price ≥25% below IV", mm.buy_25), ("Price ≥50% below IV", mm.buy_50),
                        ("Price above IV", mm.discount < 0)]:
        sub = mm[mask]
        row = {"Signal": label, "Stock-months": len(sub)}
        for k in (12, 36):
            ok = sub[f"fwd_{k}m"].notna()
            ex = sub.loc[ok, f"fwd_{k}m"] - sub.loc[ok, f"spy_fwd_{k}m"]
            row[f"Avg {k}m return"] = sub.loc[ok, f"fwd_{k}m"].mean()
            row[f"Avg {k}m vs S&P 500"] = ex.mean()
            row[f"Beat S&P {k}m"] = (ex > 0).mean()
        rows.append(row)
    return pd.DataFrame(rows)


def pct(x):
    return "" if pd.isna(x) else f"{x:+.0%}" if abs(x) < 10 else f"{x:+.0f}x"


def write_report(snap: pd.DataFrame, mm: pd.DataFrame, rate: float) -> None:
    L = ["# Phase 2 results: Owner Earnings valuation and buying windows", "",
         f"Discount rate today: {rate:.1%} (higher of 10% hurdle and the 10-year Treasury). "
         f"Terminal growth {val.TERMINAL_GROWTH:.1%}. Growth capped at {val.GROWTH_CAP:.0%}.", "",
         "## Today: price vs intrinsic value", "",
         "| Ticker | P1 rank | Owner earnings (3y avg) | Growth used | Intrinsic value/share | Price | Discount | Value at 8% |",
         "|---|---|---|---|---|---|---|---|"]
    for _, r in snap.iterrows():
        iv8 = r.iv_at_8pct / r.market_cap * r.price if r.market_cap > 0 else np.nan
        L.append(f"| {r.symbol} | {r.phase1_rank} | ${r.owner_earnings_base / 1e9:,.1f}B | {r.growth:.1%} | "
                 f"${r.intrinsic_value_per_share:,.0f} | ${r.price:,.0f} | {pct(r.discount_to_iv)} | ${iv8:,.0f} |"
                 if pd.notna(r.intrinsic_value_per_share) else
                 f"| {r.symbol} | {r.phase1_rank} | | | n/a | ${r.price:,.0f} | | |")
    L += ["", "Discount = 1 − market cap / intrinsic value. Positive means the stock trades below value.", "",
          "## Backtest: did buying below intrinsic value pay?", "",
          "Each month, the stock's market cap is compared with the intrinsic value computed from the "
          "last 10-K known at the time (filed ~3 months after year end). Forward returns include dividends.", ""]
    s = summarize(mm)
    cols = list(s.columns)
    L += ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    for _, r in s.iterrows():
        L.append("| " + " | ".join(str(r[c]) if c in ("Signal", "Stock-months")
                                   else (f"{r[c]:.0%}" if "Beat" in c else pct(r[c])) for c in cols) + " |")
    L += ["", "## Buying windows (≥25% below intrinsic value)", "", "| Ticker | Windows | Share of months |", "|---|---|---|"]
    for _, r in snap.sort_values("phase1_rank").iterrows():
        if isinstance(r.get("buy_windows_25pct"), str) and r.buy_windows_25pct:
            L.append(f"| {r.symbol} | {r.buy_windows_25pct} | {r.share_months_at_25pct_discount:.0%} |")
    (OUT / "phase2_report.md").write_text("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
