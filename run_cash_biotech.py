"""Drug developers trading below their net cash (19 Dec 2026, Jonathan: why did the AI kill names that made
27.5% a year?). In the blinded Partnership test the kill filter's victims were mostly cash-burning biotechs
priced below their cash; a few multi-baggers (trial wins) carried the basket. Is "buy every biotech below
net cash" a real, repeatable pattern, or nine lucky Junes?

Monthly 2017-01 .. 2025-11 on Sharadar (survivorship-free). Universe: SIC 2834/2835/2836/8731, traded >= $1,
>= $250k a day (the fund's floor; a second run drops the floor to $50k at 3-5% costs a side). Net cash =
cash + short-term investments - total liabilities, from the last 10-Q/10-K filed before the month.
Rules chosen on formation months 2017-2020, scored once on 2021-01 .. 2025-11. Hold 12 months, equal
weight, round-trip costs by liquidity.

    python run_cash_biotech.py    # writes results/cash_biotech.md
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd

import run_sharadar_backtest as b

OUT = b.RESULTS / "cash_biotech.md"
LIQ = json.loads((b.HERE / "paper" / "fund" / "config.json").read_text())["liquidity"]
SIC = {2834, 2835, 2836, 8731}
TRAIN = (pd.Timestamp("2017-01-01"), pd.Timestamp("2020-12-01"))
TEST = (pd.Timestamp("2021-01-01"), pd.Timestamp("2025-11-01"))


def side(dv: float) -> float:
    if dv < LIQ["min_dollar_volume"]:
        return 0.03 if dv >= 1e5 else 0.05
    return next(c for floor, c in LIQ["cost_tiers"] if dv >= floor)


def build(data, floor: float) -> pd.DataFrame:
    adj, raw, unadj, dv30, act = data["adj"], data["raw"], data["unadj"], data["dv30"], data["actions"]
    tk = data["tickers"]
    bio = set(tk.index[tk["siccode"].isin(SIC)])
    rows = []
    for d in pd.date_range("2017-01-01", "2025-11-01", freq="MS"):
        i = adj.index.searchsorted(d, side="right")
        t0 = adj.index[i]
        f = b.facts(data["sf"], d)
        f = f[f.index.isin(bio) & ~f.index.duplicated()]
        f["shares"] = b.shares_used(f)
        f["mcap"] = raw.loc[t0].reindex(f.index) * f["shares"]
        f["traded"], f["dv"] = unadj.loc[t0].reindex(f.index), dv30.loc[t0].reindex(f.index)
        f = f[(f["traded"] >= 1) & (f["dv"] >= floor) & (f["mcap"] > 0)]
        net = f["cashneq"].fillna(0) + f["investmentsc"].fillna(0) - f["liabilities"].fillna(0)
        f["p_cash"] = np.where(net > 0, f["mcap"] / net, np.nan)
        burn = (-f["ocf"]).clip(lower=0)
        f["runway_m"] = np.where(burn > 0, net / (burn / 12), np.inf)
        f["dilution_2y"] = f["shares"] / f["shares_2y"] - 1
        f["fwd"] = b.forward(adj, act, f.index, d, 12).reindex(f.index)
        f["cost"] = 2 * f["dv"].map(side)
        f["date"] = d
        rows.append(f[["date", "mcap", "dv", "p_cash", "runway_m", "dilution_2y", "fwd", "cost"]]
                    .rename_axis("ticker").reset_index())
        print(d.date(), len(f), flush=True)
    return pd.concat(rows).dropna(subset=["fwd"])


def bench():
    out = {}
    for s in ("IWM", "SPY", "XBI"):
        px = b.yahoo(s)
        out[s] = {d: float(px.asof(d + pd.DateOffset(months=12)) / px.asof(d) - 1)
                  for d in pd.date_range("2017-01-01", "2025-11-01", freq="MS") if d + pd.DateOffset(months=12) <= px.index[-1]}
    return pd.DataFrame(out)


def stats(F, mask, bm, lo, hi):
    G = F[mask & F["date"].between(lo, hi)].assign(net=lambda x: x["fwd"] - x["cost"])
    if G.empty:
        return None
    m = G.groupby("date")["net"].mean()
    allbio = F[F["date"].between(lo, hi)].assign(net=lambda x: x["fwd"] - x["cost"]).groupby("date")["net"].mean()
    yr = (m - bm["XBI"].reindex(m.index)).groupby(m.index.year).mean()
    contrib = G.groupby("ticker")["net"].sum().sort_values(ascending=False)
    top5 = list(contrib.index[:5])
    m5 = G[~G["ticker"].isin(top5)].groupby("date")["net"].mean()
    return {"months": len(m), "names": G.groupby("date").size().mean(), "mean": m.mean(), "median": G["net"].median(),
            "lost30": (G["net"] <= -0.3).mean(), "doubled": (G["net"] >= 1).mean(),
            "all_bio": allbio.reindex(m.index).mean(), "xbi": bm["XBI"].reindex(m.index).mean(),
            "iwm": bm["IWM"].reindex(m.index).mean(), "spy": bm["SPY"].reindex(m.index).mean(),
            "ahead_xbi": f"{(yr > 0).sum()}/{len(yr)}",
            "no_top5": m5.mean(), "top5": ", ".join(top5),
            "ir": float(yr.mean() / yr.std()) if len(yr) > 1 and yr.std() > 0 else np.nan}


def row(name, s):
    if s is None:
        return f"| {name} | 0 |" + " |" * 12
    return (f"| {name} | {s['months']} | {s['names']:.0f} | {s['mean']:+.1%} | {s['median']:+.1%} | {s['no_top5']:+.1%} | "
            f"{s['lost30']:.0%} | {s['doubled']:.0%} | {s['all_bio']:+.1%} | {s['xbi']:+.1%} | {s['iwm']:+.1%} | "
            f"{s['spy']:+.1%} | {s['ahead_xbi']} | {s['top5']} |")


def main():
    data = b.load()
    bm = bench()
    H = ["| Rule | Months | Names/month | Avg 12-month net | Median name | Avg without the 5 biggest contributors | Lost >30% | "
         "Doubled | All biotechs | XBI | IWM | SPY | Calendar years ahead of XBI | 5 biggest contributors |", "|" + "---|" * 14]
    L = ["# Drug developers below their net cash: a free, survivorship-free test", "", __doc__.split("\n\n")[1], ""]
    for label, floor in (("At the fund's $250k-a-day floor", LIQ["min_dollar_volume"]),
                         ("Thin stocks too ($50k a day and up; 3-5% costs a side below $250k)", 5e4)):
        F = build(data, floor)
        rules = {"below net cash (p < 1.0)": F["p_cash"] < 1.0,
                 "deep: below 0.75 x net cash": F["p_cash"] < 0.75,
                 "very deep: below 0.5 x net cash": F["p_cash"] < 0.5,
                 "below net cash, runway 2+ years": (F["p_cash"] < 1.0) & (F["runway_m"] >= 24),
                 "below net cash, dilution under 20% in 2 years": (F["p_cash"] < 1.0) & ~(F["dilution_2y"] > 0.2)}
        tr = {n: stats(F, m, bm, *TRAIN) for n, m in rules.items()}
        valid = {n: s for n, s in tr.items() if s and np.isfinite(s["ir"])}
        best = max(valid, key=lambda n: valid[n]["ir"]) if valid else None
        L += [f"## {label}", "", "### Training years 2017-2020 (choose)", ""] + H
        L += [row(n, s) for n, s in tr.items()]
        L += ["", f"Chosen on training years: **{best}**.", "", "### Sealed test 2021-2025 (scored once)", ""] + H
        if best:
            L.append(row(best, stats(F, rules[best], bm, *TEST)))
        L.append(row("below net cash (p < 1.0), the plain rule, for reference", stats(F, rules["below net cash (p < 1.0)"], bm, *TEST)))
        L.append("")
    L += ["Averages are of monthly cohorts with overlapping 12-month holds, so they are not a compound yearly "
          "return. Medians and 'without the best 5' show how much rests on a few trial wins."]
    OUT.write_text("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
