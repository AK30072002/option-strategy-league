# What was changed during the test, and why

## 2 January 2027, 10 PM: the setup enters on 15 minutes, with volume; puts over the night too

Before its first trade. Asked by the owner: on which time frame does the setup enter, 15 minutes or another one? And over the night not only calls.

- **Entry on the 15-minute candle instead of the 5-minute one, crypto on 30 minutes.** Lengths from 1 to 30 minutes were tried. 15 was better than 5 on NIFTY 2009 to 2023, NIFTY and Bank NIFTY 2023 to 2026 and on 75 stocks. Finished program, NIFTY 2011 to February 2023: 457 trades, 53% won, +0.36 of the planned loss on average. With 5 minutes: 934 trades, 44%, +0.17.
- **The volume of that candle must be high enough:** the usual for indices, 1.5 times for commodities, 3 times for stocks and crypto. Order book, buyers and sellers in a hurry, and open interest decide how many lots.
- **New account "NIFTY puts over the night"** for weak days, beside the one for calls after strong days. On old prices puts lost unless options keep their value at night.
- All numbers: [SETUP.md](SETUP.md). No model and no older account was changed.

## 2 January 2027, 10 PM: the owner's setup, "few best trades"

Asked for by the owner: few trades a day, only when everything fits; support and resistance from three years of day candles, then 4 hours and 1 hour; the time of the day and India VIX; entry, stop and target fixed first; more lots when a strong move is expected; the stop goes up by ₹2 with every ₹2 of gain; and holding after the close if it is worth it. For NIFTY, stocks, commodities and crypto.

- New: ten paper accounts of ₹50,000 (six, and four twins with a stop that does not climb), a daily map of support and resistance for all 235 markets, the distance each market usually still goes at each time of the day, and India VIX. All rules and the results on old prices: [SETUP.md](SETUP.md).
- On old prices, still with the entry on 5 minutes, only NIFTY was ahead, and with the harder way of counting time value hardly so. Stocks and crypto lost after costs. The accounts run on live prices all the same, because that is the question.
- **No model and no account that existed before was changed.** They buy the same trades as before (there is a test for that), and nothing new is offered to the private order program.

## 2 January 2027, evening: a recording with 21 reels, speech included

Sent by the owner: "decode the audio and analyse it". Rules with exact numbers were tried on old NIFTY prices. Two ways of working out option premiums: "even" (time value is lost day and night, good for the buyer) and "session" (all of it while the market is open, as in the last two months). The truth lies somewhere between.

| Rule | Old prices | Result |
|---|---|---|
| **Premium range** (optionmentortamil): the call is above the middle of its own low and the put's high of yesterday, index and call above their open, put below: buy, take 25 points, "every day" | 2010 to 2026, 4,225 trades | 71% won without a stop, and still a loss: −1.6 points a trade (even), −6.5 (session). The losers are larger than 25 points |
| **Line of balance** (strikepulse.in): middle of the highest high and lowest low of call and put in the first five minutes | 2010 to 2026, 6,617 trades | 73% won with 25 points, −2.7 points a trade (even), −9.0 (session). Held to the close: 20% won, +3.9 (even), −2.0 (session) |
| **50 points in the money** (ott_option_tamil): the call is worth more than the put 100 points higher, which is the same as price 50 points past the first strike | 2008 to February 2023, 4,780 trades | +0.028% a trade after small costs, held to the close. 2023 to 2026: −0.008%. Gone |
| **Order block or gap** (the_disciplined_trader_2026): strong third candle, wait at the block; doji, wait at the gap | 45 stocks 2017 to 2023, 15 minutes | doji and gap +0.13 stops, strong and block +0.09, the other way round +0.12 and +0.08: the third candle decides nothing. All before costs, and options on stocks cost more. NIFTY since 2023: nothing |
| **Nearly all stocks go one way** (option_x_): 80 to 90% of the stocks in one 5-minute candle | NIFTY 2017 to 2026 | see below |

**Nearly all stocks go one way, 85%, with the day:** 2017 to February 2023, bought and sold at the price of the future: 2,726 trades, 34% won when held to the close, +0.057% a trade before costs (t 3.3). 2023 to 2026, price of the index: 2,337 trades, +0.028% (t 2.8). As an option after costs, 2017 to 2023: +0.25 (even), +0.06 (session); 2023 to 2026: +0.15 (even), −0.03 (session). A large candle without most of the stocks did worse. Against the day, which the reel calls a reversal, it made nothing. So it is a small, real effect, and only real premiums can tell whether it is enough. It is idea 105 now, for NIFTY only and only watched: no model buys it, learns from it or counts it.

**Live so far (29 December to 1 January, all signals, in units of the planned loss):** the ideas of these reels about order blocks, gaps, sweeps and structure made 10,974 signals, 37% won, −0.07 on average. All ideas −0.08, coin flip −0.23. Four days only.

## 2 January 2027, morning: does the market condition decide?

Asked by the owner: do the models lose because the models are bad or because the strategies are bad, and do strategies only work in the right market condition? And: list what large firms do and use it ([INSTITUTIONS.md](INSTITUTIONS.md)).

**Where the loss comes from** (all closed trades until 1 January, in units of the planned loss): ideas on indices and stocks −0.00, with +0.05 before costs; commodities −0.10 (−0.02 before costs); crypto −0.20 (−0.12 before costs). That is about what the coin flip did. The models can only choose among these. What was good on one day was not on the next: the order of the ideas had no memory from day to day.

**The market condition on old prices** (NIFTY and up to eight stocks at a time, all ideas, several periods from 2018 to 2026, option prices from the usual formula):

| Signals | Average |
|---|---:|
| all, 2019 to 2022 | −0.10 |
| market and NIFTY out of their usual range in the direction of the trade, long candles, small costs, 2019 to 2022 | +0.25 (±0.09) |
| the same rule, four periods that were not used to find it | +0.08 (±0.08): +0.19, +0.32, +0.26, −0.15 |
| the same, NIFTY and Bank NIFTY 2023 to 2026 | +0.01 (±0.05), all others −0.05 |
| against the market, in the four unseen periods | −0.18 (±0.04) |
| live, 30 December 2026 | −0.71: NIFTY left its range and turned back |

So the condition matters more than the idea: inside the gate most ideas were ahead, outside most were behind. But the advantage has become small since 2022.

**The published rule itself on NIFTY** (idea 104, one-minute prices, after costs of 0.02%): 2008 to February 2023 +0.084% per trade, 48% won, 14 of 15 full years positive; 2023 to 2026 +0.031%, 47% won (not certain). Nothing that is certain on Bank NIFTY, stocks, commodities, Bitcoin and Ether.

**A mistake in all our tests on old prices, found today.** They calculate option prices with the usual formula, where an option loses its time value evenly over day and night. The real premiums of NIFTY options since 9 November lost much more while the market was open: a call and a put with up to eight days left lost 14 points more until 3:14 PM than the formula says. With that, idea 104 falls from +0.23 to −0.00 (±0.07) for 2010 to 2023 and from +0.20 to −0.03 (±0.11) for 2023 to 2026, and the coin flip from −0.03 to −0.19. The table above has the same fault, so its numbers are too good as well. The two months were quiet, and a [study of NIFTY options](https://ideas.repec.org/a/wly/jfutmk/v44y2024i8p1320-1337.html) found the opposite for earlier years (sellers earned overnight and lost during the day), so the truth may lie between. Only real premiums can tell, and the league uses real premiums. Options with two to four weeks left did a little better (+0.05 ±0.12), which is no proof.

**What was added. No model and no account that existed before was changed:**

- Idea 104, "Out of the usual range", NIFTY only, watched: no model buys it, learns from it or counts it.
- A paper account of its own, "Only with the day's direction": any idea for indices and stocks, but only in the condition above. It is not offered to the private order program.
- The daily list of signals has two new columns: was the market, was NIFTY out of its usual range that way (1), the other way (−1) or not (0). So after a few weeks the question can be answered with real premiums for every idea.

## 2 January 2027, 2 AM: everything checked line by line

Asked for by the owner. Read: every line the program wrote since 29 December (24 parts), all 2,954 closed trades, all 285 accounts, all signals, tonight's changes.

- **No fault in the program and no connection lost in 307 half-hourly and quarter-hourly lines.** Every account is its ₹50,000 plus its trades, to the rupee. No trade twice, none outside the trading hours, none held overnight in India, never more than three at once.
- **Corrected: the fee of the BSE for SENSEX options.** Since 1 January it is ₹3,550 instead of ₹3,250 per crore of premium ([notice of the BSE](https://nsearchives.nseindia.in/corporate/BSE1_17122026181430_NSEIntimation.pdf)). At most ₹2 per trade, ₹21 for all SENSEX trades of 1 January, which keep the old fee.
- **Corrected: the report said "not read yet" for the open interest at night,** although that of Bitcoin and Ether was read. Now it says when each was read.
- SENSEX trades since 31 December have 25 instead of 20 pieces per lot. That is right: the BSE changed it for all contracts that end in January or later.
- **Not a fault, but good to know:** 113 of 2,954 trades (4%) lost more than 1.35 times the planned loss, together ₹100,612 more than planned. The stop watches the market, and an option can lose faster than the market moves. 27 of them were crude oil. And the limit of ₹5,000 a day stops new trades only, so a day can end lower (77 of 630 account days). Nothing was changed there.

## 2 January 2027: the premium lock for all ideas, and the owner's second structure

**Premium lock.** Every idea now has a fourth way out beside its own target, the near target and the stop that follows the price: no target, but once the option could be sold with a gain as large as the planned loss, it is sold as soon as a third of the best gain is gone. Asked for by the owner, because it did better than waiting in the test of 1 January. Each of these forms has its own paper money and begins at zero. The models do not use it. Now 2,328 strategies and 1.52 billion possible combinations.

**Idea 103, "Fall, box, gap: buy the return",** after the owner's chart. It is only watched: no model buys it, learns from it or counts it. Tested before, in units of the planned loss, index or stock prices with small costs, without the costs of options:

| Market | Trades | Won | Average |
|---|---:|---:|---:|
| **The rule as built:** NIFTY 2008 to February 2023 | 119 | 45% | −0.09 (±0.09) |
| NIFTY 2023 to 2026 | 29 | 41% | −0.06 (±0.17) |
| 45 stocks 2017 to February 2023 | 1,103 | 49% | +0.03 (±0.03) |
| **Target always two stops:** NIFTY 2008 to February 2023 | 539 | 46% | −0.00 (±0.04) |
| NIFTY 2023 to 2026 | 113 | 45% | +0.01 (±0.07) |
| 45 stocks 2017 to February 2023 | 5,532 | 48% | +0.00 (±0.01) |
| Bank NIFTY 2023 to 2026 | 94 | 40% | −0.19 (±0.08) |

- **No edge in either direction.** A first result of +0.36 for buying the breakout at once was an error: whether it leaves a gap is known only one candle later. Without that knowledge: +0.08 (±0.06) on NIFTY, −0.01 (±0.02) in stocks.
- The stop behind the box was better than a near one behind the gap (−0.05 to −0.08).

**Premium and open interest together** (option next to the price, last 15 minutes, about 19,600 moments from 9 November to 1 January): when calls and puts said the same, price went on in the next half hour by +0.14 of a usual 5-minute candle on NIFTY and Bank NIFTY (about three points of NIFTY, less than the costs), +0.08 in stocks, nothing in commodities and crypto. The put-call ratio showed no reliable direction.

## 1 January 2027, night: the owner's own idea, 102 in all, and a new way out

The owner marked 14 sudden moves of NIFTY (29 December to 1 January) together with gap zones, and told how he lost money: he waited for the target, and the option fell back to the stop. Asked for: catch such moves in all markets, read the open interest live, test it on old prices, add it as one strategy. The rule is number 102 in [SOURCES.md](SOURCES.md).

**What was tested:** every sudden start from 9 November to 1 January in 5 indices, 30 stocks, 4 commodities, Bitcoin and Ether, with the real one-minute premiums and the real open interest of the options, all costs counted. Only options that really traded in the minute of the purchase (6,369 starts). And NIFTY and Bank NIFTY from 2023 on with calculated premiums (16,000 starts).

| Rule | Starts | Won | Average, in units of the planned loss |
|---|---:|---:|---:|
| Buy every sudden start, wait for the target | 6,369 | 34% | −0.20 |
| The same, with the premium lock | 6,369 | 41% | −0.16 |
| Also with the trend and no gap zone close in front | 2,117 | 43% | −0.12 |
| Also no big strike close in front (the rule as built) | 1,431 | 44% | −0.10 (±0.05) |

- **Each of the three parts made it better, and it still loses.** So it is only watched: own accounts, no model buys it, learns from it or counts it.
- **The marked days:** NIFTY had 35 such starts in these four days. 15 lay inside 8 of the 14 marked moves and made +12.1 with the premium lock; the other 20 looked the same at that moment and made −13.2. All 35 together −1.1.
- **Waiting for the target loses good gains.** On NIFTY and Bank NIFTY 22% of all trades were once ahead by half the risk or more and ended as a loss. With the lock 14%. The lock was better than waiting in all five groups of markets, +0.045 (±0.011) per trade, on 37 of 51 days. On calculated premiums from 2023 on there was no difference.
- **Open interest does not show the move in advance.** That calls leave and puts are added (or the other way round on the way down) changed nothing: −0.09 if it agrees, −0.09 if not. A pattern found on NIFTY did not come back in the other markets.
- **Gap zones are obstacles, not starting points.** Starts from a zone were not better. Starts with a zone close in front were worse (−0.20).
- **The finished program, played over the same time with its own accounts:** indices ₹50,000 became ₹55,107 (107 trades, 46% won: nothing more than chance), crypto ₹1,457 (106 trades), stocks ₹46,004 (4 trades, the costs kept it out of most), commodities no trade.
- **A mistake found on the way:** the first results were better (+0.04, and ₹126,459 in the indices), because options without a trade in that minute were bought at the price from before the move. Such purchases are impossible live, where only waiting sellers count.

Also new: the open interest by strike of all markets is read live. Since later the same night every 15 seconds for indices, commodities, crypto and stocks that begin to move, every three minutes for the other stocks (before: 75 seconds and five minutes). Faster brings nothing: the exchange gives new numbers only every one to three minutes. Older ideas that look at the option chain still get it every 75 seconds, as before. Now 1,728 strategies and 1.43 billion possible combinations.

## 1 January 2027, 10 PM: one more idea, 101 in all

"Leader at 11:15", after a rule by tradewithkiru that the owner pointed to: two hours after the open, calls on the five stocks that are up most since the open. Details and the differences from his rule are in [SOURCES.md](SOURCES.md).

- It starts at zero with its own accounts. It was not checked on old prices. It is only watched: no model buys it, learns from it or counts it as another voice, not even the first model. So the models do what they would have done without it.
- No rule of another idea was changed.
- Now 1,722 strategies and 1.35 billion possible combinations of two to six.
- **To be checked at the monthly reports, not acted on yet:** in the first three trading days (30 December to 1 January) all ideas together lost on NIFTY and stocks with trades opened in the first 30 minutes (496 trades, 33% won, on average −0.09 of the planned loss) and after 1:15 PM (280 trades, 36% won, −0.19), on each of the three days. Between 9:45 and 11:15 AM they gained (501 trades, 44% won, +0.15), but only because of one day, 30 December. Three days prove nothing.

## 31 December 2026, 11 PM: 21 more ideas, 100 in all

The owner asked for a wider search. Missing were chart patterns drawn with lines, two related markets against each other, setups of the ICT school, the opening trap and the day on which options end. They are in [patterns.py](../src/league/patterns.py), their sources in [SOURCES.md](SOURCES.md):

trend line break, third touch, triangle, wedge, head and shoulders, cup and handle, narrower and narrower, candle range, silver bullet hours, gap that failed, breaker block, two markets disagree, two markets break out together, 9 and 15 averages at an angle, first hour breakout, opening trap, order flow does not confirm, fast lane between busy prices, flush and turn, expiry day, max pain.

That makes 1,716 strategies and 1.27 billion possible combinations of two to six. The new ones begin at zero.

### The exam on old prices before the models may follow them

The whole program, with calculated option prices and live costs. New ideas were judged on periods that had no part in choosing them. Result of the ₹50,000 accounts:

| Crypto model | Ideas as before | All 100 ideas |
|---|---:|---:|
| October to December 2024 | +₹32,999 | +₹46,163 |
| July to September 2025 | +₹11,286 | +₹14,427 |
| April and May 2026 | +₹1,138 (1 trade) | +₹4,268 |
| November and December 2026 | +₹85,745 | +₹195,817 |

| Model for NIFTY and stocks | Without the 21 | With them |
|---|---:|---:|
| September to November 2019 | +₹46,263 | +₹40,069 |
| September to November 2021 | +₹44,662 | +₹37,987 |
| March to May 2022 | +₹60,052 | +₹60,802 |
| August to October 2022 | +₹28,319 | +₹32,467 |

Commodities, three periods: the new ideas changed almost nothing (+₹28,101 stayed +₹28,101, −₹9,370 became −₹9,977, −₹20,140 stayed −₹20,140).

So:
- **The crypto model may now follow all 100 ideas** and still takes only trades whose costs are at most a tenth of the stop. Its average gain per trade stayed about the same (0.45 instead of 0.41 of the planned loss); it finds more trades.
- **The models for NIFTY and commodities stay as they were.** They still learn from the new signals and see when a new idea agrees with an old one.
- Best of the new ones: trend line break and head and shoulders, in crypto and in stocks. Worst: candle range and opening trap in stocks, two markets disagree in commodities. All run live, with their own accounts.

What this exam does not show: the same setting run twice with other ideas beside it already differs by some ₹15,000, so the smaller differences above mean nothing. NIFTY and stocks were tested without Bank NIFTY, so "two markets" could not speak there, and the expiry ideas not at all, because there are no old option chains. **In most periods the models won between 30 and 45 of 100 trades.** More ideas do not make a system that wins nine times out of ten.

## 31 December 2026, late evening: no more tiny trades

A Bitcoin trade was closed at its stop with a loss of ₹6 instead of about ₹2,300. The loss was calculated correctly, the size was wrong: 1 lot instead of about 170. There were two reasons, each behind about half of the 106 small trades in Bitcoin and Ethereum (planned loss below ₹1,000, of 496):

- **Only the best seller was seen.** Delta India's list of option prices names only the best seller, and that one sometimes offers a single lot. The program took this for everything that is on offer, although others waited just behind. This was the trade with ₹6. Since 9:52 PM up to twenty buyers and sellers of each option are read. The program buys from sellers up to 3% above the best price, and if they offer less than half of what the account wants, there is no trade.
- **Only a few rupees were left under the loss limit of the day.** An account that had lost ₹4,981 of its ₹5,000 bought one more lot with ₹19 at risk. Since 11:25 PM there is no new trade when less than ₹1,000 is left under the limit of the day, or under the ₹5,000 for all open trades together.

The second rule holds for all accounts and markets. The old trades stay as they are. Together the 106 small ones lost ₹4,699.

## 31 December 2026, 10 PM: two new ideas and a signal feed

- **"Line touched often: where is the volume?"** (from a reel of the owner). A price touched three times or more is broken for real only if the volume has moved up to just below it; otherwise the break is fake. New, for all markets.
- **"Turn at the option wall"** (from the second reel): the strike with the most open calls is a ceiling, the one with the most open puts a floor. The break of the same wall was already in the test; the turn at it is new. For indices and crypto.
- Both run in all forms and combinations with their own accounts from zero, and the models may follow them. They have not been checked on old prices. There are now 79 ideas and 1,362 strategies.
- **Signal feed:** branch `signals`, file `now.json`: what the four models hold at this moment, sent within seconds after a change. A separate private program can read it. This repository still cannot place an order.

## 31 December 2026, in the evening: six months instead of one

The test runs until 29 June 2027. All accounts, trades and lessons so far stay as they are; no rule of a strategy or model was changed. What six months needed:

- **Commodity hours:** on 1 January the MCX closes at 5 PM. On 10 and 22 March, 14, 15 and 19 April, 17 May and 16 June it opens only at 5 PM.
- **The hourly count of combinations of four to six** would have needed more memory than the computer has after some months. It now carries on only as many as fit, the most frequent first.
- **The list of trades** is one file for each month, in the folder `trades`.

## 31 December 2026, in the morning: three kinds of market, kept apart

Until then gold, silver, crude oil and natural gas shared one account per strategy with Bitcoin and Ethereum, and one model learned from everything.

| Found | Changed |
|---|---|
| **Commodities could not be seen.** Their results were hidden in one column together with crypto | Every strategy has a separate account for NIFTY and stocks, for commodities and for crypto. Each kind has [its own page](../../../blob/results/commodities.md), with gold, silver, crude oil and natural gas one by one |
| **The shared model was a stock model.** 94% of all signals came from Indian stocks | Three models with ₹50,000 each. Each learns only from its own markets. The improved model of the night, which had not traded yet, became the one for NIFTY and stocks |
| **What works in one market says little about another.** The order of the ideas in stocks, commodities and crypto had almost nothing in common on the first live days | Own ranking for each kind of market. On 12 January the best ten of each kind are named, not the best twenty of all |
| A day on which a market is closed counted as a day of learning | It no longer counts |

All trades so far were put to their own market; the sum is the same as before. Only the forms and combinations of commodities and crypto begin anew, because their shared accounts could not be taken apart.

### Which rules suit commodities and crypto?

The rules of the improved model had been checked on NIFTY and stocks only. So the whole program was run on old one-minute prices of the other markets: Bitcoin and Ethereum in four periods of about 53 days, the four commodities in three periods of about 23 trading days. Costs were set to what the live test really paid; option prices were calculated.

- **Low costs matter most.** Signals whose costs are below a tenth of the stop did better than those between a tenth and a fifth in all seven periods.
- **Crypto: good ideas stay good for a while.** Ideas chosen on three periods did better than the others on the fourth, all four times. So the crypto model follows only the twenty best.
- **Commodities: nothing stays good.** Ideas chosen on two periods were no better on the third.

Result of the ₹50,000 accounts. For each period the ideas were chosen on the other periods only:

| Crypto | First model | Crypto model | Its trades |
|---|---:|---:|---:|
| October to December 2024 | −₹48,315 | +₹22,296 | 76 |
| July to September 2025 | −₹12,514 | +₹28,622 | 19 |
| April to May 2026 | −₹48,367 | +₹1,138 | 1 |
| November to December 2026 | −₹49,161 | +₹101,172 | 65 |

| Commodities | First model | Commodity model | Its trades |
|---|---:|---:|---:|
| 21 September to 20 October 2026 | −₹32,621 | −₹11,246 | 7 |
| 21 October to 20 November 2026 | −₹322 | +₹18,244 | 52 |
| 21 November to 28 December 2026 | −₹11,047 | −₹9,933 | 43 |

**How to read this.** The crypto model won only 30 to 47% of its trades in the periods with more than one trade; a few large winners made the result. The limit for the costs was found on the same periods, so this is not a clean exam. Calculated option prices flatter when the market moves more than usual, as in November and December 2026. For commodities no rule earned in every period: the model there loses less, more cannot be said. Only the live month counts.

Rules now: NIFTY and stocks as in the night (long candles, costs up to 20% of the stop). Crypto: usual and long candles, costs up to 10%, twenty ideas. Commodities: usual and long candles, costs up to 10%, only with the trend of the last hours, without the fifteen ideas that did worst.

## 31 December 2026, in the night after the first full day

The first full day had 36,540 signals. Together with two smaller live tests and about 190 old trading days (2019 to 2022, NIFTY and seven stocks, real prices of the market but calculated option prices) it showed what can be repaired now.

| Found | Changed |
|---|---|
| **Costs eat the gain.** Stock options have wide gaps between buyer and seller. On 30 December signals with costs below a tenth of the stop made +0.25 of the planned loss on average, those above 60% made −0.21 (calls and puts weighted equally). All four old periods show the same | Nobody but the first model buys when the costs are more than a fifth of the stop. Such signals are still followed on paper, so this can be checked |
| **One day can fool the learning.** NIFTY fell on 30 December, so puts made +0.76 and calls −0.52 on average. The model took that for knowledge | In the improved model one day counts at most as much as 500 separate signals, and it wants to see five days before it trades with full size |
| **Long candles are better, short ones worse,** in all four old periods and on 30 December | The improved model takes only signals of long candles (10, 30 and 120 minutes) |
| **Bitcoin and Ethereum options lose** in both live tests so far | The improved model leaves them alone. The strategies go on trading them. (Since the morning they have their own model, see above) |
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
