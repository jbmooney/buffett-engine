"""Monthly check: which shortlisted stocks now trade below their buy-below price?

Refreshes prices only; intrinsic values and buy-below prices come from the last full
run (results/phase3_buy_list.csv). Re-run phases 1-3 after new 10-Ks to refresh values.

Usage:  python run_alerts.py
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd

from buffett import fetch, valuation as val

OUT = Path(__file__).parent / "results"


def main() -> None:
    bl = pd.read_csv(OUT / "phase3_buy_list.csv")
    rows = []
    for _, r in bl.iterrows():
        px = val.price_frame(fetch.fetch_prices(r.symbol, refresh=True))
        price = float(px["close"].iloc[-1]) if not px.empty else float("nan")
        gap = price / r.buy_below - 1 if pd.notna(r.buy_below) and r.buy_below > 0 else float("nan")
        rows.append({"symbol": r.symbol, "name": r["name"], "moat": r.moat_width, "price": price,
                     "buy_below": r.buy_below, "intrinsic_value": r.intrinsic_value_per_share, "gap_to_buy": gap})
    df = pd.DataFrame(rows).sort_values("gap_to_buy")
    df.to_csv(OUT / "alerts_latest.csv", index=False)
    buys = df[df.gap_to_buy <= 0]
    near = df[(df.gap_to_buy > 0) & (df.gap_to_buy <= 0.15)]
    L = [f"# Buy-price check, {pd.Timestamp.today():%Y-%m-%d}", ""]
    L.append("**Below buy price:** " + (", ".join(f"{r.symbol} ${r.price:,.0f} (buy below ${r.buy_below:,.0f})"
                                                   for _, r in buys.iterrows()) or "none"))
    L.append("")
    L.append("**Within 15%:** " + (", ".join(f"{r.symbol} ${r.price:,.0f} vs ${r.buy_below:,.0f}"
                                            for _, r in near.iterrows()) or "none"))
    L += ["", "| Ticker | Moat | Price | Buy below | Gap |", "|---|---|---|---|---|"]
    for _, r in df.iterrows():
        g = "" if pd.isna(r.gap_to_buy) else f"{r.gap_to_buy:+.0%}"
        bb = "" if pd.isna(r.buy_below) else f"${r.buy_below:,.0f}"
        L.append(f"| {r.symbol} | {r.moat} | ${r.price:,.0f} | {bb} | {g} |")
    (OUT / "alerts_latest.md").write_text("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
