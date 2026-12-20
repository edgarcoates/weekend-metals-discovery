"""Download the raw data. Everything is public and needs no keys.

Files go to data/ (gitignored, never committed). Run:  python3 data.py
- Hyperliquid perps trade 24 hours a day, 7 days a week. Candles and funding come from api.hyperliquid.xyz.
  PAXG is a perp on tokenised gold (from March 2025). The xyz: perps are trade[XYZ] contracts (from late 2025).
- COMEX futures: Yahoo bars for the front month (about two years of hourly bars, 60 days of 5-minute bars).
"""
import json, time, urllib.error, urllib.request
from pathlib import Path
import pandas as pd

DATA = Path(__file__).parent / "data"
HL = "https://api.hyperliquid.xyz/info"

# metal -> (COMEX front-month ticker on Yahoo, Hyperliquid perps to test)
METALS = {
    "gold":     ("GC=F", ["PAXG", "xyz:GOLD"]),
    "silver":   ("SI=F", ["xyz:SILVER"]),
    "platinum": ("PL=F", ["xyz:PLATINUM"]),
    "copper":   ("HG=F", ["xyz:COPPER"]),
}


def _post(body, tries=6):
    """One request to Hyperliquid's public API. Waits and retries if we are asked to slow down (HTTP 429)."""
    req = urllib.request.Request(HL, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
    for i in range(tries):
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.loads(r.read())
        except urllib.error.HTTPError as e:
            if e.code != 429 or i == tries - 1:
                raise
            time.sleep(5 * (i + 1))


def _file(kind, name):
    return DATA / f"{kind}_{name.replace(':', '_').replace('=', '')}.csv"


def perp_candles(coin, interval, refresh=False):
    """Candles for one perp: open, high, low, close, volume (in units of metal). Index = bar START time, UTC.
    The API returns at most 5,000 bars per call and keeps about 5,000 per interval, so we page forward."""
    path = _file(f"perp_{interval}", coin)
    if path.exists() and not refresh:
        return pd.read_csv(path, index_col=0, parse_dates=True)
    t0 = int(pd.Timestamp("2025-03-01", tz="UTC").timestamp() * 1000)
    end = int(pd.Timestamp.now(tz="UTC").timestamp() * 1000)
    rows = []
    while t0 < end:
        c = _post({"type": "candleSnapshot", "req": {"coin": coin, "interval": interval, "startTime": t0, "endTime": end}})
        if not c:
            break
        rows += c
        t0 = c[-1]["t"] + 1
        if len(c) < 10:
            break
        time.sleep(0.5)
    df = pd.DataFrame(rows).drop_duplicates("t")
    df.index = pd.to_datetime(df["t"], unit="ms", utc=True).dt.tz_localize(None)
    df = df[["o", "h", "l", "c", "v"]].astype(float)
    df.to_csv(path)
    return df


def perp_funding(coin, refresh=False):
    """Hourly funding rate. Positive = longs pay shorts."""
    path = _file("funding", coin)
    if path.exists() and not refresh:
        return pd.read_csv(path, index_col=0, parse_dates=True)["fundingRate"]
    t0 = int(pd.Timestamp("2025-03-01", tz="UTC").timestamp() * 1000)
    rows = []
    while True:
        f = _post({"type": "fundingHistory", "coin": coin, "startTime": t0})
        if not f:
            break
        rows += f
        if len(f) < 500:
            break
        t0 = f[-1]["time"] + 1
        time.sleep(0.5)
    df = pd.DataFrame(rows).drop_duplicates("time")
    df.index = pd.to_datetime(df["time"], unit="ms", utc=True).dt.tz_localize(None)
    df = df[["fundingRate"]].astype(float)
    df.to_csv(path)
    return df["fundingRate"]


def comex_bars(ticker, interval="1h", refresh=False):
    """Yahoo bars for a COMEX front-month future. Index = bar START time, UTC.
    Yahoo keeps about two years of hourly bars and 60 days of 5-minute bars."""
    path = _file(f"comex_{interval}", ticker)
    if path.exists() and not refresh:
        return pd.read_csv(path, index_col=0, parse_dates=True)
    import yfinance as yf
    period = "730d" if interval == "1h" else "59d"
    df = yf.download(ticker, period=period, interval=interval, auto_adjust=False, progress=False)
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)
    if df.empty:
        raise RuntimeError(f"Yahoo returned no {interval} data for {ticker}")
    df.index = pd.to_datetime(df.index, utc=True).tz_localize(None)
    df = df[["Open", "High", "Low", "Close", "Volume"]]
    df.to_csv(path)
    return df


if __name__ == "__main__":
    DATA.mkdir(exist_ok=True)
    for metal, (ticker, coins) in METALS.items():
        for interval in ("1h", "5m"):
            print(metal, ticker, interval, len(comex_bars(ticker, interval, refresh=True)), "COMEX bars")
        for coin in coins:
            for interval in ("5m", "1h", "2h", "4h"):
                c = perp_candles(coin, interval, refresh=True)
                print(f"  {coin} {interval}: {len(c)} bars from {c.index.min():%Y-%m-%d}")
            print(f"  {coin} funding: {len(perp_funding(coin, refresh=True))} hours")
