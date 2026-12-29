"""Backlog item (g), 29 Dec 2026: the free part of the event watcher (backlog 36) not yet tested on its own:
a company's own tender offer for its shares (Schedule TO-I) as a buy signal.

The watcher's other event types were already tested one by one and showed no edge: merger announcements and
proxies (run_deals_announce.py, run_deals_backtest), third-party tenders (same), first 13Ds
(run_activist_13d.py), new outside CEOs (run_outsider_ceo.py), takeover fingerprints (run_takeover.py). A
self-tender is different in kind: the company says it thinks its shares are cheap and spends real cash, often
a large slice of its float, at a premium (Dutch auctions); holders who don't tender keep a bigger share.

Event, from the SEC's quarterly EDGAR form indexes (~/.cache/buffett-engine/index/form_<y>Q<q>.idx), dated by
FILING date: an original "SC TO-I" (amendments and the pre-commencement "SC TO-C" are out) whose filer is in
the point-in-time universe panel of run_redline.py ($100M-$10B, $250k/day; funds and BDCs are not in it), with
no other SC TO-I by that company in the 365 days before. Limitation: the index can't tell a share buyback
tender from an exchange offer for warrants or notes (also filed as SC TO-I); both are kept, and the share is
spot-checked by hand below.

Test: the same monthly cohorts as run_outsider_ceo.py (names whose event was filed in the 3 months before the
month start; equal weight; 12-month hold, 6-month shown; net of round-trip cost by liquidity tier), against
the whole panel, IWM and SPY. Rules fixed on 2017-2020 cohorts, then one look at the sealed 2021-2024 cohorts.
$0, no AI.
"""
from __future__ import annotations

import re
from pathlib import Path

import pandas as pd

import run_redline as rl
from run_outsider_ceo import TEST, TRAIN, cohorts, fmt, stats

IDX = Path.home() / ".cache" / "buffett-engine" / "index"
EVENTS = Path.home() / ".cache" / "stage1" / "self_tender_events.parquet"
OUT = Path(__file__).resolve().parent / "results" / "self_tender.md"


def read_index() -> pd.DataFrame:
    rows = []
    for f in sorted(IDX.glob("form_*.idx")):
        y = int(f.stem[5:9])
        if not 2016 <= y <= 2025:
            continue
        for line in f.read_text(errors="ignore").splitlines():
            if not line.startswith("SC TO-I "):
                continue
            m = re.match(r"^SC TO-I\s{2,}(.+?)\s{2,}(\d+)\s+(\d{4}-\d{2}-\d{2})\s+(\S+)", line)
            if m:
                rows.append((m.group(1).strip(), int(m.group(2)), m.group(3), m.group(4).rsplit("/", 1)[-1][:-4]))
    D = pd.DataFrame(rows, columns=["name", "cik", "filed", "accession"])
    D["filed"] = pd.to_datetime(D["filed"])
    return D


KINDS = Path.home() / ".cache" / "stage1" / "self_tender_kinds.parquet"
SPAC = re.compile(r"ACQUISITION|GIGCAPITAL|\bSPAC\b|BLANK CHECK", re.I)


def kinds(E: pd.DataFrame) -> pd.DataFrame:
    """Read each filing's cover (EDGAR, free) once and cache what class of security the offer is for."""
    if KINDS.exists():
        K = pd.read_parquet(KINDS)
    else:
        from buffett import freshness
        rows = []
        for r in E.itertuples():
            raw = freshness.raw_filing(int(r.cik), r.accession) or ""
            t = re.sub(r"\s+", " ", re.sub(r"&#?\w+;", " ", re.sub(r"<[^>]+>", " ", raw[:400000])))
            i = t.lower().find("(title of class of securities)")
            rows.append((r.accession, t[max(0, i - 250):i] if i > 0 else ""))
        K = pd.DataFrame(rows, columns=["accession", "title"])
        K.to_parquet(KINDS)
    if "title" not in K:
        raise SystemExit("old kinds cache; delete " + str(KINDS))
    tail = K["title"].str[-140:]
    K["is_common"] = (tail.str.contains(r"common|ordinary|class a|units", case=False)
                      & ~tail.str.contains(r"preferred|rights|warrant|option|note|debenture", case=False))
    return K[["accession", "title", "is_common"]]


def events(P: pd.DataFrame) -> pd.DataFrame:
    D = read_index()
    print("SC TO-I index lines", len(D), "filings", D["accession"].nunique(), flush=True)
    E = D[D["cik"].isin(set(P["cik"].dropna().astype(int)))].drop_duplicates("accession").sort_values("filed")
    first_in = P.groupby("cik")["date"].min()
    E = E[E["filed"] >= E["cik"].map(first_in) - pd.DateOffset(months=3)]
    prev = E.groupby("cik")["filed"].shift()
    E = E[prev.isna() | (E["filed"] - prev > pd.Timedelta(days=365))].copy()
    E.to_parquet(EVENTS)
    return E


def main() -> None:
    P = pd.read_parquet(rl.PANEL)
    P["cost"] = 2 * P["dv"].map(rl.side_cost)
    E = pd.read_parquet(EVENTS) if EVENTS.exists() else events(P)
    E["any"] = E["filed"]
    # what the offer is for, from the Schedule TO cover's "(Title of Class of Securities)" line (filed text,
    # point in time): common-share buybacks vs exchange offers for options, warrants, notes or preferred
    K = kinds(E)
    E = E.merge(K, on="accession", how="left")
    E["common"] = E["filed"].where(E["is_common"].fillna(False).astype(bool))
    E.loc[E["name"].str.contains(SPAC), "common"] = pd.NaT   # SPAC trust redemptions are not buybacks
    # smaller companies, where a tender is a bigger slice of the float: below the panel's median market cap
    # at the month of the event (point in time)
    mc = P[["cik", "date", "mcap"]].dropna().sort_values("date")
    mc["cik"] = mc["cik"].astype("int64")
    E["cik"] = E["cik"].astype("int64")
    med = P.groupby("date")["mcap"].median()
    E["month"] = E["filed"].dt.to_period("M").dt.to_timestamp()
    E = pd.merge_asof(E.sort_values("filed"), mc.rename(columns={"date": "pdate"}).sort_values("pdate"),
                      left_on="filed", right_on="pdate", by="cik", direction="backward")
    E["small"] = E["filed"].where(E["mcap"] < E["pdate"].map(med))
    E["common_small"] = E["common"].where(E["small"].notna())
    res = {}
    for hz, yrs, months in (("fwd_12m", 1.0, 12), ("fwd_6m", 0.5, 6)):
        Q = P[P[hz].notna()]
        base = Q.assign(net=Q[hz] - Q["cost"]).groupby("date")["net"].mean()
        bm = {}
        for sym in ("IWM", "SPY"):
            px = rl.b.yahoo(sym)
            bm[sym] = {d: float(px.asof(d + pd.DateOffset(months=months)) / px.asof(d) - 1) for d in base.index}
        bm = pd.DataFrame(bm)
        for name, col in (("any new SC TO-I", "any"), ("common-share buyback tender", "common"),
                          ("buyback tender, below-median size", "common_small")):
            C = cohorts(Q, E, col, 0, hz)
            res[(hz, name)] = {"train": stats(C, base, bm, *TRAIN, yrs), "test": stats(C, base, bm, *TEST, yrs)}
    write(E, res)


def write(E: pd.DataFrame, res: dict) -> None:
    keys = ["cohorts", "events", "names_per", "net", "median", "lost30", "base", "iwm", "spy", "no_top5",
            "no_best_year", "best_year", "ahead_months", "years_ahead"]
    per_year = E["filed"].dt.year.value_counts().sort_index()
    L = ["# Backlog (g): a company's own tender offer, Schedule TO-I (29 Dec 2026)", "",
         f"Events 2016-2025 on companies in the universe panel (first SC TO-I in a year): {len(E):,}; "
         f"common-share buybacks {int(E['common'].notna().sum()):,} (of which below-median size "
         f"{int(E['common_small'].notna().sum()):,}); the rest are exchange offers for options, warrants, notes or "
         f"preferred, SPAC redemptions, or covers that could not be read. Per year: "
         + ", ".join(f"{y} {n}" for y, n in per_year.items()) + ".", "",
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
