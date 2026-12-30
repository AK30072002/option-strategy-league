# What was changed during the month, and why

## 31 December 2026, in the night after the first full day

The first full day had 36,540 signals. Together with two smaller live tests and about 190 old trading days (2019 to 2022, NIFTY and seven stocks, real prices of the market but calculated option prices) it showed what can be repaired now.

| Found | Changed |
|---|---|
| **Costs eat the gain.** Stock options have wide gaps between buyer and seller. On 30 December signals with costs below a tenth of the stop made +0.25 of the planned loss on average, those above 60% made −0.21 (calls and puts weighted equally). All four old periods show the same | Nobody but the first model buys when the costs are more than a fifth of the stop. Such signals are still followed on paper, so this can be checked |
| **One day can fool the learning.** NIFTY fell on 30 December, so puts made +0.76 and calls −0.52 on average. The model took that for knowledge | In the improved model one day counts at most as much as 500 separate signals, and it wants to see five days before it trades with full size |
| **Long candles are better, short ones worse,** in all four old periods and on 30 December | The improved model takes only signals of long candles (10, 30 and 120 minutes) |
| **Bitcoin and Ethereum options lose** in both live tests so far | The improved model leaves them alone. The strategies go on trading them |
| **The busiest hours were missed.** In markets that are open all day, most strategies had used up their signals of the day by the afternoon. From 6 to 10 PM Bitcoin and Ethereum had 32 signals in four hours, from 6 to 10 AM 265 | A strategy may speak again after seven hours |

**The first model goes on unchanged,** with its own account, so that the difference can be seen live.

### The exam before it was switched on

The settings of the improved model were chosen on three old periods and then tried once on a fourth that had not been used. Result of the ₹50,000 accounts, run through the whole program:

| Period | First model | Improved model |
|---|---:|---:|
| September to November 2019 | −₹31,338 | +₹24,289 |
| September to November 2021 | +₹81,986 | +₹24,796 |
| August to October 2022 | −₹47,877 | +₹18,715 |
| **March to May 2022, not used for choosing** | **+₹42,781** | **+₹87,018** |

The improved model made fewer trades (946 against 1,395) and won only 39 to 44 of 100. It is ahead because its winners are larger than its losers and its costs are lower.

This is a good sign, not a proof. Old periods have calculated option prices and only eight markets. Only the live month counts.

### Tried and left out

- Taking out what the whole market did that day: looked good on two periods, failed on the third.
- Starting with knowledge from old years: did not carry over to other years.
- A stop that follows the price: best on 30 December, worst in all four old periods.
- No trades after 1 PM: a little better in most periods, but not clearly enough.
