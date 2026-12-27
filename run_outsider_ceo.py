"""Backlog item (e), 27 Dec 2026: a new CEO from outside the company who then buys shares in the open market.

Event, all from the SEC's quarterly Form 3/4/5 data sets (~/.cache/stage1/f345, 2016-2025), dated by FILING date:
* new outsider CEO: a reporting owner whose title names the CEO ("chief executive", "CEO") files his or her
  first Form 3/4 at a company, with no earlier Form 3/4/5 of that person at that company in the data, at a
  company that already had insider filings at least a year earlier (so IPOs and new listings are out);
* bought: the same person files a Form 4 open-market purchase (code P) within 90 days of that first filing.

Test: monthly cohorts from the point-in-time universe panel of run_redline.py (US non-financials, $100M-$10B,
$2+, $250k+/day). At each month start, the names whose event (first filing, or first purchase) was filed in
the previous 3 months; equal weight, 12-month hold (6-month shown too), net of the fund's round-trip cost by
liquidity tier. Compared with the whole panel and with IWM/SPY. Rules chosen on 2017-2020 cohorts, then one
look at the sealed 2021-2024 cohorts. Medians, share losing >30%, years ahead, without the 5 biggest
contributors and without the best year are reported. $0, no AI.
"""
from __future__ import annotations

import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

import run_redline as rl

S1 = Path.home() / ".cache" / "stage1"
EVENTS = S1 / "ceo_events.parquet"
OUT = Path(__file__).resolve().parent / "results" / "outsider_ceo.md"
TRAIN = (pd.Timestamp("2017-01-01"), pd.Timestamp("2020-12-01"))
TEST = (pd.Timestamp("2021-01-01"), pd.Timestamp("2024-11-01"))
WINDOW = pd.DateOffset(months=3)


def load_forms() -> pd.DataFrame:
    rows = []
    for z in sorted((S1 / "f345").glob("*.zip")):
        Z = zipfile.ZipFile(z)
        rd = lambda n, c: pd.read_csv(Z.open(n), sep="\t", usecols=c, dtype=str, quoting=3, on_bad_lines="skip")
        sub = rd("SUBMISSION.tsv", ["ACCESSION_NUMBER", "FILING_DATE", "DOCUMENT_TYPE", "ISSUERCIK"])
        own = rd("REPORTINGOWNER.tsv", ["ACCESSION_NUMBER", "RPTOWNERCIK", "RPTOWNER_RELATIONSHIP", "RPTOWNER_TITLE"])
        tr = rd("NONDERIV_TRANS.tsv", ["ACCESSION_NUMBER", "TRANS_CODE", "TRANS_SHARES", "TRANS_PRICEPERSHARE",
                                       "TRANS_ACQUIRED_DISP_CD"])
        tr = tr[(tr["TRANS_CODE"] == "P") & (tr["TRANS_ACQUIRED_DISP_CD"] == "A")].copy()
        tr["value"] = pd.to_numeric(tr["TRANS_SHARES"], errors="coerce") * pd.to_numeric(tr["TRANS_PRICEPERSHARE"], errors="coerce")
        buy = tr.groupby("ACCESSION_NUMBER")["value"].sum()
        f = sub.merge(own, on="ACCESSION_NUMBER")
        f["buy_value"] = f["ACCESSION_NUMBER"].map(buy)
        rows.append(f)
        print(z.name, len(f), flush=True)
    F = pd.concat(rows, ignore_index=True)
    F["filed"] = pd.to_datetime(F["FILING_DATE"], format="%d-%b-%Y", errors="coerce")
    F["cik"] = pd.to_numeric(F["ISSUERCIK"], errors="coerce")
    F = F.dropna(subset=["filed", "cik"])
    return F[F["DOCUMENT_TYPE"].isin(["3", "3/A", "4", "4/A", "5", "5/A"])]


def events() -> pd.DataFrame:
    F = load_forms()
    first_issuer = F.groupby("cik")["filed"].min()
    first = F.sort_values("filed").drop_duplicates(["cik", "RPTOWNERCIK"])          # each person's first filing there
    t = first["RPTOWNER_TITLE"].fillna("").str.lower()
    ceo = t.str.contains("chief executive") | t.str.contains(r"\bceo\b")
    E = first[ceo & (first["filed"] >= first["cik"].map(first_issuer) + pd.Timedelta(days=365))]
    E = E[["cik", "RPTOWNERCIK", "filed", "RPTOWNER_TITLE"]].rename(columns={"filed": "appointed"})
    B = F[F["buy_value"] > 0][["cik", "RPTOWNERCIK", "filed", "buy_value"]]
    m = E.merge(B, on=["cik", "RPTOWNERCIK"], how="left")
    m = m[(m["filed"] >= m["appointed"]) & (m["filed"] <= m["appointed"] + pd.Timedelta(days=90))]
    fb = m.sort_values("filed").groupby(["cik", "RPTOWNERCIK"]).agg(bought=("filed", "first"), buy_value=("buy_value", "sum"))
    E = E.join(fb, on=["cik", "RPTOWNERCIK"])
    E.to_parquet(EVENTS)
    return E


def cohorts(P: pd.DataFrame, E: pd.DataFrame, col: str, min_value: float = 0.0, hz: str = "fwd_12m") -> pd.DataFrame:
    e = E.dropna(subset=[col])
    if min_value:
        e = e[e["buy_value"] >= min_value]
    out = []
    for d, g in P.groupby("date"):
        w = e[(e[col] < d) & (e[col] >= d - WINDOW)]
        h = g[g["cik"].isin(set(w["cik"]))]
        if len(h):
            out.append(h.assign(net=h[hz] - h["cost"]))
    return pd.concat(out) if out else pd.DataFrame()


def stats(C: pd.DataFrame, base: pd.Series, bm: pd.DataFrame, lo, hi, hz_years: float) -> dict:
    C = C[(C["date"] >= lo) & (C["date"] <= hi)]
    if C.empty:
        return {"cohorts": 0}
    per = C.groupby("date")["net"].mean()
    ex = per - base.reindex(per.index)
    yr = ex.groupby(per.index.year).mean()
    ann = lambda x: (1 + x) ** (1 / hz_years) - 1
    # without the 5 biggest contributors (by summed excess over the cohort mean)
    top = C.assign(c=C["net"]).groupby("ticker")["c"].sum().nlargest(5).index
    per5 = C[~C["ticker"].isin(top)].groupby("date")["net"].mean()
    best = yr.idxmax() if len(yr) else None
    per_nb = per[per.index.year != best] if best else per
    return {"cohorts": len(per), "names_per": round(C.groupby("date").size().mean(), 1), "events": C["ticker"].nunique(),
            "net": ann(per.mean()), "median": C["net"].median(), "lost30": (C["net"] <= -0.3).mean(),
            "base": ann(base.reindex(per.index).mean()), "iwm": ann(bm["IWM"].reindex(per.index).mean()),
            "spy": ann(bm["SPY"].reindex(per.index).mean()), "no_top5": ann(per5.mean()),
            "no_best_year": ann(per_nb.mean()), "best_year": best,
            "ahead_months": (ex > 0).mean(), "years_ahead": f"{(yr > 0).sum()}/{len(yr)}"}


def main() -> None:
    E = pd.read_parquet(EVENTS) if EVENTS.exists() else events()
    P = pd.read_parquet(rl.PANEL)
    P["cost"] = 2 * P["dv"].map(rl.side_cost)
    res = {}
    for hz, yrs, months in (("fwd_12m", 1.0, 12), ("fwd_6m", 0.5, 6)):
        Q = P[P[hz].notna()]
        base = Q.assign(net=Q[hz] - Q["cost"]).groupby("date")["net"].mean()
        bm = {}
        for sym in ("IWM", "SPY"):
            px = rl.b.yahoo(sym)
            bm[sym] = {d: float(px.asof(d + pd.DateOffset(months=months)) / px.asof(d) - 1) for d in base.index}
        bm = pd.DataFrame(bm)
        for name, col, mv in (("new outsider CEO", "appointed", 0), ("outsider CEO who bought", "bought", 0),
                              ("outsider CEO who bought $100k+", "bought", 1e5)):
            C = cohorts(Q, E, col, mv, hz)
            res[(hz, name)] = {"train": stats(C, base, bm, *TRAIN, yrs), "test": stats(C, base, bm, *TEST, yrs)}
    write(E, res)


def fmt(v, k="") -> str:
    if isinstance(v, float) and k == "names_per":
        return f"{v:.1f}"
    if isinstance(v, float):
        return f"{v:+.1%}" if abs(v) < 5 else f"{v:.1f}"
    return str(v)


def write(E: pd.DataFrame, res: dict) -> None:
    keys = ["cohorts", "events", "names_per", "net", "median", "lost30", "base", "iwm", "spy", "no_top5",
            "no_best_year", "best_year", "ahead_months", "years_ahead"]
    L = ["# Backlog (e): new outsider CEO, then an open-market buy (27 Dec 2026)", "",
         f"Events in the Form 3/4 data 2016-2025: {len(E):,} new outside CEOs (first filing at a company with "
         f"filings a year earlier); {E['bought'].notna().sum():,} of them bought shares in the open market within "
         f"90 days ({(E['buy_value'] >= 1e5).sum():,} for $100k or more).", "",
         "Cohorts: names in the run_redline universe panel whose event was filed in the 3 months before the month "
         "start; equal weight; net of round-trip cost. Annualised. Train = 2017-2020 cohorts, test = sealed "
         "2021-2024 cohorts (looked at once).", ""]
    for hz in ("fwd_12m", "fwd_6m"):
        L += [f"## Hold {'12' if hz == 'fwd_12m' else '6'} months", "",
              "| rule | window | " + " | ".join(keys) + " |", "|" + "---|" * (len(keys) + 2)]
        for (h, name), r in res.items():
            if h != hz:
                continue
            for w in ("train", "test"):
                L.append(f"| {name} | {w} | " + " | ".join(fmt(r[w].get(k, ""), k) for k in keys) + " |")
        L.append("")
    OUT.write_text("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
