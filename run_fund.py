"""Buffett Engine Fund: $100,000 of paper money run by the engine for 12 months.

  python run_fund.py              # fill due orders, apply sell rules, mark to market, write the weekly report
  python run_fund.py --filings    # also list SEC filings of every holding from the last 8 days (for the weekly review)

Everything lives in paper/fund/:
  config.json        capital, dates, sleeves, trading costs (policy.md explains the rules)
  manual_exits.csv   thesis-break sells decided in a weekly review (one line each, with the evidence)
  state.json         which picks batch each sleeve follows, pending orders, names already sold
  trades.csv         every fill (append-only)
  nav.csv            daily value of the fund, each sleeve and the benchmarks
  report.md          the latest weekly report; weekly/<date>.md keeps a copy of each

Mechanics
  * One pool of money, run like the Buffett Partnership: every idea from the engine's picks files (small-cap
    deep read, Partnership) competes for the same cash, within the pool limits in config.json (generals up to
    8 and 70%, workouts up to 4 and 30%); whatever is not used is held in SPY (v1.3; T-bills before). Positions keep their
    source, so each part of the engine still gets its own record.
  * Every order fills at the close of the first trading day after it is created, and no order is dated
    before the git commit that brought its picks file or exit line in (no hindsight).
  * Uninvested money sits in SPY (cash_proxy, total return; v1.3, 20 Dec 2026). Every move into or out of it
    (the opening purchase, and the money each trade takes out or puts back) pays cash_proxy_cost per side
    (0.05%: spread plus a commission allowance; v1.3.1, 21 Dec 2026, before the first trade). The report also shows the same
    fund with that money in T-bills (tbill_proxy, BIL). Dividends are reinvested (adjusted close).
  * Trading cost per fill by liquidity (config "liquidity"): 0.5% for stocks trading $5M+ a day, 1% for
    $1-5M, 2% below that; no buy below $250k a day or above 10% of a day's trading.
  * Sell rules, checked at each run's latest close: small caps at the engine's base value,
    Partnership generals and hidden assets at the conservative value. Workouts are held until the deal
    closes; a holding with no price for 10 trading days (acquired or delisted) is cashed out at its last price.
    Generals and hidden assets are also sold after two years. A new picks file only adds names; holdings
    leave through the sell rules, never because a later file does not list them again.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import time
from pathlib import Path

import pandas as pd

from run_paper import daily

HERE = Path(__file__).parent
PAPER = HERE / "paper"
FUND = PAPER / "fund"
VALUE_CHECKS = FUND / "value_checks.csv"   # add-only re-checks of a holding's value against its newest filings
_ciks: dict | None = None


def cik_of(sym: str) -> int | None:
    global _ciks
    if _ciks is None:
        try:
            from run_backtest import sec_tickers
            _ciks = sec_tickers()
        except Exception as e:  # the Friday Action once lost every CIK this way (26 Dec 2026): say so, use the saved map
            print(f"SEC ticker map unavailable ({e}); using paper/fund/ciks.json")
            _ciks = {}
        saved = FUND / "ciks.json"
        if saved.exists():
            for k, v in json.loads(saved.read_text()).items():
                _ciks.setdefault(k, int(v))
    return _ciks.get(sym.replace("-", "."))


def value_check(sym: str, asof: pd.Timestamp) -> dict | None:
    """The latest value re-check of sym dated on or before asof (v1.4). Picks are never edited; a
    re-check written by the weekly review after reading the newest filings replaces the pick's values,
    pricing reference and read_through from its own date on."""
    if not VALUE_CHECKS.exists():
        return None
    v = pd.read_csv(VALUE_CHECKS, dtype={"read_through": str})
    v = v[(v["symbol"] == sym) & (pd.to_datetime(v["date"]) <= asof)]
    return v.sort_values("date", kind="stable").iloc[-1].to_dict() if len(v) else None
TRADE_COLS = ["date", "sleeve", "symbol", "side", "dollars", "price", "shares", "cost", "reason"]


# ---------------------------------------------------------------- inputs

def load_batch(name: str) -> dict:
    return json.loads((PAPER / name).read_text())


def latest_batch(src: str, asof: pd.Timestamp) -> str | None:
    files = [f for f in sorted(PAPER.glob(src)) if pd.Timestamp(json.loads(f.read_text())["date"]) <= asof]
    return max(files, key=lambda f: json.loads(f.read_text())["date"]).name if files else None


def git_date(path: Path, first: bool = True) -> pd.Timestamp:
    """When a file was first (or last) committed; today if it has uncommitted changes or no history.
    Orders are dated no earlier than this, so a file committed late can't buy at a price already known."""
    today = pd.Timestamp.now().normalize()
    try:
        dirty = subprocess.run(["git", "status", "--porcelain", "--", str(path)], cwd=HERE,
                               capture_output=True, text=True, check=True).stdout.strip()
        log = subprocess.run(["git", "log", "--format=%cI", "--", str(path)], cwd=HERE,
                             capture_output=True, text=True, check=True).stdout.split()
    except (subprocess.CalledProcessError, FileNotFoundError):
        return today
    if dirty or not log:
        return today
    ts = pd.Timestamp(log[-1] if first else log[0])
    return ts.tz_convert("America/New_York").tz_localize(None).normalize()


def pick_info(src: str, sym: str, asof: pd.Timestamp) -> dict:
    """The pick record for sym from the latest picks file of this sleeve that holds it."""
    best = {}
    for f in sorted(PAPER.glob(src)):
        b = json.loads(f.read_text())
        if pd.Timestamp(b["date"]) <= asof:
            for p in b["picks"]:
                if p["symbol"] == sym and b["date"] >= best.get("_date", ""):
                    best = {**p, "_date": b["date"]}
    vc = value_check(sym, asof) if best else None
    if vc:
        best = {**best, "value_low": vc["value_low"], "value_base": vc["value_base"],
                "conservative_value": vc["value_base"], "entry_price": vc["price"], "entry_date": vc["date"],
                "read_through": vc["read_through"], "_checked": vc["date"]}
    return best


def stale(pick: dict, sym: str, d: pd.Timestamp, cfg: dict) -> str | None:
    """v1.4 freshness rule: why a decision on sym must wait for a re-read of its newest filings, or None.
    Applies from cfg['freshness_from']; earlier days replay exactly as they were. From
    cfg['every_filing_from'] (v1.5) every filing of any form since the last read must be in paper/reads.csv."""
    start = cfg.get("freshness_from")
    if not start or d < pd.Timestamp(start):
        return None
    from buffett import freshness
    every = bool(cfg.get("every_filing_from")) and d >= pd.Timestamp(cfg["every_filing_from"])
    return freshness.stale_reason(pick.get("read_through"), cik_of(sym), d, every_filing=every)


def role(pick: dict) -> str:
    """'workout' (held to the deal's end) or 'general' (cheap against value; includes hidden assets)."""
    return "workout" if pick.get("play") == "workout" else "general"


def targets(pool: dict, batch: dict) -> dict[str, float]:
    """Fund-level target weight per symbol, in the file's order."""
    if batch.get("weighted"):
        return {p["symbol"]: float(p["weight"]) for p in batch["picks"]}
    return {p["symbol"]: pool["general_weight"] for p in batch["picks"]}


def sell_price(sleeve: str, pick: dict) -> float | None:
    """The engine's own exit price for a holding, or None to hold."""
    if sleeve == "smallcap":
        return pick.get("value_base")
    if sleeve == "partnership" and role(pick) == "general":
        return pick.get("conservative_value")
    return None


PRICE_CACHE = FUND / "prices"   # last full series Yahoo served for each symbol, committed with the fund


class Prices:
    """Daily prices from Yahoo. Every series is saved to paper/fund/prices/, whole, each run: Yahoo drops
    the history of acquired and delisted tickers (404), and the fund still has to value and sell them
    from the last series it saw. Any other failure stops the run, so a rate limit is never mistaken
    for a delisting."""

    def __init__(self, start: pd.Timestamp):
        self.start, self.cache = start - pd.Timedelta(days=10), {}

    def __call__(self, sym: str) -> pd.DataFrame:
        if sym in self.cache:
            return self.cache[sym]
        saved = PRICE_CACHE / f"{sym}.csv"
        for attempt in range(4):  # Yahoo rate-limits now and then
            try:
                px = daily(sym, f"{self.start:%Y-%m-%d}")
                break
            except Exception as e:
                if "404" in str(e):
                    px = pd.read_csv(saved, index_col=0, parse_dates=True) if saved.exists() else \
                        pd.DataFrame(columns=["close", "adjclose", "volume"], index=pd.DatetimeIndex([]))
                    print(f"{sym}: Yahoo has no prices (404); using the {len(px)} saved days")
                    self.cache[sym] = px
                    return px
                if attempt == 3:
                    raise SystemExit(f"Yahoo failed for {sym} ({e}); stopping so nothing is mispriced. Run again later.")
                time.sleep(10 * (attempt + 1))
        now = pd.Timestamp.now(tz="America/New_York")
        if now.hour * 60 + now.minute < 16 * 60 + 30:  # today's bar is not a close yet
            px = px[px.index < now.tz_localize(None).normalize()]
        PRICE_CACHE.mkdir(parents=True, exist_ok=True)
        px.to_csv(saved)
        self.cache[sym] = px
        return px

    def at(self, sym: str, d: pd.Timestamp) -> tuple[float, float, pd.Timestamp] | None:
        """(close, adjclose, date) on d, or the last one before it."""
        px = self(sym)
        px = px[px.index <= d]
        if px.empty:
            return None
        return float(px["close"].iloc[-1]), float(px["adjclose"].iloc[-1]), px.index[-1]


# ---------------------------------------------------------------- the book

class Book:
    """Trades hold dollars, never share counts. A position's value on day d is its dollars times
    adjclose(d) / adjclose(fill day), read from today's adjusted series. Yahoo re-adjusts the whole
    series after every dividend and split, and this ratio is unchanged by that, so dividends are
    reinvested, splits are handled, and past values never move."""

    def __init__(self, cfg: dict, trades: pd.DataFrame, px: Prices, inception: pd.Timestamp):
        self.cfg, self.trades, self.px, self.inception = cfg, trades, px, inception
        self.banned: dict[str, str] = {}
        self.waiting: dict[str, str] = {}   # decisions held until the newest filings are read (v1.4)
        bil = px.at(cfg["cash_proxy"], inception)
        if bil is None:  # no prices for the idle-money holding means no honest balance: stop rather than guess
            raise SystemExit(f"no {cfg['cash_proxy']} prices from Yahoo; try again later")
        self.bil0 = bil[1]

    def mark(self, sym: str, d: pd.Timestamp) -> tuple[float, float, pd.Timestamp]:
        """(close, adjclose, date) on or before d; with no price history at all, the last fill price."""
        q = self.px.at(sym, d)
        if q is not None:
            return q
        t = self.trades[(self.trades["symbol"] == sym) & (self.trades["date"] <= d)]
        p = float(t["price"].iloc[-1]) if len(t) else float("nan")
        return p, p, (t["date"].iloc[-1] if len(t) else d)

    def holdings(self, sleeve: str | None, d: pd.Timestamp) -> dict[str, float]:
        """Units per symbol, in adjclose terms (value = units x adjclose); sleeve None = the whole pool."""
        t = self.trades[self.trades["date"] <= d]
        if sleeve is not None:
            t = t[t["sleeve"] == sleeve]
        u: dict[str, float] = {}
        for r in t.itertuples():
            if r.side == "sell":  # every sale is of the whole position
                u[r.symbol] = 0.0
            else:
                u[r.symbol] = u.get(r.symbol, 0) + r.dollars / self.mark(r.symbol, r.date)[1]
        return {k: v for k, v in u.items() if v > 1e-9}

    def lot(self, sleeve: str, sym: str) -> pd.DataFrame:
        """The buys of the position now held (after its last sale, if it was held before)."""
        t = self.trades[(self.trades["sleeve"] == sleeve) & (self.trades["symbol"] == sym)]
        sells = t.loc[t.side == "sell", "date"]
        if len(sells):
            t = t[t["date"] > sells.max()]
        return t[t.side == "buy"]

    def target(self, sleeve: str, sym: str, pick: dict, d: pd.Timestamp | None = None) -> float | None:
        """The engine's sell price in today's (split-adjusted) dollars. A pick's value is in dollars of
        the run that wrote it, so the split factor is today's series on that run's pricing date over the
        price the run saw (the latest batch's own price when a stock is picked again after a split).
        Picks without a recorded price fall back to the lot's first buy, which only holds when the
        pick came before the buy.

        Distributions paid since the pick lower the target too (backlog 18): a $5 liquidating payout
        on a $20 stock leaves less value per share. The factor is the dividend part of Yahoo's
        adjustment, (adjclose / close) on the pick's date over the same ratio on d."""
        tp = sell_price(sleeve, pick)
        if not tp:
            return tp
        ref = pick.get("entry_price") or pick.get("price")
        ref_date = pick.get("entry_date") or pick.get("_date")
        if ref and ref_date:
            then, ref = self.px.at(sym, pd.Timestamp(ref_date)), float(ref)
        else:
            buys = self.lot(sleeve, sym)
            if buys.empty or pd.Timestamp(pick.get("_date", "1900-01-01")) > buys["date"].min():
                return tp
            then, ref = self.px.at(sym, buys["date"].min()), float(buys["price"].iloc[0])
        if not then:
            return tp
        now = self.px.at(sym, d if d is not None else pd.Timestamp.today())
        paid_out = (then[1] / then[0]) / (now[1] / now[0]) if now and then[0] and now[0] else 1.0
        return tp * (then[0] / ref) * min(paid_out, 1.0)

    def cash(self, d: pd.Timestamp, proxy: str | None = None) -> float:
        """The pool's idle money in dollars on d, held in the cash proxy (SPY from v1.3), or in `proxy` for the
        comparison line (the same trades with idle money in T-bills)."""
        cfg, bil = self.cfg, proxy or self.cfg["cash_proxy"]
        c = cfg.get("cash_proxy_cost", 0.0)     # per side, on every move into or out of the parking fund
        units = cfg["capital"] * (1 - c) / (self.px.at(bil, self.inception)[1] if proxy else self.bil0)
        t = self.trades[self.trades["date"] <= d]
        for _, r in t.iterrows():
            flow = (-r["dollars"] if r["side"] == "buy" else r["dollars"]) - r["cost"]
            units += (flow - abs(flow) * c) / self.px.at(bil, r["date"])[1]
        return units * self.px.at(bil, d)[1]

    def positions(self, sleeve: str | None, d: pd.Timestamp) -> float:
        return sum(u * self.mark(s, d)[1] for s, u in self.holdings(sleeve, d).items())

    def value(self, d: pd.Timestamp) -> float:
        return self.cash(d) + self.positions(None, d)

    def source_return(self, sleeve: str, d: pd.Timestamp) -> float | None:
        """Return on the money this part of the engine has put to work, costs included."""
        t = self.trades[(self.trades["sleeve"] == sleeve) & (self.trades["date"] <= d)]
        bought = t.loc[t.side == "buy", "dollars"].sum()
        if not bought:
            return None
        return (self.positions(sleeve, d) + t.loc[t.side == "sell", "dollars"].sum() - t["cost"].sum()) / bought - 1

    def fill(self, d: pd.Timestamp, sleeve: str, sym: str, side: str, dollars: float, reason: str,
             at: tuple | None = None) -> None:
        close = (at or self.mark(sym, d))[0]
        cost = abs(dollars) * self.cost_rate(sleeve, sym, d)
        row = {"date": d, "sleeve": sleeve, "symbol": sym, "side": side, "dollars": round(dollars, 6),
               "price": round(close, 4), "shares": round(dollars / close, 4), "cost": round(cost, 2),
               "reason": reason}
        self.trades = pd.concat([self.trades, pd.DataFrame([row])], ignore_index=True)
        self.trades["date"] = pd.to_datetime(self.trades["date"])
        print(f"{d:%Y-%m-%d} {sleeve:11s} {side:4s} {sym:6s} ${dollars:>10,.0f} @ {close:.2f}  {reason}")

    def dollar_volume(self, sym: str, d: pd.Timestamp) -> float | None:
        """Average daily dollar volume over the window before d."""
        px = self.px(sym)
        if "volume" not in px:
            return None
        w = px[px.index < d].tail(self.cfg.get("liquidity", {}).get("window_days", 30))
        return float((w["close"] * w["volume"]).mean()) if len(w) else None

    def cost_rate(self, sleeve: str, sym: str, d: pd.Timestamp) -> float:
        """Trading cost per dollar: the sleeve's base cost, raised for thinly traded stocks."""
        base = self.cfg["cost"]
        liq, adv = self.cfg.get("liquidity"), self.dollar_volume(sym, d)
        if not liq or adv is None:
            return base
        return max(base, next(c for floor, c in liq["cost_tiers"] if adv >= floor))

    def too_illiquid(self, sym: str, d: pd.Timestamp, dollars: float) -> str | None:
        liq, adv = self.cfg.get("liquidity"), self.dollar_volume(sym, d)
        if not liq or adv is None:
            return None
        if adv < liq["min_dollar_volume"]:
            return f"trades only ${adv:,.0f} a day (minimum ${liq['min_dollar_volume']:,.0f})"
        if dollars > liq["max_share_of_volume"] * adv:
            return f"order would be {dollars / adv:.0%} of a day's trading"
        return None

    def sell_all(self, d, sleeve, sym, reason, at=None):
        u = self.holdings(sleeve, d).get(sym, 0)
        if u > 0:
            self.fill(d, sleeve, sym, "sell", u * self.mark(sym, d)[1], reason, at)

    def add(self, d: pd.Timestamp, sleeve: str, batch_name: str, exited: list[str],
            only: set[str] | None = None) -> set[str]:
        """Buy the batch's new names at their target weights of the whole fund, while the pool has room
        (count and total limits for generals and workouts) and cash. Names skipped for room or liquidity
        are simply not bought. Returns the names that had no price on d, to be tried at later closes."""
        pool, batch = self.cfg["pool"], load_batch(batch_name)
        missing: set[str] = set()
        for s, w in targets(pool, batch).items():
            if (only is not None and s not in only) or s in exited or s in self.holdings(None, d):
                continue
            ban = self.banned.get(s)
            if ban and d - pd.Timestamp(ban) < pd.Timedelta(days=365):
                print(f"not bought {s}: sold on a broken thesis {ban}; barred for a year")
                continue
            kind = role(next(p for p in batch["picks"] if p["symbol"] == s))
            why_stale = stale({**next(p for p in batch["picks"] if p["symbol"] == s),
                               **({"read_through": value_check(s, d)["read_through"]} if value_check(s, d) else {})},
                              s, d, self.cfg)
            if why_stale:
                print(f"not bought {s}: {why_stale}")
                self.waiting[s] = f"not bought: {why_stale}"
                continue
            nav = self.value(d)
            same = [(x, u) for sl in self.cfg["sleeves"] for x, u in self.holdings(sl, d).items()
                    if role(pick_info(self.cfg["sleeves"][sl]["source"], x, d)) == kind]
            used = sum(u * self.mark(x, d)[1] for x, u in same) / nav
            max_n, max_total = pool[f"max_{kind}s"], pool[f"max_{kind}_total"]
            if kind == "workout":
                # Workouts stand in for cash when generals are scarce, as in the Partnership: with
                # fewer than few_generals generals held, the workout limits widen.
                gens = sum(1 for sl in self.cfg["sleeves"] for x in self.holdings(sl, d)
                           if role(pick_info(self.cfg["sleeves"][sl]["source"], x, d)) == "general")
                if gens < pool.get("few_generals", 0):
                    max_n, max_total = pool["max_workouts_scarce"], pool["max_workout_total_scarce"]
            room = max_total - used
            if len(same) >= max_n or room <= 0.01:
                print(f"no room for {s}: {len(same)} {kind}s, {used:.0%} of the fund")
                continue
            q = self.px.at(s, d)
            if q is None or q[2] < d - pd.Timedelta(days=5):
                print(f"skip {s}: no price on {d:%Y-%m-%d}; trying the next close")
                missing.add(s)
                continue
            amt = min(w, room) * nav
            amt = min(amt, self.cash(d) / (1 + self.cost_rate(sleeve, s, d)))
            why = self.too_illiquid(s, d, amt)
            if why:
                print(f"not bought {s}: {why}")
                continue
            if amt > 0.005 * nav:
                self.fill(d, sleeve, s, "buy", amt, f"{batch['batch']}: {kind}, target {w:.1%} of the fund")
        return missing


# ---------------------------------------------------------------- one run

def run(list_filings: bool = False) -> None:
    cfg = json.loads((FUND / "config.json").read_text())
    state_f, trades_f = FUND / "state.json", FUND / "trades.csv"
    state = json.loads(state_f.read_text()) if state_f.exists() else {"applied": {}, "exited": {}, "pending": [],
                                                                       "manual_done": []}
    trades = pd.read_csv(trades_f, parse_dates=["date"]) if trades_f.exists() else pd.DataFrame(columns=TRADE_COLS)
    trades["date"] = pd.to_datetime(trades["date"])
    start = pd.Timestamp(cfg["start"])
    px = Prices(start)
    cal = px("SPY").index
    after_start = cal[cal > start]
    if after_start.empty:
        print("waiting for the first close after the start date")
        return
    inception = pd.Timestamp(state.get("inception", after_start[0]))
    state["inception"] = f"{inception:%Y-%m-%d}"
    asof = min(cal[-1], pd.Timestamp(cfg["end"]) + pd.Timedelta(days=6))
    book = Book(cfg, trades, px, inception)
    book.banned = state.setdefault("banned", {})  # thesis-break sales: never reset by a new picks file
    next_day = lambda d: cal[cal > d][0] if (cal > d).any() else None

    # 1. New engine output -> add orders; thesis-break exits from the weekly review -> exit orders.
    for sleeve, sc in cfg["sleeves"].items():
        name = latest_batch(sc["source"], asof)
        if name and state["applied"].get(sleeve) != name:
            created = max(pd.Timestamp(load_batch(name)["date"]), start, git_date(PAPER / name))
            state["pending"].append({"created": f"{created:%Y-%m-%d}", "sleeve": sleeve, "kind": "add",
                                     "batch": name, "reason": f"new picks {name}"})
            state["applied"][sleeve] = name
            state["exited"][sleeve] = []
    manual = pd.read_csv(FUND / "manual_exits.csv")
    manual_seen = git_date(FUND / "manual_exits.csv", first=False)
    for _, m in manual.iterrows():
        key = f"{m['created']}|{m['sleeve']}|{m['symbol']}"
        if key not in state["manual_done"]:
            created = max(pd.Timestamp(m["created"]), manual_seen)
            state["pending"].append({"created": f"{created:%Y-%m-%d}", "sleeve": m["sleeve"], "kind": "exit",
                                     "symbol": m["symbol"], "reason": f"review: {m['reason']}"})
            state["manual_done"].append(key)
            state["banned"][m["symbol"]] = f"{created:%Y-%m-%d}"

    # 2. Fill every order whose fill day (first close after it was created) has arrived. Exits go first.
    still = []
    for o in sorted(state["pending"], key=lambda o: (o["created"], o["kind"] != "exit")):
        d = next_day(pd.Timestamp(o["created"]))
        if d is None or d > asof:
            still.append(o)
            continue
        if o["kind"] == "exit":
            book.sell_all(d, o["sleeve"], o["symbol"], o["reason"])
            state["exited"].setdefault(o["sleeve"], []).append(o["symbol"])
        else:
            # Names with no price are tried at each later close, for up to stale_days closes, then dropped.
            only, first = set(o["only"]) if o.get("only") else None, pd.Timestamp(o.get("first_try", d))
            while d is not None and d <= asof:
                only = book.add(d, o["sleeve"], o["batch"], state["exited"].get(o["sleeve"], []), only)
                if not only:
                    break
                if len(cal[(cal >= first) & (cal <= d)]) >= cfg["stale_days"]:
                    print(f"gave up on {sorted(only)}: no price for {cfg['stale_days']} closes")
                    only = set()
                    break
                d = next_day(d)
            if only:
                still.append({**o, "created": f"{asof:%Y-%m-%d}", "only": sorted(only),
                              "first_try": f"{first:%Y-%m-%d}"})
    state["pending"] = still

    # 3. Sell rules at the latest close; stale prices (acquired / delisted) cashed out at the last price.
    for sleeve, sc in cfg["sleeves"].items():
        pending_syms = {o.get("symbol") for o in state["pending"] if o["sleeve"] == sleeve}
        for s in book.holdings(sleeve, asof):
            q = book.mark(s, asof)
            pick = pick_info(sc["source"], s, asof)
            if len(cal[(cal > q[2]) & (cal <= asof)]) >= cfg["stale_days"]:
                book.sell_all(asof, sleeve, s, f"no price since {q[2]:%Y-%m-%d}: cashed out at last close", at=q)
                state["exited"].setdefault(sleeve, []).append(s)
                continue
            if s in pending_syms:
                continue
            first_buy = book.lot(sleeve, s)["date"].min()
            target = book.target(sleeve, s, pick, asof)
            why_stale = stale(pick, s, asof, cfg)
            if why_stale:
                book.waiting[s] = f"value not re-checked ({why_stale}); no value-based sale until it is"
            if target and q[0] >= target and why_stale:
                print(f"hold {s}: at its value {target:.2f}, but {why_stale}")
                continue
            if target and q[0] >= target:
                reason = f"reached engine value {target:.2f}"
            elif role(pick) == "general" and asof - first_buy >= pd.Timedelta(days=730):
                reason = "held two years without reaching value (partnership rule)"
            else:
                continue
            state["pending"].append({"created": f"{asof:%Y-%m-%d}", "sleeve": sleeve, "kind": "exit",
                                     "symbol": s, "reason": reason})

    trades = book.trades.assign(date=pd.to_datetime(book.trades["date"])).sort_values("date", kind="stable")
    trades.assign(date=trades["date"].dt.strftime("%Y-%m-%d")).to_csv(trades_f, index=False)
    state_f.write_text(json.dumps(state, indent=1) + "\n")
    nav = nav_series(book, cfg, cal, inception, asof)
    nav.to_csv(FUND / "nav.csv", float_format="%.2f")
    text = report(book, cfg, state, nav, asof, filings(book, cfg, asof) if list_filings else None)
    (FUND / "report.md").write_text(text)
    (FUND / "weekly").mkdir(exist_ok=True)
    (FUND / "weekly" / f"{asof:%Y-%m-%d}.md").write_text(text)
    print(text)


def nav_series(book: Book, cfg: dict, cal, inception, asof) -> pd.DataFrame:
    days = cal[(cal >= inception) & (cal <= asof)]
    rows = []
    for d in days:
        r = {"date": d, "fund": book.value(d), "cash": book.cash(d)}
        if cfg.get("tbill_proxy") and cfg["tbill_proxy"] != cfg["cash_proxy"]:
            r["fund_tbills"] = book.positions(None, d) + book.cash(d, cfg["tbill_proxy"])
        for s in cfg["sleeves"]:
            r[f"{s}_positions"] = book.positions(s, d)
        for b in dict.fromkeys(cfg["benchmarks"] + [cfg["cash_proxy"], cfg.get("tbill_proxy", "BIL")]):
            r[b] = cfg["capital"] * book.px.at(b, d)[1] / book.px.at(b, inception)[1]
        r["cash_share"] = r["cash"] / r["fund"]
        rows.append(r)
    nav = pd.DataFrame(rows).set_index("date")
    # Style yardsticks (IMPROVEMENT.md, test 2): SPY and IWM mixed each day with T-bills in the fund's own
    # idle-money share, as before v1.3, so the record stays comparable.
    tb = cfg.get("tbill_proxy", "BIL")
    w = nav["cash_share"].shift(1).fillna(1.0)
    ret = w * nav[tb].pct_change() + (1 - w) * nav["SPY"].pct_change()
    nav["SPY+cash"] = cfg["capital"] * (1 + ret.fillna(0)).cumprod()
    ret = w * nav[tb].pct_change() + (1 - w) * nav["IWM"].pct_change()
    nav["IWM+cash"] = cfg["capital"] * (1 + ret.fillna(0)).cumprod()
    return nav


# ---------------------------------------------------------------- outputs

def filings(book: Book, cfg: dict, asof: pd.Timestamp) -> list[str]:
    from buffett import events
    from buffett.fetch import DATA_DIR
    from run_backtest import sec_tickers
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    ciks = sec_tickers()
    idx = events.recent_index(asof + pd.Timedelta(days=1), days=8)
    out = []
    for sleeve in cfg["sleeves"]:
        for s in book.holdings(sleeve, asof):
            cik = ciks.get(s.replace("-", "."))
            own = idx[idx["cik"] == cik] if cik else idx.iloc[:0]
            insider = own[own["form"].isin(["3", "4", "5", "144", "4/A"])]
            if len(insider):
                out.append(f"{s} ({sleeve}): {len(insider)} insider forms (3/4/144)")
            for _, f in own.drop(insider.index).sort_values("filed").iterrows():
                out.append(f"{s} ({sleeve}): {f['form']} filed {f['filed']:%Y-%m-%d} "
                           f"https://www.sec.gov/Archives/{f['path']}")
    return out


def pct(x: float) -> str:
    return f"{x:+.1%}"


def drawdown(s: pd.Series) -> float:
    return float((s / s.cummax() - 1).min())


def report(book: Book, cfg: dict, state: dict, nav: pd.DataFrame, asof, filing_lines) -> str:
    cap = cfg["capital"]
    week = nav[nav.index <= asof - pd.Timedelta(days=7)]
    wk0 = week.iloc[-1] if len(week) else nav.iloc[0]
    last = nav.iloc[-1]
    day_n = len(nav)
    L = [f"# {cfg['name']}: week ending {asof:%Y-%m-%d}", "",
         f"Started with ${cap:,.0f} on {book.inception:%Y-%m-%d}; runs to {cfg['end']} (trading day {day_n}).", "",
         f"**Value ${last['fund']:,.0f}**: {pct(last['fund'] / wk0['fund'] - 1)} this week, "
         f"{pct(last['fund'] / cap - 1)} since the start.", "",
         "| | This week | Since start | Worst drop |", "|---|---|---|---|"]
    tb = cfg.get("tbill_proxy", "BIL")
    extra = [("fund_tbills", "Same fund, idle money in T-bills")] if "fund_tbills" in nav else []
    for col, label in [("fund", "**Fund**")] + extra + \
            [(b, b) for b in cfg["benchmarks"]] + [("SPY+cash", "SPY + T-bills, same idle share"),
                                                ("IWM+cash", "IWM + T-bills, same idle share"),
                                                (tb, "T-bills (BIL)")]:
        base = cap
        L.append(f"| {label} | {pct(last[col] / wk0[col] - 1)} | {pct(last[col] / base - 1)} | "
                 f"{pct(drawdown(nav[col]))} |")
    cash = book.cash(asof)
    where = "SPY" if cfg["cash_proxy"] == "SPY" else "T-bills"
    L += ["", f"Benchmarks are ${cap:,.0f} bought the same day. The fund holds {max(cash, 0) / last['fund']:.0%} "
              f"of its money outside picks, in {where} (${cash:,.0f}).", "", "## Each part of the engine", "",
          "| Source | Invested now | Return on money it used | Following |", "|---|---|---|---|"]
    for sleeve, sc in cfg["sleeves"].items():
        r = book.source_return(sleeve, asof)
        L.append(f"| {sc['label']} | ${book.positions(sleeve, asof):,.0f} | {pct(r) if r is not None else 'nothing bought yet'} | "
                 f"{state['applied'].get(sleeve) or 'no picks file yet'} |")
    held = [(sl, x, u) for sl in cfg["sleeves"] for x, u in book.holdings(sl, asof).items()]
    if held:
        L += ["", "## Holdings", "", "| Holding | Source | Kind | Value | Weight | Return | Sell at | Price now |",
              "|---|---|---|---|---|---|---|---|"]
        rows = []
        for sl, x, u in held:
            pick = pick_info(cfg["sleeves"][sl]["source"], x, asof)
            close, adj, _ = book.mark(x, asof)
            invested = book.lot(sl, x)["dollars"].sum()
            val = u * adj
            tp = book.target(sl, x, pick, asof)
            rows.append((val, f"| {x} | {sl} | {role(pick)} | ${val:,.0f} | {val / last['fund']:.0%} | "
                              f"{pct(val / invested - 1)} | {f'{tp:.2f}' if tp else 'hold'} | {close:.2f} |"))
        L += [r for _, r in sorted(rows, reverse=True)]
    L.append("")

    recent = book.trades[book.trades["date"] > asof - pd.Timedelta(days=7)]
    L += ["## Trades this week", ""]
    L += [f"- {r.date:%Y-%m-%d} {r.side} {r.symbol} ({r.sleeve}) ${r.dollars:,.0f} at {r.price:.2f}: {r.reason}"
          for r in recent.itertuples()] or ["- None."]
    if getattr(book, "waiting", None):
        L += ["", "## Waiting on a check of the newest filings (v1.4 rule)", ""] + \
             [f"- {s}: {w}" for s, w in sorted(book.waiting.items())]
    L += ["", "## Orders for next week", ""]
    L += [f"- {o['kind']} {o.get('symbol') or o.get('batch')} ({o['sleeve']}): {o['reason']}"
          for o in state["pending"]] or ["- None."]
    near = []
    for sleeve, sc in cfg["sleeves"].items():
        for s in book.holdings(sleeve, asof):
            tp = book.target(sleeve, s, pick_info(sc["source"], s, asof), asof)
            if tp:
                gap = tp / book.mark(s, asof)[0] - 1
                if 0 < gap <= 0.10:
                    near.append(f"- {s} is {gap:.0%} below its sell price {tp:.2f}")
    if near:
        L += ["", "## Close to the sell price", ""] + near
    if filing_lines is not None:
        L += ["", "## New SEC filings by holdings (last 8 days)", ""] + (
            [f"- {x}" for x in filing_lines] or ["- None."])
    c = cfg.get("cash_proxy_cost", 0.0)
    tr = book.trades
    flows = ((tr["dollars"] + tr["cost"]).abs() * c).sum() + cfg["capital"] * c
    L += ["", f"Costs paid so far: ${tr['cost'].sum():,.0f} on stock trades, ${flows:,.0f} moving money in and out of "
          f"{cfg['cash_proxy']}. Paper money; not advice.", ""]
    return "\n".join(L)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--filings", action="store_true")
    run(ap.parse_args().filings)
