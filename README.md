# Weekend metals price discovery on Hyperliquid

*Edgar Coates, December 2026. Data to the weekend of 13 December 2026.*

COMEX's main metals futures shut on Friday at 17:00 New York time and reopen on Sunday at 18:00. Perpetual futures ("perps") on Hyperliquid trade through the weekend. Two questions:

1. Does the perp's weekend move show where COMEX will reopen?
2. If it does, can a book that is holding metal use the perp to hedge the gap before COMEX reopens?

**Answer.** Yes to the first for gold and silver, partly for platinum, barely for copper. But most of what the perp knows arrives in the final hour before the reopen. Mostly no to the second: a hedge put on after a shock removes very little risk once costs are counted, and the market is only deep enough for a few million dollars of gold.

**Hyperliquid is no longer the only weekend market.** CME's 1-Ounce Gold futures have traded 24/7 since 24 July 2026, and CME announced the same for 100-Ounce Silver futures from 11 September 2026. The gap studied here is on the main contracts (100 oz gold, 5,000 oz silver, and platinum and copper), which still shut. A desk wanting to hedge at the weekend would look at CME's own small contracts first. I have not compared them with the perps: see the parking list.

This extends [AK20061's Hyperliquid weekend hedging study](https://github.com/AK20061/Hyperliquid-weekend-hedging), which asked the same question for oil, gold, silver and platinum on about 24 weekends each. I read their write-up and used their walk-forward idea; none of their code is copied. What is new: about 40 weekends per metal (75 for gold), copper, hedge costs, a shock-triggered hedge, a capacity estimate and a weekday comparison.

## Method

For each weekend, `weekend.py` measures two numbers: the perp's move from Friday 17:00 to just before COMEX reopens, and COMEX's gap over the same hours. Everything else is built on that one table.

- **Discovery.** A straight-line fit of the gap on the perp move. R² is the share of the gap the perp explains.
- **Sunday-night estimate.** For each weekend, fit the line on earlier weekends only and forecast this one. The 80% band adds the 10th and 90th percentiles of earlier forecast errors.
- **Hedge.** Sell (or buy) the perp against the metal held, sized by the slope fitted on earlier weekends, and close it when COMEX reopens. Two versions: every weekend from Friday's close, and only once the perp has moved 0.5% (the "shock" rule, fixed before I looked at any hedge result). Risk is the typical size of the Monday gap result (root mean square).
- **Timing.** Repeat the fit using only the perp's move up to 24, 12, 6, 3, 2 and 1 hours before the reopen.
- **Weekdays.** Correlation of each market's return with the other's return one bar earlier, while both are open.

Weekends from 21 September 2026 are "locked": I report them separately as a check. They are not a clean test, because an earlier version of the gold regression had already been run on them.

## Results

![Weekend perp move against COMEX's Sunday reopening gap](results/weekend_gaps.png)

**1. The weekend price is informative for gold and silver.**

| Metal (perp) | Weekends | R² | Slope | t | R² without the two biggest weekends | Median weekend volume |
|---|---:|---:|---:|---:|---:|---:|
| Gold (xyz:GOLD) | 42 | 0.62 | 0.73 | 8.1 | 0.58 | $25.1m |
| Gold (PAXG, from March 2025) | 75 | 0.46 | 0.60 | 7.9 | 0.43 | $1.8m |
| Silver (xyz:SILVER) | 43 | 0.47 | 0.68 | 6.0 | 0.51 | $24.6m |
| Platinum (xyz:PLATINUM) | 38 | 0.29 | 0.86 | 3.9 | 0.30 | $0.6m |
| Copper (xyz:COPPER) | 40 | 0.11 | 0.25 | 2.2 | 0.20 | $2.5m |

The slopes are below 1: COMEX reopens with about 70% of the gold perp's weekend move, so the perp overshoots. Gold matches the earlier study (their R² was 0.62). Silver does not: they found nothing on about 24 weekends, and on 43 it is clear and the same in both halves of the sample. Platinum's result comes from the first half of its sample (R² 0.39, then 0.08).

**2. Most of it arrives in the final hour.**

![Share of the gap explained, by hours before the reopen](results/timing.png)

| Share of the gap explained (R²) | 24 hours before | 12 | 6 | 3 | 1 | At the reopen |
|---|---:|---:|---:|---:|---:|---:|
| Gold (24 weekends) | 0.11 | 0.28 | 0.20 | 0.25 | 0.27 | 0.75 |
| Silver (25) | 0.02 | 0.08 | 0.13 | 0.21 | 0.28 | 0.54 |
| Platinum (24) | 0.00 | 0.03 | 0.05 | 0.03 | 0.03 | 0.14 |
| Copper (25) | 0.15 | 0.17 | 0.15 | 0.15 | 0.24 | 0.46 |

This uses only the weekends with hourly perp bars (from late May 2026), so the figures differ from the table above. An hour before the reopen the gold perp explains about a quarter of the gap; at the reopen, three quarters. The final hour is when other markets wake up: CME runs a pre-open with an indicative opening price, and (to be checked) currency and spot gold dealing restart on Sunday afternoon New York time. So I cannot tell from this data whether the perp is discovering the price in that hour or reading it from elsewhere. Either way, a hedger has about an hour to act, in a market that trades a median $0.85m of gold in that hour.

It also explains the hedge result below: a hedge put on earlier in the weekend is sized on a signal that explains a quarter of the gap.

Gold's R² was 0.68 on the 24 weekends before CME's 1-ounce contract went 24/7 and 0.50 on the 18 since. The weekends since have also been much quieter (gap standard deviation 37 bp against 81 bp), so this is not evidence that CME's launch changed anything.

**3. On weekdays the perp simply tracks COMEX.** On hourly bars the two move together (correlation 0.97 to 1.00 across the four metals over 168 days) and neither predicts the other's next hour. On 5-minute bars, which only cover 14 days, the perp lags COMEX slightly in gold (0.07), copper (0.09) and platinum (0.14), and not in silver. So anything the perp adds, it adds at the weekend.

**4. The Sunday-night band is too narrow.** For gold (xyz:GOLD) the 80% band is about 104 bp wide and held the reopening gap on 77% of 22 forecast weekends, and on 8 of the 11 locked ones. With PAXG: 71% of 55, and 8 of 11.

**5. The hedge mostly does not pay.** Gold, after fees, funding and slippage (low to high cost):

| | xyz:GOLD (22 weekends) | PAXG (55 weekends) |
|---|---:|---:|
| Typical Monday gap, unhedged | 59 bp | 59 bp |
| Hedge every weekend: risk cut before costs | 37% | 22% |
| Hedge every weekend: risk cut after costs | 18% to 29% | 16% to 20% |
| The same on the 11 locked weekends | −45% to −20% | −37% to −22% |
| Shock hedge (0.5% trigger): weekends it fired | 6 | 21 |
| Shock hedge: risk cut after costs | 1% to 3% | 6% to 7% |
| The same on the 11 locked weekends (fired on 4) | 4% to 18% | 8% to 15% |
| Cost per hedged weekend | 19 to 31 bp | 9 to 17 bp |

- By the time the perp has moved 0.5%, most of the gap has already happened. What is left to hedge is small, and a round trip costs 9 to 31 bp against a typical gap of 59 bp.
- Hedging every weekend removed 39% to 60% of the gap's variance before costs, against 17% in the earlier study's shorter sample. But in the quiet weekends of autumn 2026 the costs were larger than the risk removed, so the hedged book did worse than the unhedged one.
- The answer depends on the trigger. A 0.25% trigger gave a 17% to 24% cut; 0.75% and 1% gave between −5% and 6%. I fixed 0.5% in advance and report the others for honesty, not as a better rule.

**6. Capacity is small.** xyz:GOLD trades a median $25.1m over a weekend ($7.9m on the quietest). At 10% of volume that is about $2.5m of gold over a whole weekend, and about $0.5m in the two hours after a shock. One COMEX gold contract is 100 ounces, about $0.37m at these prices.

## A live check

`live.py` turns the fit into a Sunday-night forecast: where each metal should reopen, with the 80% band, from the perp's price at that moment. Forecasts are appended to `results/live_forecasts.csv` and committed before the reopen, so the timestamps can be checked against the commit history. `python3 live.py check` compares them with COMEX's first price afterwards. First run: Sunday 20 December 2026. One weekend is a demonstration, not a test.

**Result of the first run.** It was a quiet weekend on the perps and the forecast did not help. Three forecasts were committed before the reopen, at 17:54, 22:00 and 22:51 UTC (see the commit history). The gold perp was flat all weekend, so each forecast said "no real gap": about $3,672, with a band of roughly $3,655 to $3,692. COMEX reopened at $3,683.

| Metal | Final forecast (22:51) | COMEX reopened | Forecast missed by | Assuming no gap missed by | Inside the 80% band |
|---|---:|---:|---:|---:|---|
| Gold | 3,671.3 | 3,683 | 31 bp | 23 bp | Yes |
| Silver | 43.01 | 43.48 | 108 bp | 87 bp | No |
| Platinum | 1,321.5 | 1,332 | 77 bp | 87 bp | Yes |
| Copper | 5.464 | 5.48 | 29 bp | 22 bp | Yes |

All four metals reopened higher than the perps implied. The forecast was slightly worse than assuming no gap for gold, silver and copper, and slightly better for platinum. The full output is in `results/live_check_2026-12-20.txt`. This is one weekend, and it fits the timing result above: whatever moved the reopening price was not in the perp ten minutes earlier.

## Limits

- **Yahoo's COMEX data.** The close of each session's last bar is the official settlement price (fixed at 13:29 to 13:30 New York time for gold), not the last trade at 17:00. So I take COMEX at 16:00 on Friday and subtract the perp's move from 16:00 to 17:00, when both markets were open. Measuring both markets from 16:00 instead gives a higher R² for gold (0.67) and silver (0.62). Yahoo's hourly history also changes slightly between downloads: two downloads an hour apart moved gold's R² by 0.03. Treat the figures as "about".
- **Small samples.** About 40 weekends per metal, 22 forecast weekends for the xyz:GOLD hedge, 11 locked. A few big weekends matter.
- **Coarse early data.** Hyperliquid keeps about 5,000 bars per bar size, so older weekends use 2-hour or 4-hour perp bars and the last perp price can be up to three hours old. This affects 51 of PAXG's 75 weekends.
- **Costs are assumptions.** Taker fees of 4.5 bp a side for PAXG (Hyperliquid's base tier) and 9 bp for xyz:GOLD (my reading of the fee rules for builder-deployed perps: check before relying on it). Slippage of 2 to 10 bp a side is a stated range, not a measurement. Funding is the actual hourly rate, always counted as a cost.
- **Capacity is a rule of thumb** (10% of traded volume), not an order-book measurement.
- **Not counted:** margin on Hyperliquid, the risk of the venue itself, and the basis between the perp and the COMEX contract month.
- Front-month futures from Yahoo, so a contract roll over a weekend would show up as a gap.

## Parking list (not built)

- CME's own weekend contracts (1-Ounce Gold, 100-Ounce Silver): does the perp or CME's contract call the reopen better, and which is cheaper to hedge on? I tried this with Yahoo's hourly series for the 1-ounce contract and dropped it. On about half the weekends that series sat tens of basis points away from the main contract for hours after both were open again, which two contracts for the same month on the same exchange cannot do. It looks like a contract-month mismatch in Yahoo's continuous series. The comparison needs CME's own data by contract month.
- Order-book depth snapshots at weekends, for a measured slippage figure.
- Exchange-grade COMEX prints for the 17:00 close and the Sunday open.
- Oil, where the earlier study found the hedge works.
- Finer weekday lead-lag (information-share methods) on longer intraday history.

## Run it

```bash
pip install -r requirements.txt
python3 data.py    # downloads into data/ (not committed)
python3 run.py     # writes results/results.json, results/weekends.csv and the two charts
python3 live.py    # on a Sunday before the reopen: logs a forecast for each metal
```

`data.py` downloads, `weekend.py` is the engine, `run.py` produces every number above, `live.py` is the Sunday-night forecast. Raw data is public (Hyperliquid's API, Yahoo Finance) and is not stored in this repository.

Written with Claude Code. I set the question and the rules: fix the method before looking at the results, and report what did not work.
