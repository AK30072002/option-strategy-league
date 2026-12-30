# Option strategy league

1,326 option strategies made from 77 ideas, and combinations of two to six of them (258 million are possible), compete for one month on **live prices with paper money**. A learning model watches all of them, learns after each day which one earns in which situation, and trades its own account with that.

**Results: branch [results](../../tree/results)** (new every 15 minutes, one page for each day).

- **Paper money only.** Nothing here can place an order. The Upstox token is the read-only Analytics Token.
- **Options are only bought** (calls and puts), never sold short, so a trade cannot lose more than was paid.
- **The strategies are fixed rules.** The same prices always give the same decision. The ideas come from the web, social media and our own work: [docs/SOURCES.md](docs/SOURCES.md).

## Markets and accounts

| Account | Money | Markets |
|---|---:|---|
| each of the 1,326 strategies, India | ₹50,000 | NIFTY, Bank NIFTY, NIFTY Financial Services, NIFTY Midcap Select, SENSEX, and every stock with options on the NSE |
| each of the 1,326 strategies, world | ₹50,000 | crude oil, natural gas, gold and silver (MCX), Bitcoin and Ethereum (Delta Exchange India) |
| each combination of two to six | ₹50,000 and ₹50,000 | the same two groups |
| the improved model, since 31 December | ₹50,000 | all of them, without Bitcoin and Ethereum |
| the first model, unchanged for comparison | ₹50,000 | all of them |

At most ₹2,500 planned loss in one trade, three trades at a time, no new trades after −₹5,000 in a day. Indian trades are closed the same day. A trade buys at the asking price and sells at the bid, as deep as the order book is, and pays all charges.

## How it works

1. **One data flow.** Prices, volume, waiting orders, open interest, option chains and headlines are read once every few seconds. All strategies see the same.
2. **All strategies look at the live candle,** the one that is still forming, and never at the future (there is a test for that).
3. **Every signal gets its own paper trade** in a real option of that moment, also when the account of its strategy had no room for it.
4. **At midnight the model learns.** Reward: the result of each signal after costs. It adjusts a table of expectations (strategy × situation), what each pair of strategies earns beyond that, and a weight for each strategy. Same results in, same weights out.
5. **The next day it chooses:** a signal is bought only if the model expects a gain after costs in this situation. Until the improved model has seen five days it follows only what at least two strategies say within 15 minutes, with half the risk.

## From 77 ideas to 1,326 strategies

There are not a thousand different ideas on social media: the same few dozen come back with other settings. So the settings are tried in an orderly way. Each idea runs

- with three **speeds**: candles of 5, 15 and 60 minutes, short ones (3, 10, 30) or long ones (10, 30, 120),
- with three **ways out**: its own target; a near target, which wins often but little; or no target and a stop that follows the price,
- **with and without confirmation**: at least two of larger trend, high volume, and orders on the same side.

Five ideas depend on the clock or on orders, not on candles. They have one speed.

## Combinations of two to six

A combination buys when all its ideas want the same side of the same market within 15 minutes, with usual candles. The last one to speak gives entry, stop and target. Pairs and triples are followed live. Combinations of four, five and six are counted every hour from the list of signals, if they have traded at least 20 times. One that was never seen, or only a few times, proves nothing.

## Luck

Among so many, some look wonderful by luck alone. A study of trading signals found that combining several picked signals misleads almost as much as picking the best of a far larger number of single ones ([Novy-Marx, 2015](https://www.nber.org/papers/w21329.pdf)). So two things are fixed:

- A result counts as more than luck only if it is clearer than the best of so many worthless strategies would be.
- On the evening of 12 January the best twenty strategies and the best twenty combinations are named. From then on they are counted anew, on days that had no part in choosing them. That is the real test.

Since 31 December a learning model with better settings trades beside the first one. It passed an exam on old prices that had not been used for choosing the settings. Only the live month shows whether it is really better.

A coin flip runs along as a yardstick. A strategy that is not clearly better than the coin has shown nothing.

## Limits

- The rules of the strategies stay as they were on 29 December 2026. What was repaired or added since, and why, stands in [docs/CHANGES.md](docs/CHANGES.md).
- Prices are asked for every five seconds. This is not high-frequency trading.
- For Indian markets the split into buyers and sellers in a hurry is an estimate from the last price and the order book. For crypto it is measured.
- Paper trades do not move the market, and real orders can be filled worse.
- One month cannot prove a strategy. With so many of them, the best one is partly the luckiest one.

This is a technical experiment, not financial advice.

## Run it yourself

```
pip install .
export UPSTOX_ACCESS_TOKEN=...      # only for the Indian markets
league --minutes 60 --out out
```
