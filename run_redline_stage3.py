"""Stage 3 of "Redline & Catalyst": do the AI's redline features add anything to the free text signal?

Inputs: results/redline_stage3_features.csv (Haiku 5.5 read 6,691 blinded 10-K diffs, 2017-2020 and
2022-2025; run_redline_pilot.py --stage3) and Stage 1's monthly signal panel (~/.cache/stage1/signals.parquet,
from run_redline.py). Same universe, freshness (10-K filed in the 45 days before the month), 6-month hold, costs,
up to 15 names and benchmarks as Stage 1.

Candidate rules are scored on 2017-2020; the best three by a crude information ratio (and a ridge model fitted
on 2017-2020 only) are then scored once on 2022-2025. The key comparison is with Stage 1's free rule
(least-changed 10-K) on the same AI-read names: if the AI adds nothing beyond it, the paid reading is not worth
running forward.

  python run_redline_stage3.py
"""
from __future__ import annotations

import numpy as np
import pandas as pd

import run_redline as rl

FEATS = ["new_existential_risks", "risks_removed", "pricing_power_shift", "capacity_or_demand_inflection",
         "guidance_or_tone_shift"]
OUT = rl.b.RESULTS / "redline_stage3.md"


def panel() -> pd.DataFrame:
    S = pd.read_parquet(rl.S1 / "signals.parquet")
    F = pd.read_csv(rl.b.RESULTS / "redline_stage3_features.csv", parse_dates=["filed"])
    F["boilerplate_only"] = F["boilerplate_only"].astype(bool)
    out = []
    for d, g in S.groupby("date"):
        f = F[(F["filed"] < d) & (F["filed"] >= d - rl.FRESH)].sort_values("filed").drop_duplicates("cik", keep="last")
        out.append(g.merge(f[["cik", "filed", "boilerplate_only"] + FEATS], on="cik", how="left"))
    S = pd.concat(out, ignore_index=True)
    S["ai"] = S["risks_removed"].notna()
    S["score"] = ((S["risks_removed"] > 0).astype(float) + S["pricing_power_shift"].fillna(0)
                  + S["capacity_or_demand_inflection"].fillna(0) + S["guidance_or_tone_shift"].fillna(0)
                  - 2 * (S["new_existential_risks"] > 0))
    return S


def ridge(S: pd.DataFrame, lo, hi, lam: float = 10.0) -> pd.Series:
    """Ridge regression of 6-month return over the month's universe mean on the AI features and the free
    Jaccard rank, fitted on [lo, hi] only; returns a prediction for every row."""
    X = pd.DataFrame({f: S[f].fillna(0) for f in FEATS})
    X["existential_any"] = (S["new_existential_risks"] > 0).astype(float)
    X["boilerplate"] = S["boilerplate_only"].fillna(False).astype(float)
    X["jac_rank"] = S.groupby("date")["jac_all"].rank(pct=True).fillna(0.5)
    y = S["fwd_6m"] - S.groupby("date")["fwd_6m"].transform("mean")
    fit = S["ai"] & S["trap_half"] & S["date"].between(lo, hi) & y.notna()
    mu, sd = X[fit].mean(), X[fit].std().replace(0, 1)
    Z = (X - mu) / sd
    A = Z[fit].to_numpy()
    w = np.linalg.solve(A.T @ A + lam * np.eye(A.shape[1]), A.T @ y[fit].clip(-1, 2).to_numpy())
    pd.Series(w, index=X.columns).to_csv(rl.b.RESULTS / "redline_stage3_ridge_weights.csv")
    return pd.Series(Z.to_numpy() @ w, index=S.index)


def main() -> None:
    S = panel()
    S = S[S["fwd_6m"].notna()]
    elig = S["trap_half"] & S["ai"]
    base = S[S["trap_half"]].assign(net=lambda x: x["fwd_6m"] - x["cost"]).groupby("date")["net"].mean()
    bm = rl.bench6()
    jq = S.groupby("date")["jac_all"].rank(pct=True)
    kill = S["new_existential_risks"] > 0
    S["ridge"] = ridge(S, *rl.TRAIN)
    rq = S[elig].groupby("date")["ridge"].rank(pct=True).reindex(S.index)
    cands = {
        "free: least-changed 10-K, top fifth (Stage 1 rule, AI-read names)": (elig & (jq >= 0.8), S["jac_all"]),
        "least-changed 10-K, minus AI existential risks": (elig & (jq >= 0.8) & ~kill, S["jac_all"]),
        "AI composite score >= 2": (elig & (S["score"] >= 2), S["score"]),
        "AI composite score >= 1": (elig & (S["score"] >= 1), S["score"]),
        "AI pricing power +1": (elig & (S["pricing_power_shift"] == 1), S["score"]),
        "AI capacity/demand +1": (elig & (S["capacity_or_demand_inflection"] == 1), S["score"]),
        "AI tone +1": (elig & (S["guidance_or_tone_shift"] == 1), S["score"]),
        "AI risks removed, none added": (elig & (S["risks_removed"] > 0) & ~kill, S["risks_removed"]),
        "AI boilerplate only (nothing new)": (elig & S["boilerplate_only"].fillna(False).astype(bool), S["jac_all"]),
        "least-changed fifth AND AI score >= 1": (elig & (jq >= 0.8) & (S["score"] >= 1), S["jac_all"]),
        "ridge model (fitted 2017-2020), top fifth": (elig & (rq >= 0.8), S["ridge"]),
        "AI-read names, any (control)": (elig, S["trap_score"]),
    }
    res = {n: rl.pick(S, m, r) for n, (m, r) in cands.items()}
    train = {n: rl.score(p, base, bm, *rl.TRAIN) for n, p in res.items()}
    ok = {n: s for n, s in train.items() if s.get("months", 0) >= 12 and np.isfinite(s.get("ir", np.nan))
          and "control" not in n and not n.startswith("free")}
    finalists = sorted(ok, key=lambda n: -ok[n]["ir"])[:3]
    always = ["free: least-changed 10-K, top fifth (Stage 1 rule, AI-read names)", "AI-read names, any (control)"]
    test = {n: rl.score(res[n], base, bm, *rl.TEST) for n in finalists + always}
    robust = {}
    for n in finalists + always[:1]:
        m, r = cands[n]
        sel = m & S["date"].between(*rl.TEST)
        G = S[sel].assign(r=r[sel]).sort_values("r", ascending=False).groupby("date").head(rl.TOP)
        G["net"] = G["fwd_6m"] - G["cost"]
        top5 = list(G.groupby("ticker")["net"].sum().sort_values(ascending=False).index[:5])
        w = G[~G["ticker"].isin(top5)].groupby("date")["net"].mean()
        robust[n] = (G["net"].median(), (1 + w.mean()) ** 2 - 1, top5)
    H = ["| Rule | Months | Names/month | Net (6m, annualised) | Base (top-half trap score) | IWM | SPY | "
         "Months ahead of base | Years ahead | Lost >30% |", "|---|---|---|---|---|---|---|---|---|---|"]
    cov = S[S["trap_half"]].groupby("date")["ai"].mean()
    L = ["# Stage 3 of \"Redline & Catalyst\": AI features from blinded 10-K redlines", "",
         "Haiku 5.5 read 6,691 blinded diffs of consecutive 10-Ks (risk factors and MD&A; added and removed "
         "sentences only; names, tickers and years masked) and returned counts and flags with verbatim quotes. Never "
         "asked about the stock. Same universe, 45-day freshness, next-close fill, 6-month hold, fund costs, up to 15 "
         "names a month as Stage 1. Rules chosen on 2017-2020, three finalists scored once on 2022-2025. "
         f"Share of the universe with a fresh AI-read 10-K in a month: median {cov.median():.0%} (10-Ks cluster in "
         "February-March, so most months have few).", "",
         "## Training years, 2017-2020 (all rules)", ""] + H
    L += [rl._row(n, s) for n, s in train.items()]
    L += ["", f"Finalists (best crude information ratio, excluding the free rule and the control): {', '.join(finalists)}.",
          "", "## Sealed test, 2022 to mid-2025, scored once", ""] + H
    L += [rl._row(n, s) for n, s in test.items()]
    L += ["", "| Rule (test years) | Median name | Without the 5 biggest contributors | Top 5 |", "|---|---|---|---|"]
    L += [f"| {n} | {md:+.1%} | {wo:+.1%} | {', '.join(t5)} |" for n, (md, wo, t5) in robust.items()]
    w = pd.read_csv(rl.b.RESULTS / "redline_stage3_ridge_weights.csv", index_col=0).iloc[:, 0]
    L += ["", "Ridge weights (standardised features, fitted on 2017-2020): "
          + ", ".join(f"{k} {v:+.3f}" for k, v in w.items()) + ".", "",
          "## Leak audit", "",
          "- Inputs audited before dispatch (results/redline_stage3_audit.md): no years, tickers or company names; "
          "no prices or outcomes in any request.",
          "- Each feature is dated by its 10-K's filing date and used only from the next month's first trading day, "
          "within 45 days. Returns come from Sharadar prices after that date (survivorship-free).",
          "- Rules and ridge weights used 2017-2020 only; 2022-2025 was scored once after the choice.",
          "- Hindsight: the model may know how some companies did after 2022. Blinding and fact-only questions limit "
          "it; a win counts as a reason for a forward shadow, not proof.", ""]
    OUT.write_text("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
