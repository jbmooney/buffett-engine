"""Circle of competence: what to study next, check the files, score the predictions, redraw the map.

  python run_knowledge.py                 # redraw knowledge/CIRCLE.md and list open work
  python run_knowledge.py --check [SYM]   # also check every quote against its filing and look for new filings
  python run_knowledge.py --value SYM     # the scenarios behind a valuation call
  python run_knowledge.py --gather SYM    # save the company's filings as text, for reading (no AI, no cost)

The method is in knowledge/METHOD.md. Exits non-zero if a file breaks it.
"""
from __future__ import annotations

import sys

import pandas as pd

from buffett import knowledge as kn


def gather(sym: str) -> None:
    from buffett import fetch, freshness, reads
    from run_fund import cik_of
    cik = cik_of(sym)
    if cik is None:
        sys.exit(f"no SEC CIK for {sym}")
    f = freshness.filings(cik)
    if f is None:
        sys.exit("EDGAR could not be reached")
    year = f[(f["filed"] > pd.Timestamp.today() - pd.Timedelta(days=365)) & ~f["form"].map(reads.is_structured)]
    todo = pd.concat([f[f["form"] == "10-K"].tail(5), year]).drop_duplicates("accession")
    out = fetch.DATA_DIR / "knowledge" / sym
    out.mkdir(parents=True, exist_ok=True)
    for r in todo.itertuples():
        t = freshness.filing_text(cik, r.accession, every=True)
        p = out / f"{r.filed:%Y-%m-%d}_{r.form.replace('/', '').replace(' ', '')}_{r.accession}.txt"
        p.write_text(t)
        print(f"{len(t):>9,} characters  {p}")
    n = reads.auto_read(sym, cik, pd.Timestamp.today() - pd.Timedelta(days=365), pd.Timestamp.today())
    print(f"{n} insider and ownership forms parsed into paper/reads.csv")


def main(args: list[str]) -> int:
    syms = [a.upper() for a in args if not a.startswith("--")]
    if "--gather" in args:
        for s in syms:
            gather(s)
        return 0
    if "--value" in args:
        for s in syms or kn.companies():
            m = kn.model(s)
            v = kn.value(m)
            print(f"{s} ${m['price']:,.2f} on {m['price_date']}: "
                  + ", ".join(f"{k} ${v[k]:,.2f} ({m['scenarios'][k]['odds']:.0%})" for k in kn.SCENARIOS)
                  + f"; weighted ${v['weighted']:,.2f}; buy below ${v['buy_below']:,.2f}; {v['call']}")
        return 0
    bad = 0
    for s in syms or kn.companies():
        err, todo = kn.check(s, online="--check" in args)
        bad += len(err)
        print(f"{s}: " + ("ok" if not err else f"{len(err)} errors"))
        for x in err:
            print("  ERROR", x)
        for x in todo:
            print("  open ", x)
    for p in sorted((kn.HOME / "industries").glob("*.md")):
        miss = kn._missing(p.read_text(), kn.INDUSTRY_SECTIONS)
        bad += len(miss)
        for x in miss:
            print(f"  ERROR {p.name}: missing section {x}")
    (kn.HOME / "CIRCLE.md").write_text(kn.circle())
    print("wrote knowledge/CIRCLE.md")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
