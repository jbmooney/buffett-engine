"""Backlog item (f), 28 Dec 2026: a new activist stake (first Schedule 13D) as a buy signal.

Event, from the SEC's quarterly EDGAR form indexes (~/.cache/buffett-engine/index/form_<y>Q<q>.idx, which
buffett/events.py downloads), dated by FILING date:
* an original Schedule 13D ("SC 13D", or "SCHEDULE 13D" after EDGAR's Dec 2024 change; amendments are out)
  on a company in the point-in-time universe panel of run_redline.py, with no other original 13D on that
  company in the 365 days before (so repeat filings by a group, or a second holder piling in, count once);
* the index lists one line per party of a filing (the subject company and each filer, same file name), so the
  subject is the party that is in that month's panel; filings where two parties are in the panel (a listed
  company buying into another) are put with "other filers";
* filer type from the filer's name: "investment firm" if it reads like a fund or adviser (Capital, Partners,
  Management, Fund, Advisors, Investment(s), Master, Opportunit-, Value, Asset, Holdings LP/L.P.), otherwise
  "other filers" (people, companies, family vehicles). This is the closest free proxy for an activist.

Test: the same monthly cohorts as run_outsider_ceo.py (names whose event was filed in the 3 months before the
month start; equal weight; 12-month hold, 6-month shown; net of round-trip cost by liquidity tier), against the
whole panel, IWM and SPY. Rules fixed on 2017-2020 cohorts, then one look at the sealed 2021-2024 cohorts.
$0, no AI.
"""
from __future__ import annotations

import re
from pathlib import Path

import pandas as pd

import run_redline as rl
from run_outsider_ceo import TEST, TRAIN, cohorts, fmt, stats

IDX = Path.home() / ".cache" / "buffett-engine" / "index"
EVENTS = Path.home() / ".cache" / "stage1" / "activist_events.parquet"
OUT = Path(__file__).resolve().parent / "results" / "activist_13d.md"
FIRM = re.compile(r"CAPITAL|PARTNERS|MANAGEMENT|\bFUND|ADVIS|INVESTMENT|MASTER|OPPORTUNIT|VALUE|\bASSET|"
                  r"\bL\.?P\.?$|GP\b|ACTIVIST|EQUITY", re.I)


def read_index() -> pd.DataFrame:
    rows = []
    for f in sorted(IDX.glob("form_*.idx")):
        y = int(f.stem[5:9])
        if not 2016 <= y <= 2025:
            continue
        for line in f.read_text(errors="ignore").splitlines():
            if not (line.startswith("SC 13D ") or line.startswith("SCHEDULE 13D ")):
                continue
            m = re.match(r"^(SC 13D|SCHEDULE 13D)\s{2,}(.+?)\s{2,}(\d+)\s+(\d{4}-\d{2}-\d{2})\s+(\S+)", line)
            if m:
                rows.append((m.group(2).strip(), int(m.group(3)), m.group(4), m.group(5).rsplit("/", 1)[-1][:-4]))
    D = pd.DataFrame(rows, columns=["name", "cik", "filed", "accession"])
    D["filed"] = pd.to_datetime(D["filed"])
    return D


def events(P: pd.DataFrame) -> pd.DataFrame:
    D = read_index()
    print("13D index lines", len(D), "filings", D["accession"].nunique(), flush=True)
    panel_ciks = set(P["cik"].dropna().astype(int))
    rows = []
    for acc, g in D.groupby("accession"):
        inp = g[g["cik"].isin(panel_ciks)]
        if inp.empty:
            continue
        others = g[~g["cik"].isin(set(inp["cik"]))]
        filer = "; ".join(others["name"].unique()) if len(others) else ""
        kind = "other filers" if len(inp) > 1 or not filer else ("investment firm" if FIRM.search(filer) else "other filers")
        for _, r in inp.iterrows():
            rows.append({"cik": r["cik"], "subject": r["name"], "filed": r["filed"], "accession": acc,
                         "filer": filer, "kind": kind})
    E = pd.DataFrame(rows).sort_values("filed")
    # in the panel at the time (a company that joins the panel later is not an event before then)
    first_in = P.groupby("cik")["date"].min()
    E = E[E["filed"] >= E["cik"].map(first_in) - pd.DateOffset(months=3)]
    prev = E.groupby("cik")["filed"].shift()
    E = E[prev.isna() | (E["filed"] - prev > pd.Timedelta(days=365))]
    E.to_parquet(EVENTS)
    return E


def main() -> None:
    P = pd.read_parquet(rl.PANEL)
    P["cost"] = 2 * P["dv"].map(rl.side_cost)
    E = pd.read_parquet(EVENTS) if EVENTS.exists() else events(P)
    E["any"] = E["filed"]
    E["firm"] = E["filed"].where(E["kind"] == "investment firm")
    E["other"] = E["filed"].where(E["kind"] == "other filers")
    res = {}
    for hz, yrs, months in (("fwd_12m", 1.0, 12), ("fwd_6m", 0.5, 6)):
        Q = P[P[hz].notna()]
        base = Q.assign(net=Q[hz] - Q["cost"]).groupby("date")["net"].mean()
        bm = {}
        for sym in ("IWM", "SPY"):
            px = rl.b.yahoo(sym)
            bm[sym] = {d: float(px.asof(d + pd.DateOffset(months=months)) / px.asof(d) - 1) for d in base.index}
        bm = pd.DataFrame(bm)
        for name, col in (("any new 13D", "any"), ("new 13D by an investment firm", "firm"),
                          ("new 13D by other filers", "other")):
            C = cohorts(Q, E, col, 0, hz)
            res[(hz, name)] = {"train": stats(C, base, bm, *TRAIN, yrs), "test": stats(C, base, bm, *TEST, yrs)}
    write(E, res)


def write(E: pd.DataFrame, res: dict) -> None:
    keys = ["cohorts", "events", "names_per", "net", "median", "lost30", "base", "iwm", "spy", "no_top5",
            "no_best_year", "best_year", "ahead_months", "years_ahead"]
    n = E["kind"].value_counts()
    L = ["# Backlog (f): a new activist stake, first Schedule 13D (28 Dec 2026)", "",
         f"Events 2016-2025 on companies in the universe panel (first original 13D in a year): {len(E):,}; "
         f"by an investment firm {n.get('investment firm', 0):,}, by other filers {n.get('other filers', 0):,}.", "",
         "Cohorts: names whose event was filed in the 3 months before the month start; equal weight; net of "
         "round-trip cost. Annualised. Train = 2017-2020 cohorts, test = sealed 2021-2024 cohorts (looked at once).",
         ""]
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
