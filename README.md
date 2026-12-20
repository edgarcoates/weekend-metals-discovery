# Weekend metals price discovery on Hyperliquid

*Edgar Coates, December 2026. Data to the weekend of 13 December 2026.*

COMEX metals futures shut on Friday at 17:00 New York time and reopen on Sunday at 18:00. Perpetual futures ("perps") on Hyperliquid trade through the weekend. Two questions:

1. Does the perp's weekend move show where COMEX will reopen?
2. If it does, can a book that is holding metal use the perp to hedge the gap before COMEX reopens?

**Answer.** Yes to the first for gold and silver, partly for platinum, barely for copper. Mostly no to the second: a hedge put on after a shock removes very little risk once costs are counted, and the market is only deep enough for a few million dollars of gold.

This extends [AK20061's Hyperliquid weekend hedging study](https://github.com/AK20061/Hyperliquid-weekend-hedging), which asked the same question for oil, gold, silver and platinum on about 24 weekends each. I read their write-up and used their walk-forward idea; none of their code is copied. What is new: about 40 weekends per metal (75 for gold), copper, hedge costs, a shock-triggered hedge, a capacity estimate and a weekday comparison.

## Method

For each weekend, `weekend.py` measures two numbers: the perp's move from Friday 17:00 to just before COMEX reopens, and COMEX's gap over the same hours. Everything else is built on that one table.

- **Discovery.** A straight-line fit of the gap on the perp move. R² is the share of the gap the perp explains.
- **Sunday-night estimate.** For each weekend, fit the line on earlier weekends only and forecast this one. The 80% band adds the 10th and 90th percentiles of earlier forecast errors.
- **Hedge.** Sell (or buy) the perp against the metal held, sized by the slope fitted on earlier weekends, and close it when COMEX reopens. Two versions: every weekend from Friday's close, and only once the perp has moved 0.5% (the "shock" rule, fixed before I looked at any hedge result). Risk is the typical size of the Monday gap result (root mean square).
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

**2. On weekdays the perp simply tracks COMEX.** On hourly bars the two move together (correlation 0.97 to 1.00 across the four metals over 168 days) and neither predicts the other's next hour. On 5-minute bars, which only cover 14 days, the perp lags COMEX slightly in gold (0.07), copper (0.09) and platinum (0.14), and not in silver. The weekend is the only time the perp is the place where the price is made.

**3. The Sunday-night band is too narrow.** For gold (xyz:GOLD) the 80% band is about 104 bp wide and held the reopening gap on 77% of 22 forecast weekends, and on 8 of the 11 locked ones. With PAXG: 71% of 55, and 8 of 11.

**4. The hedge mostly does not pay.** Gold, after fees, funding and slippage (low to high cost):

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

**5. Capacity is small.** xyz:GOLD trades a median $25.1m over a weekend ($7.9m on the quietest). At 10% of volume that is about $2.5m of gold over a whole weekend, and about $0.5m in the two hours after a shock. One COMEX gold contract is 100 ounces, about $0.37m at these prices.

## Limits

- **Yahoo's COMEX data.** The close of each session's last bar is the official settlement price (fixed at 13:29 to 13:30 New York time for gold), not the last trade at 17:00. So I take COMEX at 16:00 on Friday and subtract the perp's move from 16:00 to 17:00, when both markets were open. Measuring both markets from 16:00 instead gives a higher R² for gold (0.67) and silver (0.62). Yahoo's hourly history also changes slightly between downloads: two downloads an hour apart moved gold's R² by 0.03. Treat the figures as "about".
- **Small samples.** About 40 weekends per metal, 22 forecast weekends for the xyz:GOLD hedge, 11 locked. A few big weekends matter.
- **Coarse early data.** Hyperliquid keeps about 5,000 bars per bar size, so older weekends use 2-hour or 4-hour perp bars and the last perp price can be up to three hours old. This affects 51 of PAXG's 75 weekends.
- **Costs are assumptions.** Taker fees of 4.5 bp a side for PAXG (Hyperliquid's base tier) and 9 bp for xyz:GOLD (my reading of the fee rules for builder-deployed perps: check before relying on it). Slippage of 2 to 10 bp a side is a stated range, not a measurement. Funding is the actual hourly rate, always counted as a cost.
- **Capacity is a rule of thumb** (10% of traded volume), not an order-book measurement.
- **Not counted:** margin on Hyperliquid, the risk of the venue itself, and the basis between the perp and the COMEX contract month.
- Front-month futures from Yahoo, so a contract roll over a weekend would show up as a gap.

## Parking list (not built)

- Order-book depth snapshots at weekends, for a measured slippage figure.
- Exchange-grade COMEX prints for the 17:00 close and the Sunday open.
- Oil, where the earlier study found the hedge works.
- Finer weekday lead-lag (information-share methods) on longer intraday history.

## Run it

```bash
pip install -r requirements.txt
python3 data.py    # downloads into data/ (not committed)
python3 run.py     # writes results/results.json and results/weekend_gaps.png
```

`data.py` downloads, `weekend.py` is the engine, `run.py` produces every number above. Raw data is public (Hyperliquid's API, Yahoo Finance) and is not stored in this repository.

Written with Claude Code. I set the question and the rules: fix the method before looking at the results, and report what did not work.
