"""Forecast scorecard: is the engine's idea of value worth trusting?

Every pick in paper/ carries a value the engine said the stock was worth when it was picked. This
script checks each one against what the price has done since:

  hit        the price closed at or above the value (and when)
  progress   how far the price has moved from entry toward the value (0% = not at all, 100% = there)
  floor      the price closed below the engine's downside / low value (it was wrong about the floor)
  verdict    open, hit, or missed (deadline passed without a hit); quality names bought above their
             value (fair-price compounders) are listed but not scored

Deadlines: workouts use their own expected months; everything else gets two years, the rule
Buffett used for his partnership "generals". Quality picks take the owner-earnings value from
results/phase3_buy_list.csv as it stood in git when the picks were committed (no hindsight).

  python run_scorecard.py      # writes results/scorecard.csv and results/scorecard.md
"""
from __future__ import annotations

import io
import json
import subprocess
from pathlib import Path

import pandas as pd

from run_paper import daily

HERE = Path(__file__).parent
PAPER, RESULTS = HERE / "paper", HERE / "results"


def quality_values(picks_file: Path) -> dict[str, float]:
    """Owner-earnings values from the buy list as committed alongside the picks file."""
    try:
        rel = picks_file.relative_to(HERE)
        commit = subprocess.run(["git", "log", "--diff-filter=A", "--format=%H", "-1", "--", str(rel)],
                                cwd=HERE, capture_output=True, text=True, check=True).stdout.strip()
        csv = subprocess.run(["git", "show", f"{commit}:results/phase3_buy_list.csv"],
                             cwd=HERE, capture_output=True, text=True, check=True).stdout
    except (subprocess.CalledProcessError, ValueError):
        return {}
    bl = pd.read_csv(io.StringIO(csv))
    return dict(zip(bl["symbol"], bl["intrinsic_value_per_share"]))


def predictions() -> list[dict]:
    out = []
    for f in sorted(PAPER.glob("picks_*.json")):
        b = json.loads(f.read_text())
        qv = quality_values(f) if not ("smallcap" in f.name or "partnership" in f.name) else {}
        for p in b["picks"]:
            if "entry_price" not in p:
                continue
            value = p.get("value_base") or p.get("conservative_value") or qv.get(p["symbol"])
            if not value:
                continue
            months = p.get("months") if p.get("play") == "workout" else 24
            out.append({"batch": b["batch"], "symbol": p["symbol"], "play": p.get("play", ""),
                        "conviction": p.get("conviction"), "entry_date": p["entry_date"],
                        "entry": p["entry_price"], "value": float(value),
                        "floor": p.get("downside_value") if (p.get("downside_value") or 1e18) < p["entry_price"] else None,
                        "deadline": f"{pd.Timestamp(p['entry_date']) + pd.DateOffset(months=int(months or 24)):%Y-%m-%d}"})
    return out


def score(pred: dict) -> dict:
    try:
        full = daily(pred["symbol"], pred["entry_date"])["close"]
    except Exception:
        return {**pred, "price_now": float("nan"), "progress": None, "hit_date": "", "floor_broken": False,
                "verdict": "no prices"}
    # Values are in dollars of the pick date; Yahoo's closes are split-adjusted. Rescale by the split factor
    # (today's series on the entry date over the price recorded then).
    then = full[full.index <= pd.Timestamp(pred["entry_date"])]
    f = float(then.iloc[-1]) / pred["entry"] if len(then) and pred["entry"] else 1.0
    pred = {**pred, "entry": pred["entry"] * f, "value": pred["value"] * f,
            "floor": float(pred["floor"]) * f if pred["floor"] is not None else None}
    px = full[full.index > pd.Timestamp(pred["entry_date"])]
    now = float(px.iloc[-1]) if len(px) else pred["entry"]
    hits = px[px >= pred["value"]]
    gap = pred["value"] - pred["entry"]
    floor_broken = bool(pred["floor"] is not None and len(px) and (px < float(pred["floor"])).any())
    if gap <= 0:
        verdict = "bought above value"  # a quality name bought at a fair price, not a value call
    elif len(hits):
        verdict = "hit"
    elif pd.Timestamp.now() > pd.Timestamp(pred["deadline"]):
        verdict = "missed"
    else:
        verdict = "open"
    return {**pred, "price_now": round(now, 2), "upside_at_entry": pred["value"] / pred["entry"] - 1,
            "progress": (now - pred["entry"]) / gap if gap > 0 else None,
            "hit_date": f"{hits.index[0]:%Y-%m-%d}" if len(hits) else "", "floor_broken": floor_broken,
            "verdict": verdict}


def main() -> None:
    rows = pd.DataFrame([score(p) for p in predictions()])
    RESULTS.mkdir(exist_ok=True)
    rows.to_csv(RESULTS / "scorecard.csv", index=False)
    done = rows[rows["verdict"].isin(["hit", "missed"])]
    L = ["# Forecast scorecard", "",
         f"{len(rows)} value calls. Hit {sum(rows.verdict == 'hit')}, missed {sum(rows.verdict == 'missed')}, "
         f"open {sum(rows.verdict == 'open')}. Not scored (bought above value) {sum(rows.verdict == 'bought above value')}. Floor broken on {int(rows['floor_broken'].fillna(False).sum())}.", ""]
    if len(done):
        L += [f"Of the calls whose deadline has passed or that hit, {sum(done.verdict == 'hit') / len(done):.0%} "
              f"reached the engine's value.", ""]
    scored = rows[rows["verdict"].isin(["hit", "missed", "open"])].copy()
    if len(scored):
        scored["ret"] = scored["price_now"] / scored["entry"] - 1
        win, lose = scored[scored["ret"] > 0]["ret"], scored[scored["ret"] <= 0]["ret"]
        ev = (len(win) * (win.mean() if len(win) else 0) + len(lose) * (lose.mean() if len(lose) else 0)) / len(scored)
        L += [f"Expected value so far (price return only): {len(win)} up, average {win.mean() if len(win) else 0:+.1%}; "
              f"{len(lose)} down, average {lose.mean() if len(lose) else 0:+.1%}; per call {ev:+.1%}.", ""]
        floored = scored[scored["floor"].notna()]
        if len(floored):
            held = (floored["price_now"] >= floored["floor"].astype(float)).mean()
            L += [f"Downside values holding (price now at or above the engine's floor): {held:.0%} of "
                  f"{len(floored)} calls (test 6 wants 80%).", ""]
    L += ["A value call is trustworthy when, over many calls, most hit within the deadline and few break "
          "their floor. Until there are about 50 finished calls, treat any rate here as noise.", "",
          "| Batch | Stock | Entry | Value | Now | Progress | Floor broken | Verdict |", "|---|---|---|---|---|---|---|---|"]
    for r in rows.sort_values(["batch", "symbol"]).itertuples():
        prog = f"{r.progress:.0%}" if pd.notna(getattr(r, "progress", None)) else "n/a"
        L.append(f"| {r.batch} | {r.symbol} | {r.entry:.2f} | {r.value:.2f} | {getattr(r, 'price_now', float('nan')):.2f} | "
                 f"{prog} | {'yes' if r.floor_broken else ''} | {r.verdict}{' ' + r.hit_date if isinstance(r.hit_date, str) and r.hit_date else ''} |")
    (RESULTS / "scorecard.md").write_text("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
