"""The engine: one row per weekend, then four questions asked of that table.

COMEX metals futures shut on Friday at 17:00 New York time and reopen on Sunday at 18:00.
Hyperliquid perps keep trading. For each weekend we measure two numbers:
    perp_move = log(perp price just before COMEX reopens / perp price at Friday's COMEX close)
    gap       = log(COMEX's first price on Sunday / COMEX's price at Friday's close)
"""
import numpy as np
import pandas as pd
import data

NY = "America/New_York"
LOCK = pd.Timestamp("2026-09-21")   # weekends from here on are "locked": no rule or parameter is chosen using them
TRIGGER = 0.005                     # hedge once the perp has moved 0.5% from Friday's level (fixed before any result)
FEE_BP = {"PAXG": 4.5, "xyz:GOLD": 9.0}   # taker fee per side, basis points, base tier. xyz perps pay double (see README)
SLIPPAGE_BP = (2, 10)               # assumed cost of crossing the spread, per side: a stated range, not a measurement
PARTICIPATION = 0.10                # assume a hedger can be 10% of the volume traded without moving the price much
MIN_PAST = 20                       # weekends of history needed before the first walk-forward forecast


def perp_closes(coin):
    """Perp close prices stamped at the END of each bar (UTC). The API only keeps about 5,000 bars per
    bar size, so recent history is hourly and older history is 2-hourly, then 4-hourly."""
    out = None
    for interval, hours in (("1h", 1), ("2h", 2), ("4h", 4)):
        bars = data.perp_candles(coin, interval)
        s = pd.Series(bars["c"].values, index=bars.index + pd.Timedelta(hours=hours))
        out = s if out is None else pd.concat([s[s.index < out.index.min()], out])
    return out


def perp_dollar_volume(coin):
    """Dollars traded per hourly bar, indexed by bar START (recent history only: about 5,000 hours)."""
    bars = data.perp_candles(coin, "1h")
    return bars["v"] * bars["c"]


def weekend_table(metal, coin):
    """One row per regular weekend: Yahoo has COMEX bars starting Friday 15:00 and 16:00 New York time, and the
    next bar starts Sunday 18:00. That drops holidays and weekends where Yahoo's Friday data stops early.

    Yahoo problem: the close of each session's LAST bar is not the last trade at 17:00. It is the official
    settlement price, which COMEX fixes at about 13:30. So the last reliable COMEX price on a Friday is at 16:00
    (the close of the 15:00 bar). To count only the hours when COMEX is shut, we measure COMEX from 16:00 and
    take off the perp's move between 16:00 and 17:00, when both markets were open and moving together."""
    comex = data.comex_bars(data.METALS[metal][0])
    perp = perp_closes(coin)
    idx = comex.index
    local = idx.tz_localize("UTC").tz_convert(NY)
    rows = []
    for i in range(1, len(idx) - 1):
        before, last, first = local[i - 1], local[i], local[i + 1]
        friday = before.dayofweek == 4 and before.hour == 15 and last.dayofweek == 4 and last.hour == 16
        if not (friday and first.dayofweek == 6 and first.hour == 18 and (first - last).days < 3):
            continue
        four_pm, five_pm, reopen = idx[i], idx[i] + pd.Timedelta(hours=1), idx[i + 1]
        if perp.loc[:four_pm].empty or (four_pm - perp.loc[:four_pm].index[-1]) > pd.Timedelta(hours=4):
            continue   # the perp was not trading yet
        rows.append({
            "reopen": reopen, "fri_close_time": five_pm,
            "comex_4pm": comex["Close"].iloc[i - 1], "comex_sun": comex["Open"].iloc[i + 1],
            "perp_4pm": perp.loc[:four_pm].iloc[-1], "perp_fri": perp.loc[:five_pm].iloc[-1], "perp_sun": perp.loc[:reopen].iloc[-1],
        })
    w = pd.DataFrame(rows).set_index("reopen")
    w["perp_move"] = np.log(w.perp_sun / w.perp_fri)                                   # 17:00 Friday to the reopen
    w["gap"] = np.log(w.comex_sun / w.comex_4pm) - np.log(w.perp_fri / w.perp_4pm)     # COMEX over the same hours
    w["perp_move_from_4pm"] = np.log(w.perp_sun / w.perp_4pm)                          # the simpler version, as a check
    w["gap_from_4pm"] = np.log(w.comex_sun / w.comex_4pm)
    return w


# --- 1. Discovery: how much of the gap does the weekend perp move explain? ----------------------------

def fit(x, y):
    """Least-squares line y = intercept + slope * x. Returns slope, intercept, R-squared and the slope's t-statistic."""
    slope, intercept = np.polyfit(x, y, 1)
    resid = y - (intercept + slope * x)
    r2 = 1 - resid.var() / y.var()
    se = np.sqrt(resid.var(ddof=2) / ((x - x.mean()) ** 2).sum())
    return slope, intercept, r2, slope / se


def discovery(w):
    slope, _, r2, t = fit(w.perp_move.values, w.gap.values)
    keep = w.perp_move.abs().rank(ascending=False) > 2            # the same test without the two biggest weekends
    _, _, r2_trim, _ = fit(w.perp_move[keep].values, w.gap[keep].values)
    _, _, r2_4pm, _ = fit(w.perp_move_from_4pm.values, w.gap_from_4pm.values)
    return {"weekends": len(w), "first": f"{w.index.min():%Y-%m-%d}", "slope": round(slope, 2), "t": round(t, 1),
            "r2": round(r2, 2), "r2_without_two_biggest": round(r2_trim, 2), "r2_measured_from_4pm": round(r2_4pm, 2),
            "same_direction_pct": round(100 * (np.sign(w.perp_move) == np.sign(w.gap)).mean()),
            "gap_sd_bp": round(w.gap.std() * 1e4)}


def timing(w, coin, hours_before=(24, 12, 6, 3, 0)):
    """When does the information arrive? Repeat the fit using only the perp's move from Friday's close up to
    a given number of hours BEFORE COMEX reopens. If R-squared is already high a day before, the gap is known
    early; if it only rises at the end, the gap is priced in the last hours."""
    perp = perp_closes(coin)
    out = {}
    for h in hours_before:
        early = [np.log(perp.loc[:reopen - pd.Timedelta(hours=h)].iloc[-1] / row.perp_fri) for reopen, row in w.iterrows()]
        out[h] = round(float(fit(np.array(early), w.gap.values)[2]), 2)
    return out


# --- 2. Sunday-night estimator: expected reopening gap with an 80% band, walk-forward ------------------

def walk_forward(w):
    """For each weekend, fit the line on EARLIER weekends only, then forecast this one.
    The 80% band is the forecast plus the 10th and 90th percentiles of the earlier forecast errors."""
    rows = []
    for i in range(MIN_PAST, len(w)):
        past, now = w.iloc[:i], w.iloc[i]
        slope, intercept, _, _ = fit(past.perp_move.values, past.gap.values)
        errors = past.gap - (intercept + slope * past.perp_move)
        forecast = intercept + slope * now.perp_move
        rows.append({"reopen": w.index[i], "slope": slope, "forecast": forecast, "gap": now.gap,
                     "low": forecast + errors.quantile(0.10), "high": forecast + errors.quantile(0.90)})
    f = pd.DataFrame(rows).set_index("reopen")
    f["inside"] = (f.gap >= f.low) & (f.gap <= f.high)
    f["error"] = f.gap - f.forecast
    return f


# --- 3. The hedge ------------------------------------------------------------------------------------

def shock_hedge(w, coin, trigger=TRIGGER):
    """A book carries metal over the weekend and cannot trade COMEX. Rule: at the first hourly perp close where
    the perp has moved more than `trigger` from its Friday level, hedge the position on the perp, sized by the
    slope fitted on earlier weekends. Close the hedge when COMEX reopens. If the trigger never fires, do nothing.

    Per unit of metal held, a long book's weekend result is `gap` (a short book's is the opposite). With the hedge
    on it becomes gap - ratio * (perp move after entry). Costs: two taker fees, slippage each way, and the absolute
    funding over the hours held (worst case: always paid)."""
    perp, funding, volume = perp_closes(coin), data.perp_funding(coin), perp_dollar_volume(coin)
    forecasts = walk_forward(w)
    rows = []
    for reopen, f in forecasts.iterrows():
        row = w.loc[reopen]
        path = np.log(perp.loc[row.fri_close_time:reopen].iloc[1:] / row.perp_fri)   # perp move so far, hour by hour
        fired = path[path.abs() > trigger]
        out = {"reopen": reopen, "gap": row.gap, "hedged": False, "ratio": f.slope, "after_entry": 0.0, "cost_low": 0.0, "cost_high": 0.0}
        if len(fired) and fired.index[0] < reopen:
            entry = fired.index[0]
            after_entry = row.perp_move - fired.iloc[0]
            paid = funding.loc[entry:reopen].abs().sum()
            two_hours = volume.loc[entry:entry + pd.Timedelta(hours=1)]         # the two hourly bars after the trigger
            out.update(hedged=True, entry=entry, after_entry=after_entry, hours_held=(reopen - entry) / pd.Timedelta(hours=1),
                       volume_2h_musd=two_hours.sum() / 1e6 if len(two_hours) == 2 else np.nan,
                       cost_low=f.slope * (2 * (FEE_BP[coin] + SLIPPAGE_BP[0]) / 1e4 + paid),
                       cost_high=f.slope * (2 * (FEE_BP[coin] + SLIPPAGE_BP[1]) / 1e4 + paid))
        rows.append(out)
    h = pd.DataFrame(rows).set_index("reopen")
    h["hedged_gap"] = h.gap - h.ratio * h.after_entry
    return h


def rms(x):
    """Root mean square: the typical size of a result, counting gains and losses alike."""
    return float(np.sqrt((np.asarray(x) ** 2).mean()))


def risk_cut(unhedged, hedged, cost=0.0):
    """Percentage fall in the typical size of the Monday gap result. A cost hurts a long book and a short book
    alike, so averaged over both the typical result after costs is sqrt(mean(hedged^2 + cost^2))."""
    after = np.sqrt((np.asarray(hedged) ** 2 + np.asarray(cost) ** 2).mean())
    return round(100 * (1 - after / rms(unhedged)), 1)


def weekend_volume(w, coin):
    """Dollars traded on the perp per weekend (Friday's COMEX close to the reopen), in $m. Hourly volume only
    exists for about the last 5,000 hours, so this covers the most recent weekends."""
    dv = perp_dollar_volume(coin)
    recent = w[w.fri_close_time >= dv.index.min()]
    return pd.Series([dv.loc[r.fri_close_time:reopen - pd.Timedelta(hours=1)].sum() / 1e6 for reopen, r in recent.iterrows()], index=recent.index)


# --- 4. Weekdays: who moves first when both markets are open? ------------------------------------------

def weekday_lead_lag(metal, coin, bar="1h"):
    """Returns while both markets are open. Correlation of one market's return with the other's return one bar
    earlier. If COMEX leads, 'perp_follows_comex' is positive and 'comex_follows_perp' is near zero."""
    step = pd.Timedelta("1h") if bar == "1h" else pd.Timedelta(minutes=5)
    comex = data.comex_bars(data.METALS[metal][0], bar)["Close"]
    comex = comex[(comex.index.to_series().diff(-1) == -step).values]       # drop each session's last bar (settlement price)
    perp = data.perp_candles(coin, bar)["c"]
    both = pd.DataFrame({"comex": comex, "perp": perp}).dropna()
    r = np.log(both / both.shift(1))
    r = r[(both.index.to_series().diff() == step).values].dropna()          # consecutive bars only
    return {"bars": len(r), "days": int(r.index.normalize().nunique()), "same_bar": round(r.comex.corr(r.perp), 2),
            "perp_follows_comex": round(r.perp.corr(r.comex.shift(1)), 2),
            "comex_follows_perp": round(r.comex.corr(r.perp.shift(1)), 2)}
