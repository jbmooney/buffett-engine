"""Blinded backtest of the small-cap deep read: what would the reader have picked in 2015-2022?

The model already knows how those years turned out, so every 10-K is stripped of the company
name, ticker and calendar years (2016 becomes "Y-1" for a June 2017 pick) before it is read, and
the prompt forbids outside knowledge. Product names and places can still leak, so the result is
one-sided evidence: hindsight can only flatter the picks. If the blinded picks do NOT beat IWM,
that is a strong no; if they do, the forward paper portfolio still decides.

  python run_blind_backtest.py               # all years (needs ANTHROPIC_API_KEY)
  python run_blind_backtest.py --years 2019 --limit 15   # trial, to measure cost
"""
from __future__ import annotations

import argparse
import json
import re
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

from buffett import deepread as dr
from buffett import filings
from run_smallcap import screen, ticker_map, prices, one_year_return

HERE = Path(__file__).parent
RESULTS = HERE / "results"
YEARS = range(2015, 2023)
TRIAGE_PER_YEAR, DEEP_PER_YEAR, SLOTS = 250, 25, 10  # ~$40 per full run
BLIND_NOTE = ("\n\nThe company's name, ticker and calendar years have been removed; years appear as Y-1, Y-2 "
              "relative to today. Judge ONLY from the text and figures given. Do not try to identify the "
              "company or use anything you may know about its later history.")
SUFFIXES = r"\b(inc|incorporated|corp|corporation|co|company|ltd|limited|plc|holdings?|group|lp|llc|sa|nv)\b\.?"


def blind(text: str, name: str, ticker: str, year: int) -> str:
    words = [w for w in re.sub(SUFFIXES, " ", name, flags=re.I).replace(",", " ").split() if len(w) > 2]
    for pat in filter(None, [re.escape(name), r"\s+".join(map(re.escape, words)) if words else "",
                             rf"\b{re.escape(ticker)}\b" if ticker else ""]):
        text = re.sub(pat, "the Company", text, flags=re.I)
    if words and len(words[0]) > 3:  # "Acme" on its own
        text = re.sub(rf"\b{re.escape(words[0])}\b", "the Company", text, flags=re.I)
    text = re.sub(r"\b(19[5-9]\d|20[0-4]\d)\b", lambda m: f"Y{int(m.group()) - year:+d}", text)
    return re.sub(r"https?://\S+|www\.\S+", "[link]", text)


def tenk_before(cik: int, when: pd.Timestamp) -> dict | None:
    for k in filings.list_10ks(cik, n=40):
        if pd.Timestamp(k["filed"]) <= when:
            return k
    return None


def year_docs(year: int, limit: int | None) -> tuple[pd.DataFrame, dict]:
    d = screen(year, ticker_map())
    d = d[d["priced"] & d["mcap"].between(5e6, 2e9) & (d["price"] >= 0.5) & d["ret"].notna()]
    d = d.sort_values("mcap").head(limit) if limit else d.sample(min(len(d), TRIAGE_PER_YEAR), random_state=year)
    form = pd.Timestamp(f"{year}-06-30")

    def load(row):
        k = tenk_before(int(row.cik), form)
        if not k:
            return None
        text = filings.filing_text(int(row.cik), k)
        if len(text) < 5000:
            return None
        doc = dr.pack_document(filings.split_sections(text), text)
        return blind(doc, row.name if isinstance(row.name, str) else "", row.ticker, year)

    with ThreadPoolExecutor(6) as ex:
        docs = dict(zip(d["cik"], ex.map(load, d.itertuples(index=False))))
    return d.set_index("cik"), {c: x for c, x in docs.items() if x}


def facts(r: pd.Series) -> dict:  # figures only, no identity
    return {"cik": int(r.name), "price": round(r["price"], 2), "mcap": round(r["mcap"]), "ncav": r["ncav"],
            "equity": r["equity"], "liabilities": r["liabilities"], "net_income": r["net_income"]}


def with_note(req: dict, year: int, cik: int, prefix: str) -> dict:
    req["custom_id"] = f"{prefix}-{year}-{cik}"
    req["params"]["system"] += BLIND_NOTE
    return req


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--years", type=int, nargs="*", default=list(YEARS))
    ap.add_argument("--limit", type=int)
    a = ap.parse_args()
    import anthropic
    client = anthropic.Anthropic()

    data = {y: year_docs(y, a.limit) for y in a.years}
    reqs = [with_note(dr.triage_request(facts(data[y][0].loc[c]), doc), y, c, "t")
            for y in a.years for c, doc in data[y][1].items()]
    tri, u1 = dr.run_batch(client, reqs)
    print(f"triage: {len(tri)} read, {u1}", flush=True)

    deep_reqs = []
    for y in a.years:
        ty = {int(k.split("-")[2]): v for k, v in tri.items() if k.split("-")[1] == str(y)}
        top = sorted(ty, key=lambda c: dr.triage_rank(ty[c]), reverse=True)[:DEEP_PER_YEAR]
        deep_reqs += [with_note(dr.deep_request(facts(data[y][0].loc[c]), data[y][1][c], ty[c]), y, c, "d")
                      for c in top]
    deep, u2 = dr.run_batch(client, deep_reqs)
    print(f"deep: {len(deep)} read, {u2}", flush=True)

    rows = []
    for k, v in deep.items():
        _, y, c = k.split("-")
        r = data[int(y)][0].loc[int(c)]
        rows.append({"year": int(y), "cik": int(c), "ticker": r["ticker"], "name": r["name"], "price": r["price"],
                     "ret_12m": r["ret"], **{x: v[x] for x in ("verdict", "conviction", "value_per_share_low",
                                                              "value_per_share_base", "hidden_value")},
                     "upside_base": v["value_per_share_base"] / r["price"] - 1})
    out = pd.DataFrame(rows)
    RESULTS.mkdir(exist_ok=True)
    out.to_csv(RESULTS / "blind_backtest_reads.csv", index=False)

    iwm, _ = prices("IWM")
    lines = ["# Blinded backtest of the small-cap deep read", "",
             "Each June the reader saw blinded 10-Ks (no name, ticker or calendar years) for a random sample of "
             f"up to {TRIAGE_PER_YEAR} small caps, deep-read the top {DEEP_PER_YEAR}, and picked up to {SLOTS} 'buys' "
             "(empty slots held as cash). Returns: the next 12 months, dividends included.", "",
             "| Year | Picks | Picks return | All sampled small caps | IWM |", "|---|---|---|---|---|"]
    series = {"picks": [], "all": [], "IWM": []}
    for y in a.years:
        o = out[(out["year"] == y) & (out["verdict"] == "buy")].sort_values(
            ["conviction", "upside_base"], ascending=False).head(SLOTS)
        pr = o["ret_12m"].sum() / SLOTS if len(o) else 0.0
        allr = data[y][0]["ret"].mean()
        ir = one_year_return(iwm, y)
        series["picks"].append(pr); series["all"].append(allr); series["IWM"].append(ir)
        lines.append(f"| {y} | {', '.join(o['ticker'])} | {pr:+.1%} | {allr:+.1%} | {ir:+.1%} |")
    cg = lambda s: (np.prod([1 + x for x in s]) ** (1 / len(s)) - 1)
    lines += ["", f"Compound per year: picks {cg(series['picks']):+.1%}, all sampled {cg(series['all']):+.1%}, "
              f"IWM {cg(series['IWM']):+.1%}.", "",
              f"API cost about ${0.5 * (u1['input_tokens'] * 0.10 + u1['output_tokens'] * 0.5 + u2['input_tokens'] * 4 + u2['output_tokens'] * 20) / 1e6:.2f}.",
              "", "Hindsight can only flatter these picks, so treat a win as encouraging and a loss as decisive."]
    name = "blind_backtest_trial.md" if a.limit else "blind_backtest.md"
    (RESULTS / name).write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
