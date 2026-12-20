"""Stage 1 of the "Redline & Catalyst" shadow-sleeve proposal (Jonathan, 19 Dec 2026): free, no AI.

Does a change in a company's own words (10-K text versus last year's 10-K, the "Lazy Prices" effect) or
a cluster of insiders buying their own stock predict the next 6 months, inside a liquid, non-trashy
universe? Rules are chosen on 2017-2020 and scored once on the sealed years 2022-2025, after the fund's
trading costs.

    python run_redline.py --panel       # monthly universe + trap score + forward returns (Sharadar)
    python run_redline.py --insiders    # SEC Form 3/4/5 data sets -> open-market purchases
    python run_redline.py --tenk        # download 10-Ks (main document only), measure year-on-year change
    python run_redline.py               # backtest, writes results/redline_stage1.md

Data: ~/.cache/sharadar (release sharadar-2026-12-18), ~/.cache/stage1 (SEC downloads).
"""
from __future__ import annotations

import argparse
import glob
import gzip
import html
import json
import re
import zipfile
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from math import sqrt
from pathlib import Path

import numpy as np
import pandas as pd

import run_sharadar_backtest as b

S1 = Path.home() / ".cache" / "stage1"
PANEL = S1 / "panel.parquet"
BUYS = S1 / "purchases.parquet"
TENK = S1 / "tenk_changes.parquet"
TEXT = S1 / "text"
OUT = b.RESULTS / "redline_stage1.md"
LIQ = json.loads((b.HERE / "paper" / "fund" / "config.json").read_text())["liquidity"]
FIN = {"Financial Services", "Real Estate"}
TRAIN = (pd.Timestamp("2017-01-01"), pd.Timestamp("2020-12-01"))
TEST = (pd.Timestamp("2022-01-01"), pd.Timestamp("2025-06-01"))
UA = {"User-Agent": "BuffettEngine research script admin@example.com"}


# ---------------------------------------------------------------- 1. universe panel

def cik_of(url) -> float:
    m = re.search(r"CIK=(\d+)", str(url))
    return float(m.group(1)) if m else np.nan


def panel() -> None:
    """Monthly: US non-financial stocks, $100M-$10B, traded >= $2, >= $250k a day, pre-revenue drug
    developers out; trap score as in run_partnership.trap_score, with the mechanical red flags of
    run_sharadar_backtest.screen standing in for the filing-text flags; forward 6- and 12-month returns."""
    data = b.load()
    adj, raw, unadj, dv30, act = data["adj"], data["raw"], data["unadj"], data["dv30"], data["actions"]
    tk = data["tickers"]
    tk = tk[~tk["sector"].isin(FIN)]
    rows = []
    for d in pd.date_range("2017-01-01", "2025-11-01", freq="MS"):
        i = adj.index.searchsorted(d, side="right")
        t0 = adj.index[i]
        f = b.facts(data["sf"], d)
        f = f[f.index.isin(tk.index) & ~f.index.duplicated()]
        f["shares"] = b.shares_used(f)
        f["mcap"] = raw.loc[t0].reindex(f.index) * f["shares"]
        f["traded"], f["dv"] = unadj.loc[t0].reindex(f.index), dv30.loc[t0].reindex(f.index)
        f = f[f["mcap"].between(1e8, 1e10) & (f["traded"] >= 2) & (f["dv"] >= LIQ["min_dollar_volume"])]
        sic = tk["siccode"].reindex(f.index)
        f = f[~(sic.isin([2834, 2836]) & ~(f["revenue"] > 2e7))]
        z = lambda c: f[c].fillna(0.0)
        burn = (-f["ocf"]).clip(lower=0)
        cushion = b.haircut_ncav(f)
        f["flag"] = ((burn > 0) & ((cushion + 0) / (burn / 12) < 24) & (cushion < f["mcap"])) \
            | (z("debtc") > z("cashneq") + z("investmentsc")) & (f["ocf"] < 0) \
            | (f["shares"] / f["shares_2y"] - 1 > 0.20) | (z("net_issuance") > 0.10 * f["mcap"])
        f["dilution_2y"] = f["shares"] / f["shares_2y"] - 1
        f["buyback_yield"] = -z("net_issuance") / f["mcap"]
        r = lambda s: s.rank(pct=True)
        f["trap_score"] = r(f["mcap"]) + r(-f["dilution_2y"]).fillna(0.5) + r(f["buyback_yield"]) - f["flag"].astype(float)
        f["trap_half"] = f["trap_score"] >= f["trap_score"].median()
        s = f.index
        a21, a252 = adj.iloc[max(i - 21, 0)][s], adj.iloc[max(i - 252, 0)][s]
        f["momentum"] = a21 / a252 - 1
        f["drawdown_1y"] = adj.loc[t0, s] / adj.iloc[max(i - 252, 0):i + 1][s].max() - 1
        f["fwd_6m"] = b.forward(adj, act, s, d, 6).reindex(s)
        f["fwd_12m"] = b.forward(adj, act, s, d, 12).reindex(s)
        f["cik"] = tk["secfilings"].reindex(s).map(cik_of)
        f["date"] = d
        rows.append(f[["date", "cik", "mcap", "dv", "flag", "trap_score", "trap_half", "momentum", "drawdown_1y",
                       "fwd_6m", "fwd_12m"]].rename_axis("ticker").reset_index())
        print(d.date(), len(f), flush=True)
    pd.concat(rows).to_parquet(PANEL)



# ---------------------------------------------------------------- 2. insider purchases

def insiders() -> None:
    """Open-market purchases (Form 4, code P, acquired) by directors and officers, from the SEC's quarterly
    Form 3/4/5 data sets. Dated by the FILING date, when the market could first see them."""
    S1.joinpath("f345").mkdir(parents=True, exist_ok=True)
    import requests
    rows = []
    for y in range(2016, 2026):
        for q in range(1, 5):
            z = S1 / "f345" / f"{y}q{q}.zip"
            if not z.exists():
                r = requests.get("https://www.sec.gov/files/structureddata/data/insider-transactions-data-sets/"
                                 f"{y}q{q}_form345.zip", headers=UA, timeout=120)
                z.write_bytes(r.content)
            Z = zipfile.ZipFile(z)
            rd = lambda n, c: pd.read_csv(Z.open(n), sep="\t", usecols=c, dtype=str, quoting=3, on_bad_lines="skip")
            sub = rd("SUBMISSION.tsv", ["ACCESSION_NUMBER", "FILING_DATE", "DOCUMENT_TYPE", "ISSUERCIK"])
            tr = rd("NONDERIV_TRANS.tsv", ["ACCESSION_NUMBER", "TRANS_DATE", "TRANS_CODE", "TRANS_SHARES",
                                           "TRANS_PRICEPERSHARE", "TRANS_ACQUIRED_DISP_CD"])
            own = rd("REPORTINGOWNER.tsv", ["ACCESSION_NUMBER", "RPTOWNERCIK", "RPTOWNER_RELATIONSHIP"])
            tr = tr[(tr["TRANS_CODE"] == "P") & (tr["TRANS_ACQUIRED_DISP_CD"] == "A")]
            t = tr.merge(sub, on="ACCESSION_NUMBER").merge(own, on="ACCESSION_NUMBER")
            rows.append(t[t["DOCUMENT_TYPE"].isin(["4", "4/A"])])
    P = pd.concat(rows)
    for c in ["TRANS_SHARES", "TRANS_PRICEPERSHARE"]:
        P[c] = pd.to_numeric(P[c], errors="coerce")
    P = P.drop_duplicates(["ACCESSION_NUMBER", "RPTOWNERCIK", "TRANS_DATE", "TRANS_SHARES", "TRANS_PRICEPERSHARE"])
    out = pd.DataFrame({
        "cik": pd.to_numeric(P["ISSUERCIK"], errors="coerce"), "owner": P["RPTOWNERCIK"],
        "filed": pd.to_datetime(P["FILING_DATE"], format="%d-%b-%Y", errors="coerce"),
        "price": P["TRANS_PRICEPERSHARE"], "value": P["TRANS_SHARES"] * P["TRANS_PRICEPERSHARE"],
        "insider": P["RPTOWNER_RELATIONSHIP"].fillna("").str.contains("Director|Officer")})
    out.dropna(subset=["cik", "filed"]).to_parquet(BUYS)


# ---------------------------------------------------------------- 3. 10-K text change

BLOCK = re.compile(r"(?i)<\s*(br|/p|/div|/tr|/h[1-6]|/li|/table|p|div|tr)\b[^>]*>")


def html_text(raw: str) -> str:
    raw = re.sub(r"(?is)<(script|style|ix:header)\b.*?</\1\s*>", " ", raw)
    raw = BLOCK.sub("\n", raw)
    raw = html.unescape(re.sub(r"<[^>]+>", " ", raw))
    raw = re.sub(r"[ \t\xa0\u200b]+", " ", raw)
    return re.sub(r"\n\s*\n+", "\n\n", raw).strip()


def first_document(path: str) -> str:
    """The main 10-K document (the first <DOCUMENT> of the submission), streamed so the exhibits and XBRL
    after it are never downloaded."""
    import requests
    from buffett.fetch import _sec_limiter
    for attempt in range(4):
        _sec_limiter.wait()
        try:
            with requests.get(f"https://www.sec.gov/Archives/{path}", headers=UA, timeout=90, stream=True) as r:
                if r.status_code != 200:
                    continue
                buf = bytearray()
                for chunk in r.iter_content(1 << 16):
                    buf += chunk
                    k = buf.find(b"</DOCUMENT>", max(0, len(buf) - len(chunk) - 16))
                    if k >= 0:
                        return buf[:k].decode("utf-8", "ignore")
                    if len(buf) > 40_000_000:
                        break
                return buf.decode("utf-8", "ignore")
        except Exception:
            continue
    return ""


WORD = re.compile(r"[a-z]{2,}")


def save_text(row) -> str:
    from buffett.filings import split_sections
    out = TEXT / f"{row.cik}_{row.filed:%Y%m%d}.json.gz"
    if out.exists():
        return "cached"
    raw = first_document(row.path)
    if not raw:
        return "failed"
    text = html_text(raw)
    sec = split_sections(text)
    doc = {"all": text, "risk": sec.get("item1a_risks", ""), "mdna": sec.get("item7_mdna", "")}
    with gzip.open(out, "wt") as fh:
        json.dump(doc, fh)
    return "ok"


def tenk_list() -> pd.DataFrame:
    from buffett import events
    # Every non-financial company that was not a nano or mega cap: a superset of the panel's universe, so
    # the download can start before the panel is built.
    ciks = set(pd.read_csv(S1 / "ciks_broad.csv").iloc[:, 0].astype(int))
    idx = pd.concat([events._index(y, q) for y in range(2015, 2026) for q in range(1, 5)], ignore_index=True)
    k = idx[(idx["form"] == "10-K") & idx["cik"].isin(ciks)].sort_values("filed")
    return k.drop_duplicates(["cik", "filed"])


def download_tenks(workers: int = 8) -> None:
    TEXT.mkdir(parents=True, exist_ok=True)
    k = tenk_list()
    print(len(k), "10-Ks", flush=True)
    done = Counter()
    with ThreadPoolExecutor(workers) as ex:
        for n, s in enumerate(ex.map(save_text, k.itertuples())):
            done[s] += 1
            if n % 500 == 0:
                print(n, dict(done), flush=True)
    print(dict(done))


def _vec(text: str) -> Counter:
    return Counter(WORD.findall(text.lower()))


def _cos(a: Counter, b_: Counter) -> float:
    if not a or not b_:
        return np.nan
    dot = sum(v * b_.get(k, 0) for k, v in a.items())
    return dot / sqrt(sum(v * v for v in a.values()) * sum(v * v for v in b_.values()))


def _jac(a: Counter, b_: Counter) -> float:
    if not a or not b_:
        return np.nan
    A, B = set(a), set(b_)
    return len(A & B) / len(A | B)


GC = re.compile(r"substantial doubt[^.]{0,120}going concern", re.I)


def _company(g: pd.DataFrame) -> list[dict]:
    rows, prev = [], None
    for r in g.itertuples():
        try:
            with gzip.open(r.f, "rt") as fh:
                d = json.load(fh)
        except Exception:
            continue
        cur = {k: _vec(d.get(k, "")) for k in ("all", "risk", "mdna")}
        cur["_gc"] = bool(GC.search(d.get("all", "")))
        cur["_risk_words"] = sum(cur["risk"].values())
        cur["filed"] = r.filed
        if prev is not None and pd.Timedelta(days=270) <= r.filed - prev["filed"] <= pd.Timedelta(days=460):
            row = {"cik": r.cik, "filed": r.filed, "words": sum(cur["all"].values())}
            for k in ("all", "risk", "mdna"):
                ok = sum(cur[k].values()) >= 500 and sum(prev[k].values()) >= 500
                row[f"cos_{k}"] = _cos(cur[k], prev[k]) if ok else np.nan
                row[f"jac_{k}"] = _jac(cur[k], prev[k]) if ok else np.nan
            row["risk_len_change"] = (cur["_risk_words"] / prev["_risk_words"] - 1) \
                if prev["_risk_words"] >= 500 and cur["_risk_words"] >= 500 else np.nan
            row["new_going_concern"] = cur["_gc"] and not prev["_gc"]
            rows.append(row)
        prev = cur
    return rows


def changes(workers: int = 4) -> None:
    """For every 10-K, its similarity to the same company's previous 10-K (filed 9-15 months earlier):
    cosine and Jaccard on word counts for the whole document, Item 1A (risk factors) and Item 7 (MD&A);
    the % change in risk-factor length; and whether 'going concern' doubt newly appears."""
    from concurrent.futures import ProcessPoolExecutor
    files = sorted(TEXT.glob("*.json.gz"))
    meta = pd.DataFrame({"f": files})
    meta["cik"] = meta["f"].map(lambda p: int(p.name.split("_")[0]))
    meta["filed"] = meta["f"].map(lambda p: pd.Timestamp(p.name.split("_")[1][:8]))
    groups = [g for _, g in meta.sort_values("filed").groupby("cik")]
    rows = []
    with ProcessPoolExecutor(workers) as ex:
        for n, r in enumerate(ex.map(_company, groups, chunksize=20)):
            rows += r
            if n % 1000 == 0:
                print(n, len(rows), flush=True)
    pd.DataFrame(rows).to_parquet(TENK)


# ---------------------------------------------------------------- 4. backtest

FRESH = pd.Timedelta(days=45)
TOP = 15


def side_cost(dv: float) -> float:
    return next(c for floor, c in LIQ["cost_tiers"] if dv >= floor)


def signals(P: pd.DataFrame) -> pd.DataFrame:
    """Attach to each stock-month the facts known before the month's first trading day."""
    buys = pd.read_parquet(BUYS)
    buys = buys[buys["insider"] & (buys["price"] > 0) & (buys["value"] > 0) & (buys["value"] < 5e7)]
    tk = pd.read_parquet(TENK) if TENK.exists() else pd.DataFrame(columns=["cik", "filed"])
    out = []
    for d, g in P.groupby("date"):
        w = buys[(buys["filed"] < d) & (buys["filed"] >= d - FRESH)]
        agg = w.groupby("cik").agg(insiders=("owner", "nunique"), bought=("value", "sum"))
        g = g.join(agg, on="cik")
        t = tk[(tk["filed"] < d) & (tk["filed"] >= d - FRESH)].sort_values("filed").drop_duplicates("cik", keep="last")
        g = g.merge(t.drop(columns=["filed"]), on="cik", how="left")
        out.append(g)
    S = pd.concat(out, ignore_index=True)
    S["insiders"] = S["insiders"].fillna(0)
    S["bought"] = S["bought"].fillna(0)
    S["cluster"] = (S["insiders"] >= 2) & (S["bought"] >= 1e5)
    S["cluster3"] = (S["insiders"] >= 3) & (S["bought"] >= 1e5)
    S["cluster_dd"] = S["cluster"] & (S["drawdown_1y"] <= -0.25)
    S["cost"] = 2 * S["dv"].map(side_cost)
    return S


def pick(S: pd.DataFrame, mask: pd.Series, rank: pd.Series | None, n: int = TOP) -> pd.DataFrame:
    """Each month: the signal names (best `rank` first, else biggest trap score), up to n, equal weight,
    6-month hold, net of the round trip. Months with no signal hold nothing (reported, not filled)."""
    G = S[mask].copy()
    G["r"] = rank[mask] if rank is not None else G["trap_score"]
    G = G.sort_values("r", ascending=False).groupby("date").head(n)
    G["net"] = G["fwd_6m"] - G["cost"]
    return G.groupby("date").agg(net=("net", "mean"), n=("net", "size"), med=("net", "median"),
                                 lost=("net", lambda x: (x <= -0.3).mean()))


def bench6() -> pd.DataFrame:
    rows = {}
    for sym in ("IWM", "SPY"):
        px = b.yahoo(sym)
        rows[sym] = {d: float(px.asof(d + pd.DateOffset(months=6)) / px.asof(d) - 1)
                     for d in pd.date_range("2017-01-01", "2025-05-01", freq="MS")}
    return pd.DataFrame(rows)


def score(p: pd.DataFrame, base: pd.Series, bm: pd.DataFrame, lo, hi) -> dict:
    p = p[(p.index >= lo) & (p.index <= hi)]
    if p.empty:
        return {"months": 0}
    ex = p["net"] - base.reindex(p.index)
    yr = ex.groupby(p.index.year).mean()
    ann = lambda x: (1 + x) ** 2 - 1
    return {"months": len(p), "names": p["n"].mean(), "net": ann(p["net"].mean()), "median": p["med"].median(),
            "lost30": p["lost"].mean(), "base": ann(base.reindex(p.index).mean()),
            "iwm": ann(bm["IWM"].reindex(p.index).mean()), "spy": ann(bm["SPY"].reindex(p.index).mean()),
            "ahead": (ex > 0).mean(), "years": f"{(yr > 0).sum()}/{len(yr)}",
            "ir": float(yr.mean() / yr.std()) if len(yr) > 1 and yr.std() > 0 else np.nan}


def backtest() -> None:
    P = pd.read_parquet(PANEL)
    P = P[P["fwd_6m"].notna() & (P["date"] <= TEST[1])]
    S = signals(P)
    S.to_parquet(S1 / "signals.parquet")
    elig = S["trap_half"]
    base = S[elig].assign(net=lambda x: x["fwd_6m"] - x["cost"]).groupby("date")["net"].mean()
    bm = bench6()
    has = lambda c: S[c].notna()
    # Candidate rules, all inside the top half by trap score. Text: high similarity = few changes
    # ("non-changers", the Lazy Prices long side); risk_len_change low = risk section did not grow.
    cands = {
        "insider cluster (2+ insiders, $100k+)": (elig & S["cluster"], S["bought"]),
        "insider cluster (3+ insiders)": (elig & S["cluster3"], S["bought"]),
        "insider cluster after a 25%+ fall": (elig & S["cluster_dd"], S["bought"]),
        "insider cluster, whole universe (no trap-score filter)": (S["cluster"], S["bought"]),
    }
    for k in ("all", "risk", "mdna"):
        for m in ("cos", "jac"):
            c = f"{m}_{k}"
            q = S.groupby("date")[c].rank(pct=True)
            cands[f"10-K least changed ({m}, {k}): top fifth"] = (elig & has(c) & (q >= 0.8), S[c])
            cands[f"10-K most changed ({m}, {k}): bottom fifth"] = (elig & has(c) & (q <= 0.2), -S[c])
    q = S.groupby("date")["risk_len_change"].rank(pct=True)
    cands["risk factors shrank most: bottom fifth of length change"] = (elig & has("risk_len_change") & (q <= 0.2),
                                                                        -S["risk_len_change"])
    cands["risk factors grew most: top fifth"] = (elig & has("risk_len_change") & (q >= 0.8), S["risk_len_change"])
    cands["fresh 10-K, any (control)"] = (elig & has("cos_all"), S["trap_score"])
    res = {name: pick(S, m, r) for name, (m, r) in cands.items()}
    train = {n: score(p, base, bm, *TRAIN) for n, p in res.items()}
    # Choose on train: best crude information ratio among rules active in at least 12 train months.
    ok = {n: s for n, s in train.items() if s.get("months", 0) >= 12 and np.isfinite(s.get("ir", np.nan))
          and "control" not in n}
    ranked = sorted(ok, key=lambda n: -ok[n]["ir"])
    finalists = ranked[:3]
    combo_mask = elig & (S["cluster"] | (has("cos_all") & (S.groupby("date")["cos_all"].rank(pct=True) >= 0.8)))
    res["combined: insider cluster OR least-changed 10-K"] = pick(S, combo_mask, S["trap_score"])
    train["combined: insider cluster OR least-changed 10-K"] = score(res["combined: insider cluster OR least-changed 10-K"], base, bm, *TRAIN)
    test = {n: score(res[n], base, bm, *TEST) for n in finalists + ["combined: insider cluster OR least-changed 10-K",
                                                                    "fresh 10-K, any (control)"]}
    full = {n: score(p, base, bm, TRAIN[0], TEST[1]) for n, p in res.items()}
    robust = {}
    for n in finalists:
        m, r = cands[n]
        G = S[m & S["date"].between(*TEST)].copy()
        G["r"] = r[m & S["date"].between(*TEST)]
        G = G.sort_values("r", ascending=False).groupby("date").head(TOP)
        G["net"] = G["fwd_6m"] - G["cost"]
        top5 = list(G.groupby("ticker")["net"].sum().sort_values(ascending=False).index[:5])
        w = G[~G["ticker"].isin(top5)].groupby("date")["net"].mean()
        robust[n] = (G["net"].median(), (1 + w.mean()) ** 2 - 1, top5)
    report(S, train, test, full, finalists, len(cands), robust)


def _row(n, s):
    if not s.get("months"):
        return f"| {n} | 0 | | | | | | | | |"
    return (f"| {n} | {s['months']} | {s['names']:.1f} | {s['net']:+.1%} | {s['base']:+.1%} | {s['iwm']:+.1%} | "
            f"{s['spy']:+.1%} | {s['ahead']:.0%} | {s['years']} | {s['lost30']:.0%} |")


def report(S, train, test, full, finalists, ntried, robust=None) -> None:
    H = ["| Rule | Months | Names/month | Net (6m, annualised) | Base (top-half trap score) | IWM | SPY | "
         "Months ahead of base | Years ahead | Lost >30% |", "|---|---|---|---|---|---|---|---|---|---|"]
    L = ["# Stage 1 of \"Redline & Catalyst\": text changes and insider buying (no AI, $0)", "",
         "Universe each month: US non-financial stocks, $100M-$10B, traded >= $2, >= $250k a day, pre-revenue drug "
         "developers out, and only the top half by trap score (size, little dilution, buybacks, no mechanical red "
         "flag). Signals use filings dated before the month's first trading day and no older than 45 days. Buy at "
         "the next close, hold 6 months, pay the fund's round-trip cost. Up to 15 names a month, equal weight. "
         "Returns are averages of overlapping monthly cohorts, annualised as (1 + 6-month return)^2 - 1. "
         "Survivorship-free (Sharadar; acquired names at the deal price, other delistings at half the last trade).",
         "",
         f"Rules tried on the training months ({TRAIN[0]:%Y-%m} to {TRAIN[1]:%Y-%m}): {ntried}, plus one combined rule "
         "fixed in advance. The three with the best year-by-year consistency against the base go to the sealed "
         f"test ({TEST[0]:%Y-%m} to {TEST[1]:%Y-%m}), scored once.", "",
         "## Sealed test (the numbers that count)", ""] + H
    L += [_row(n, test[n]) for n in test]
    if robust:
        L += ["", "Sealed-test checks on the finalists: median 6-month net return per position; annualised return "
              "without the 5 biggest contributors.", "", "| Rule | Median position | Without top 5 | Top 5 |",
              "|---|---|---|---|"]
        L += [f"| {n} | {a:+.1%} | {w:+.1%} | {', '.join(t)} |" for n, (a, w, t) in robust.items()]
    L += ["", "## Training years (used to choose)", ""] + H
    L += [_row(n, train[n]) for n in sorted(train, key=lambda n: -(train[n].get('ir') or -9))]
    L += ["", "## Whole period 2017-2025 (for context; mixes train and test)", ""] + H
    L += [_row(n, full[n]) for n in full]
    L += ["", f"Finalists chosen on training years: {', '.join(finalists)}.", "",
          f"Insider clusters seen: {int(S['cluster'].sum())} stock-months in the universe "
          f"({int((S['cluster'] & S['trap_half']).sum())} in the top half by trap score). 10-K changes measured "
          f"for {int(S['cos_all'].notna().sum())} stock-months."]
    OUT.write_text("\n".join(L) + "\n")
    print("\n".join(L))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--panel", action="store_true")
    ap.add_argument("--insiders", action="store_true")
    ap.add_argument("--tenk", action="store_true")
    ap.add_argument("--changes", action="store_true")
    a = ap.parse_args()
    if a.panel:
        panel()
    elif a.insiders:
        insiders()
    elif a.tenk:
        download_tenks()
    elif a.changes:
        changes()
    else:
        backtest()


if __name__ == "__main__":
    main()
