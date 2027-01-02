# The setup: few best trades

Designed by the owner on 2 January 2027 and added to the test the same evening: fewer trades, only when everything fits, entry, stop and target fixed before the buy, more lots when it is clear, and a stop that climbs with the price. Paper money, like everything here.

## The rules

1. **A map of support and resistance.** Turning points of the day candles of three years, then of the 4-hour candles of 90 days and the 1-hour candles of 30 days. Turning points that lie closer together than a third of a usual day are one level. A level counts if at least one day candle turned there, and three candles altogether. It is drawn anew every day, from finished days only: [levels.md](../../../blob/results/levels.md).
2. **The entry: a 15-minute candle closes beyond such a level** for the first time that day (crypto: a 30-minute candle). The first 15 minutes of the day are left out. At that moment
   - the market is outside its usual range for this time of the day, in the same direction,
   - so is the market that leads it (NIFTY for stocks and indices, Bitcoin for Ethereum),
   - **the volume of the candle is high enough** against the same time on the ten days before: at least the usual for indices, 1.5 times for commodities, 3 times for stocks and crypto,
   - the headlines do not say the opposite,
   - the next level is at least 1.5 stops away,
   - the costs are at most a fifth (indices) or 15% (all others) of the stop.
3. **Stop and target, fixed before the buy.** The stop lies behind the level, 1.5 to 5 usual candles away. The target is just before the next level, at most six stops away.
4. **How many lots: order book and open interest decide with.** Planned loss ₹2,500. ₹5,000, so about twice as many lots, if the volume is twice what is needed, the market usually still goes further than the stop at this time of the day (with India VIX), and at least two of these agree: buyers and sellers in a hurry, waiting orders, new positions (open interest), the other markets, a large candle.
5. **The climbing stop.** Once the option is ahead by one and a half planned losses, its stop goes to the buying price plus ₹2 (more if the charges need it). From there it goes up by ₹2 whenever the price has gone up by ₹2. It never goes down. For options below ₹100, and for crypto, a step is 2% of the price.
6. **At most two trades a day in each account, one at a time.** Everything in India is closed the same day.
7. **NIFTY over the night, calls or puts.** Looked at between 3:10 and 3:18 PM. Calls if NIFTY is above its usual range, close to the high of the day and above its average price. Puts if it is below its usual range, close to the low and below its average price. Not against the news. Sold at 9:20 AM of the next trading day.

## Why 15 minutes, and why volume

Asked by the owner on 2 January: on which time frame is the entry made? It was the 5-minute candle. All lengths were then tried on old prices, each trade followed minute by minute. Gains in units of the planned loss, as options after costs, with the climbing stop. First number: time value lost evenly over day and night; second: only while the market is open.

| Candle | NIFTY 2009 to 2023 | Won | NIFTY 2023 to 2026 | Bank NIFTY 2023 to 2026 | 45 stocks 2017 to 2023 | 30 stocks 2023 to 2026 |
|---|---:|---:|---:|---:|---:|---:|
| 1 minute | −0.14 / −0.17 | 21% | −0.15 / −0.19 | −0.13 / −0.14 | | |
| 3 minutes | +0.12 / +0.02 | 32% | +0.02 / −0.07 | −0.16 / −0.22 | | |
| 5 minutes (before) | +0.16 / +0.04 | 38% | +0.13 / +0.01 | 0.00 / −0.03 | −0.07 / −0.11 | −0.14 / −0.19 |
| 10 minutes | +0.33 / +0.17 | 48% | +0.22 / +0.05 | 0.00 / −0.08 | +0.01 / −0.04 | −0.09 / −0.14 |
| **15 minutes (now)** | **+0.35 / +0.18** | 51% | +0.22 / +0.05 | +0.07 / 0.00 | +0.05 / −0.02 | −0.05 / −0.11 |
| 30 minutes | +0.20 / +0.04 | 54% | +0.29 / +0.12 | +0.09 / +0.02 | +0.08 / +0.01 | −0.02 / −0.07 |

15 minutes was better than 5 in every one of these columns. Shorter candles break a level more often only to come back.

**Volume of the 15-minute candle:** NIFTY below its usual volume +0.07 / −0.09 (151 trades), above it +0.40 / +0.25. Stocks with at least three times the usual volume +0.18 / +0.14 (2017 to 2023) and +0.08 / +0.04 (2023 to 2026); all others together +0.02 / −0.04 and −0.08 / −0.13.

**Crypto, 2021 to 2026, 30 minutes with three times the volume:** Bitcoin +0.03 (261 trades), Ethereum +0.12 (236). On 5 minutes: −0.19 and −0.17.

**Order book and open interest** cannot be tested like this: nobody keeps their old values. What was measured live: open interest did not announce sudden moves, and the order book helps for seconds only. So they do not decide whether to buy, only how many lots.

In the videos of the owner the zones come from the larger chart (15 minutes and more) and the entry from the close of a candle in the smaller one, confirmed by volume and order flow. That is what is done here: levels from day, 4 hours and 1 hour, entry at the close of the 15-minute candle with volume.

## The accounts

₹50,000 each: NIFTY and indices; stocks; commodities; crypto; NIFTY calls over the night; NIFTY puts over the night. Each of the first four has a twin that buys exactly the same but keeps the first stop until the end. So the test itself shows whether the climbing stop helps.

The accounts are kept apart from everything older. No model learns from them, no strategy is changed by them, and they are not offered to the private order program.

## What old prices say

NIFTY 2011 to February 2023, minute by minute, with this very program. Option prices come from the usual formula and include spread and charges. Gains and losses in units of the planned loss:

| Account | Trades | Won | Average | Paper money | Deepest fall |
|---|---:|---:|---:|---:|---:|
| **few best trades, 15 minutes and volume, stop climbs** | 457 | 53% | **+0.36** (±0.14) | +₹3,98,411 | ₹22,449 |
| the same trades, stop stays | 457 | 50% | +0.37 (±0.15) | +₹4,11,663 | ₹21,343 |
| before: 5 minutes, without the volume rule, stop climbs | 934 | 44% | +0.17 (±0.11) | +₹4,11,479 | ₹51,248 |
| NIFTY calls over the night | 353 | 43% | −0.05 (±0.08) | −₹71,077 | ₹1,37,740 |
| NIFTY puts over the night | 315 | 30% | −0.25 (±0.11) | −₹2,95,169 | ₹2,96,877 |

About three trades a month; 62% of the months were ahead, and every year from 2011 to 2022.

**These numbers are too good.** The formula lets an option lose its time value evenly over day and night. Real premiums since November lost nearly all of it while the market was open. That takes about 0.17 from the average of the trades inside the day, so about half of it may be left. And the 15 minutes were chosen on the same years; on 2023 to 2026, which had no part in it, the average was +0.22, or +0.05 in the harder way of counting. Only real premiums can tell, and this test uses them.

**Over the night it is the other way round.** If options hardly lose value at night, as since November, calls after strong days made +0.30 and puts after weak days +0.10 on the same old prices. If they lose evenly, both lose. That is the question these two accounts answer. A call and a put together, held over the night, were tried as well: −0.25 or +0.06, so they were left out.

What else came out:

- **A level alone is worth nothing.** Real levels were not broken more often or more clearly than invented ones. What matters is that the market has left its usual range.
- **A stop that climbs too early spoils it.** On the 5-minute entry, from a gain of half or one planned loss on, the result was zero or worse. So it begins at one and a half. With the 15-minute entry the climbing stop does as well as the fixed one and wins a little more often.
- **More lots:** trades with twice as many lots did a little better (+0.51 against +0.34), but there were only 52.
- **The win rate is about 50%, not 90%.** The plan lives from winners that are larger than the losers.
- **Gold, silver, crude oil and natural gas:** too few days of old data. They use 15 minutes like the others.
