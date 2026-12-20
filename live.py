"""A live Sunday-night forecast: where should COMEX reopen, given where the perp is trading now?

    python3 live.py          # before the reopen: add a forecast for each metal to results/live_forecasts.csv
    python3 live.py check    # after the reopen: compare the latest forecasts with COMEX's first price

The line and the 80% band are fitted on the past weekends in data/ (the same table as run.py).
Only this weekend's prices are downloaded fresh. One weekend is a demonstration, not a test.
"""
import sys
from pathlib import Path
import numpy as np
import pandas as pd
import data
import weekend as wk

LOG = Path(__file__).parent / "results" / "live_forecasts.csv"


def this_weekend(metal, coin):
    """Fresh prices for the current weekend: COMEX at 16:00 on Friday, the perp at 16:00 and 17:00, the perp now,
    and COMEX's first price after the reopen if it has reopened yet."""
    import yfinance as yf
    comex = yf.download(data.METALS[metal][0], period="5d", interval="1h", auto_adjust=False, progress=False)
    comex.columns = comex.columns.get_level_values(0)
    comex.index = pd.to_datetime(comex.index, utc=True).tz_localize(None)
    local = comex.index.tz_localize("UTC").tz_convert(wk.NY)
    last_friday_bar = [i for i in range(1, len(comex)) if local[i].dayofweek == 4 and local[i].hour == 16 and local[i - 1].hour == 15][-1]
    four_pm, five_pm = comex.index[last_friday_bar], comex.index[last_friday_bar] + pd.Timedelta(hours=1)
    since = int((four_pm - pd.Timedelta(hours=2)).tz_localize("UTC").timestamp() * 1000)

    def perp_bars(interval):
        bars = data._post({"type": "candleSnapshot", "req": {"coin": coin, "interval": interval, "startTime": since,
                                                             "endTime": int(pd.Timestamp.now(tz="UTC").timestamp() * 1000)}})
        minutes = 60 if interval == "1h" else 5
        return pd.Series([float(b["c"]) for b in bars],
                         index=[pd.Timestamp(b["t"], unit="ms") + pd.Timedelta(minutes=minutes) for b in bars])   # stamped at bar END

    hourly, recent = perp_bars("1h"), perp_bars("5m")
    recent = recent[recent.index <= pd.Timestamp.now(tz="UTC").tz_localize(None)]         # finished bars only
    after = comex.iloc[last_friday_bar + 1:]
    return {"comex_4pm": float(comex["Close"].iloc[last_friday_bar - 1]), "perp_4pm": hourly.loc[:four_pm].iloc[-1],
            "perp_fri": hourly.loc[:five_pm].iloc[-1], "perp_now": recent.iloc[-1], "perp_time": recent.index[-1],
            "reopen_time": after.index[0] if len(after) else None, "comex_reopen": float(after["Open"].iloc[0]) if len(after) else None}


def forecast(metal, coin):
    w = wk.weekend_table(metal, coin)
    slope, intercept, r2, _ = wk.fit(w.perp_move.values, w.gap.values)
    errors = w.gap - (intercept + slope * w.perp_move)
    now = this_weekend(metal, coin)
    comex_fri = now["comex_4pm"] * now["perp_fri"] / now["perp_4pm"]       # COMEX at 17:00, estimated as in weekend.py
    perp_move = np.log(now["perp_now"] / now["perp_fri"])
    expected_gap = intercept + slope * perp_move
    price = lambda gap: round(comex_fri * np.exp(gap), 4 if comex_fri < 100 else 1)
    return {"made_utc": f"{pd.Timestamp.now(tz='UTC'):%Y-%m-%d %H:%M}", "metal": metal, "perp": coin, "perp_price_time_utc": f"{now['perp_time']:%Y-%m-%d %H:%M}",
            "past_weekends": len(w), "r2": round(r2, 2), "slope": round(slope, 2), "comex_friday_5pm_est": price(0),
            "perp_move_pct": round(100 * perp_move, 2), "expected_gap_pct": round(100 * expected_gap, 2),
            "expected_reopen": price(expected_gap), "band_low": price(expected_gap + errors.quantile(0.10)),
            "band_high": price(expected_gap + errors.quantile(0.90))}, now


if __name__ == "__main__":
    coins = {metal: perps[-1] for metal, (_, perps) in data.METALS.items()}       # the xyz perp for each metal
    if sys.argv[1:] == ["check"]:
        log = pd.read_csv(LOG)
        for metal, coin in coins.items():
            now = this_weekend(metal, coin)
            if now["comex_reopen"] is None:
                print(metal, "COMEX has not reopened in Yahoo's data yet")
                continue
            for _, f in log[log.metal == metal].iterrows():
                miss = 1e4 * np.log(now["comex_reopen"] / f.expected_reopen)
                naive = 1e4 * np.log(now["comex_reopen"] / f.comex_friday_5pm_est)
                print(f"{metal:9s} forecast made {f.made_utc}: expected {f.expected_reopen} (band {f.band_low} to {f.band_high}); "
                      f"COMEX reopened at {now['comex_reopen']:.4g} at {now['reopen_time']:%H:%M} UTC. Miss {miss:+.0f} bp "
                      f"(assuming no gap would have missed by {naive:+.0f} bp). Inside band: {f.band_low <= now['comex_reopen'] <= f.band_high}")
    else:
        rows = [forecast(metal, coin)[0] for metal, coin in coins.items()]
        out = pd.DataFrame(rows)
        out.to_csv(LOG, mode="a", header=not LOG.exists(), index=False)
        print(out.to_string(index=False))
