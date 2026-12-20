"""Run every test and write results/results.json, results/weekends.csv and the two charts in results/.

    python3 data.py    # once, to download the raw data into data/
    python3 run.py
"""
import json
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import data
import weekend as wk

RESULTS = Path(__file__).parent / "results"
bp = lambda x: round(float(x) * 1e4, 1)
cut = lambda h, cost: wk.risk_cut(h.gap, h.hedged_gap, h[cost])     # risk cut after costs, for a table of hedged weekends


def hedge_summary(w, coin):
    """The always-on hedge, the shock-triggered hedge, the forecast band and the capacity, for one gold perp."""
    f = wk.walk_forward(w)
    h = wk.shock_hedge(w, coin)
    always = wk.shock_hedge(w, coin, trigger=-1)        # a trigger below zero fires in the first hour of every weekend
    fired, locked = h[h.hedged], h[h.index >= wk.LOCK]
    vol = wk.weekend_volume(w, coin)
    out = {
        "forecast_weekends": len(f), "locked_weekends": int((f.index >= wk.LOCK).sum()),
        "band": {"inside_pct": round(100 * f.inside.mean()), "locked_inside": f"{int(f.inside[f.index >= wk.LOCK].sum())} of {int((f.index >= wk.LOCK).sum())}",
                 "median_width_bp": bp((f.high - f.low).median())},
        "typical_gap_bp": bp(wk.rms(h.gap)),
        "hedged_every_weekend": {"risk_cut_pct_before_costs": wk.risk_cut(always.gap, always.hedged_gap),
                                 "gap_variance_removed_pct_before_costs": round(100 * (1 - (always.hedged_gap ** 2).mean() / (always.gap ** 2).mean())),
                                 "cost_bp_low_high": [bp(always.cost_low.mean()), bp(always.cost_high.mean())],
                                 "risk_cut_pct_low_high_cost": [cut(always, 'cost_low'), cut(always, 'cost_high')],
                                 "locked_risk_cut_pct_low_high_cost": [cut(always[always.index >= wk.LOCK], 'cost_low'), cut(always[always.index >= wk.LOCK], 'cost_high')]},
        "shock_hedge": {
            "trigger_bp": bp(wk.TRIGGER), "fired": f"{len(fired)} of {len(h)}", "avg_hours_held": round(fired.hours_held.mean(), 1),
            "avg_hedge_ratio": round(fired.ratio.mean(), 2), "cost_bp_low_high": [bp(fired.cost_low.mean()), bp(fired.cost_high.mean())],
            "risk_cut_pct_low_high_cost": [cut(h, 'cost_low'), cut(h, 'cost_high')],
            "risk_cut_pct_on_fired_weekends": [cut(fired, 'cost_low'), cut(fired, 'cost_high')],
            "locked": {"fired": f"{int(locked.hedged.sum())} of {len(locked)}",
                       "risk_cut_pct_low_high_cost": [cut(locked, 'cost_low'), cut(locked, 'cost_high')]},
            "other_triggers_not_chosen": {f"{int(t * 1e4)}bp": {"fired": int(x.hedged.sum()), "risk_cut_pct_low_cost": cut(x, "cost_low")}
                                          for t in (0.0025, 0.0075, 0.01) for x in [wk.shock_hedge(w, coin, t)]},
        },
        "capacity": {"weekends_with_hourly_volume": len(vol), "median_weekend_volume_musd": round(vol.median(), 1),
                     "smallest_weekend_volume_musd": round(vol.min(), 1),
                     "at_10pct_of_weekend_volume_musd": round(wk.PARTICIPATION * vol.median(), 1),
                     "median_volume_2h_after_trigger_musd": round(fired.volume_2h_musd.median(), 1) if fired.volume_2h_musd.notna().any() else None,
                     "at_10pct_of_2h_after_trigger_musd": round(wk.PARTICIPATION * fired.volume_2h_musd.median(), 2) if fired.volume_2h_musd.notna().any() else None},
    }
    return out


def chart(tables):
    """Four panels, one per metal: COMEX reopening gap against the perp's weekend move, with the fitted line."""
    fig, axes = plt.subplots(1, 4, figsize=(13, 3.6), sharex=True, sharey=True)
    for ax, (metal, (coin, w)) in zip(axes, tables.items()):
        x, y = w.perp_move * 100, w.gap * 100
        slope, intercept, r2, _ = wk.fit(x.values, y.values)
        ax.axhline(0, color="#dddddd", lw=0.8, zorder=0); ax.axvline(0, color="#dddddd", lw=0.8, zorder=0)
        ax.scatter(x, y, s=22, color="#257de0", edgecolor="white", linewidth=0.8, alpha=0.9)
        line = np.array([-4.5, 4.5])
        ax.plot(line, intercept + slope * line, color="#191919", lw=1.2)
        ax.set_title(f"{metal.capitalize()}: R² {r2:.2f}, slope {slope:.2f}, {len(w)} weekends", fontsize=10, loc="left", color="#191919")
        ax.set_xlim(-4.5, 4.5); ax.set_ylim(-4.5, 4.5)
        ax.set_xlabel(f"Weekend move on {coin} (%)", fontsize=9, color="#666666")
        ax.tick_params(labelsize=8, colors="#666666")
        for side in ("top", "right"):
            ax.spines[side].set_visible(False)
        for side in ("left", "bottom"):
            ax.spines[side].set_color("#cccccc")
    axes[0].set_ylabel("COMEX Sunday reopening gap (%)", fontsize=9, color="#666666")
    fig.suptitle("Does the weekend move on Hyperliquid show up in COMEX's Sunday reopening price?", fontsize=11, x=0.01, ha="left", color="#191919")
    fig.tight_layout()
    fig.savefig(RESULTS / "weekend_gaps.png", dpi=160)


def timing_chart(timing):
    """R-squared against hours before the reopen, one panel per metal."""
    fig, axes = plt.subplots(1, 4, figsize=(13, 3.2), sharey=True)
    for ax, (metal, t) in zip(axes, timing.items()):
        hours = [int(h) for h in t["r2_by_hours_before_reopen"]]
        r2 = list(t["r2_by_hours_before_reopen"].values())
        ax.plot(range(len(hours)), r2, color="#257de0", lw=2, marker="o", markersize=5, markeredgecolor="white")
        ax.annotate(f"{r2[-1]:.2f}", (len(hours) - 1, r2[-1]), textcoords="offset points", xytext=(-4, 7), ha="right", fontsize=9, color="#191919")
        ax.annotate(f"{r2[-2]:.2f}", (len(hours) - 2, r2[-2]), textcoords="offset points", xytext=(-4, 7), ha="right", fontsize=9, color="#191919")
        ax.set_xticks(range(len(hours)), [str(h) for h in hours])
        ax.set_ylim(0, 0.85)
        ax.set_title(f"{metal.capitalize()} ({t['weekends']} weekends)", fontsize=10, loc="left", color="#191919")
        ax.set_xlabel("Hours before COMEX reopens", fontsize=9, color="#666666")
        ax.tick_params(labelsize=8, colors="#666666")
        ax.grid(axis="y", color="#eeeeee", lw=0.8)
        for side in ("top", "right"):
            ax.spines[side].set_visible(False)
        for side in ("left", "bottom"):
            ax.spines[side].set_color("#cccccc")
    axes[0].set_ylabel("Share of the gap explained (R²)", fontsize=9, color="#666666")
    fig.suptitle("How early does the perp know? Most of the answer arrives in the final hour", fontsize=11, x=0.01, ha="left", color="#191919")
    fig.tight_layout()
    fig.savefig(RESULTS / "timing.png", dpi=160)


CME_24_7 = {"gold": "2026-07-24", "silver": "2026-09-11"}   # CME's own small contracts began weekend trading (see README)

if __name__ == "__main__":
    RESULTS.mkdir(exist_ok=True)
    out = {"data_to": None, "locked_from": f"{wk.LOCK:%Y-%m-%d}", "discovery": {}, "timing": {}, "before_and_after_cme_24_7": {},
           "weekdays": {}, "gold_hedge": {}}
    tables = {}
    for metal, (ticker, coins) in data.METALS.items():
        for coin in coins:
            w = wk.weekend_table(metal, coin)
            d = wk.discovery(w)
            half = len(w) // 2
            d["r2_first_half"], d["r2_second_half"] = round(wk.fit(w.perp_move[:half].values, w.gap[:half].values)[2], 2), round(wk.fit(w.perp_move[half:].values, w.gap[half:].values)[2], 2)
            d["median_weekend_volume_musd"] = round(wk.weekend_volume(w, coin).median(), 1)
            d["weekends_using_2h_or_4h_perp_bars"] = int((w.fri_close_time < data.perp_candles(coin, "1h").index.min() + pd.Timedelta(hours=2)).sum())
            out["discovery"][f"{metal} ({coin})"] = d
            out["data_to"] = f"{w.index.max():%Y-%m-%d}"
            if coin.startswith("xyz:"):
                tables[metal] = (coin, w)
                # Timing needs hourly perp bars, which only exist for about the last 5,000 hours.
                hourly = w[w.fri_close_time >= data.perp_candles(coin, "1h").index.min() + pd.Timedelta(hours=2)]
                volume = wk.perp_dollar_volume(coin)
                out["timing"][metal] = {"weekends": len(hourly), "r2_by_hours_before_reopen": wk.timing(hourly, coin, (24, 12, 6, 3, 2, 1, 0)),
                                        "median_volume_final_hour_musd": round(float(np.median([volume.get(t - pd.Timedelta(hours=1), 0) for t in hourly.index])) / 1e6, 2)}
                if metal in CME_24_7:
                    for label, part in (("before", w[w.index < CME_24_7[metal]]), ("after", w[w.index >= CME_24_7[metal]])):
                        out["before_and_after_cme_24_7"][f"{metal} {label} {CME_24_7[metal]}"] = {
                            "weekends": len(part), "r2": round(wk.fit(part.perp_move.values, part.gap.values)[2], 2), "gap_sd_bp": round(part.gap.std() * 1e4)}
                out["weekdays"][metal] = {"hourly": wk.weekday_lead_lag(metal, coin, "1h"), "five_minute": wk.weekday_lead_lag(metal, coin, "5m")}
            if metal == "gold":
                out["gold_hedge"][coin] = hedge_summary(w, coin)
    chart(tables)
    timing_chart(out["timing"])
    # One row per weekend and metal: the two percentage moves behind the charts (derived figures, not raw prices).
    pd.concat([w[["perp_move", "gap"]].mul(100).round(3).assign(metal=metal) for metal, (_, w) in tables.items()]).to_csv(RESULTS / "weekends.csv")
    (RESULTS / "results.json").write_text(json.dumps(out, indent=1, default=float))
    print(json.dumps(out, indent=1, default=float))
