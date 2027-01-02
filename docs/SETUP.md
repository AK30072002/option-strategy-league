# The setup: few best trades

Designed by the owner on 2 January 2027 and added to the test the same evening: fewer trades, only when everything fits, entry, stop and target fixed before the buy, more lots when it is clear, and a stop that climbs with the price. Paper money, like everything here.

## The rules

1. **A map of support and resistance.** Turning points of the day candles of three years, then of the 4-hour candles of 90 days and the 1-hour candles of 30 days. Turning points that lie closer together than a third of a usual day are one level. A level counts if at least one day candle turned there, and three candles altogether. It is drawn anew every day, from finished days only: [levels.md](../../../blob/results/levels.md).
2. **The entry.** A 5-minute candle closes beyond such a level for the first time that day, and
   - the market is outside its usual range for this time of the day, in the same direction,
   - so is the market that leads it (NIFTY for stocks and indices, Bitcoin for Ethereum),
   - the headlines do not say the opposite,
   - the next level is at least 1.5 stops away,
   - the costs are at most a fifth (indices) or a tenth (all others) of the stop.
3. **Stop and target, fixed before the buy.** The stop lies behind the level, 1.5 to 5 usual candles away. The target is just before the next level, at most six stops away.
4. **How many lots.** Planned loss ₹2,500. ₹5,000, so about twice as many lots, if the candle is larger than usual, the market usually still goes further than the stop at this time of the day (with India VIX), and at least two of these agree: volume, buyers and sellers in a hurry, new positions, waiting orders, the other markets.
5. **The climbing stop.** Once the option is ahead by one and a half planned losses, its stop goes to the buying price plus ₹2 (more if the charges need it). From there it goes up by ₹2 whenever the price has gone up by ₹2. It never goes down. For options below ₹100, and for crypto, a step is 2% of the price.
6. **At most two trades a day in each account, one at a time.** Everything in India is closed the same day.
7. **One trade may stay overnight:** NIFTY calls, bought between 3:10 and 3:18 PM if NIFTY is above its usual range, close to the high of the day, above its average price and without bad news. Sold at 9:20 AM of the next trading day.

## The accounts

₹50,000 each: NIFTY and indices; stocks; commodities; crypto; over the night. Each of the first four has a twin that buys exactly the same but keeps the first stop until the end. So the test itself shows whether the climbing stop helps.

The accounts are kept apart from everything older. No model learns from them, no strategy is changed by them, and they are not offered to the private order program.

## What old prices say

NIFTY 2011 to February 2023, minute by minute, with this very program. Option prices come from the usual formula and include spread and charges. Gains and losses in units of the planned loss:

| Account | Trades | Won | Average | Paper money | Deepest fall |
|---|---:|---:|---:|---:|---:|
| few best trades, stop climbs | 934 | 44% | +0.17 (±0.11) | +₹4,11,479 | ₹51,248 |
| the same trades, stop stays | 934 | 37% | +0.26 (±0.13) | +₹6,01,167 | ₹57,777 |
| over the night | 329 | 40% | −0.07 (±0.08) | −₹46,746 | ₹71,157 |

About six trades a month; 55% of the months were ahead.

**These numbers are too good.** The formula lets an option lose its time value evenly over day and night. Real premiums since November lost nearly all of it while the market was open. In the candle study behind these rules that took away about 0.15 to 0.18 from each average, so little or nothing may be left of the +0.17. Only real premiums can tell, and this test uses them.

Other markets, in the candle study, after costs (even time value / lost only while the market is open):

| Market | Average | Verdict |
|---|---|---|
| NIFTY 2023 to 2026, not used for building | +0.17 / +0.05, 288 trades | small plus |
| Bank NIFTY 2023 to 2026 | +0.03 / −0.01, 184 trades | nothing |
| 45 stocks 2018 to 2023 | −0.07 / −0.12 | the prices moved the right way (+0.10 to +0.20 stops), the options cost more than that |
| 30 stocks 2023 to 2026 | −0.12 / −0.17 | loss |
| Bitcoin, Ethereum | −0.23, −0.22 | loss, because of spread and fees |
| gold, silver, crude oil, natural gas | too few days of data | unknown |

What else came out:

- **A level alone is worth nothing.** Real levels were not broken more often or more clearly than invented ones. What matters is that the market has left its usual range.
- **A stop that climbs too early spoils it.** From a gain of half or one planned loss on, the result was zero or worse. A stop only ₹2 behind the price is hit within about two minutes in half of all cases. So it begins at one and a half.
- **More lots did not change the average.** Trades with twice as many lots did as well as the others (+0.17 both). They make gains and losses larger.
- **The win rate is about 40 to 45%, not 90%.** The plan lives from winners that are larger than the losers.
