# Option strategy league

2,344 option strategies made from 105 ideas, and combinations of two to six of them (1.71 billion are possible), compete for six months (29 December 2026 to 29 June 2027) on **live prices with paper money**. **NIFTY and stocks, commodities, and crypto are kept apart:** each has its own accounts, its own ranking and its own learning model, because a strategy that works in one market often fails in another.

**Results: branch [results](../../tree/results)** (new every 15 minutes): [NIFTY and stocks](../../blob/results/nifty-and-stocks.md) · [Commodities](../../blob/results/commodities.md) · [Crypto](../../blob/results/crypto.md) · [Support and resistance](../../blob/results/levels.md), and one page for each day.

- **Paper money only.** Nothing here can place an order. The Upstox token is the read-only Analytics Token.
- **Options are only bought** (calls and puts), never sold short, so a trade cannot lose more than was paid.
- **The strategies are fixed rules.** The same prices always give the same decision. The ideas come from the web, social media and our own work: [docs/SOURCES.md](docs/SOURCES.md).

## Markets and accounts

| Account | Money | Markets |
|---|---:|---|
| each of the 2,344 strategies, NIFTY and stocks | ₹50,000 | NIFTY, Bank NIFTY, NIFTY Financial Services, NIFTY Midcap Select, SENSEX, and every stock with options on the NSE |
| each of the 2,344 strategies, commodities | ₹50,000 | gold, silver, crude oil, natural gas (MCX) |
| each of the 2,344 strategies, crypto | ₹50,000 | Bitcoin and Ethereum (Delta Exchange India) |
| each combination of two to six | three times ₹50,000 | the same three kinds of market |
| three models, one for each kind of market, since 31 December | ₹50,000 each | only their own |
| "Only with the day's direction", a test of the market condition, since 2 January | ₹50,000 | NIFTY, indices and stocks |
| "Few best trades", the owner's setup, since 2 January: indices, stocks, commodities, crypto, over the night; and four twins with a stop that does not climb | ₹50,000 each | only their own |
| the first model, unchanged for comparison | ₹50,000 | all of them |

At most ₹2,500 planned loss in one trade, three trades at a time, no new trades after −₹5,000 in a day. Indian trades are closed the same day, with one exception: the two accounts "over the night". A trade buys at the asking price and sells at the bid, as deep as the order book is, and pays all charges.

## How it works

1. **One data flow.** Prices, volume, waiting orders, open interest, option chains and headlines are read once every few seconds. All strategies see the same.
2. **All strategies look at the live candle,** the one that is still forming, and never at the future (there is a test for that).
3. **Every signal gets its own paper trade** in a real option of that moment, also when the account of its strategy had no room for it.
4. **At midnight the models learn,** each only from its own markets. Reward: the result of each signal after costs. It adjusts a table of expectations (strategy × situation), what each pair of strategies earns beyond that, and a weight for each strategy. Same results in, same weights out.
5. **The next day it chooses:** a signal is bought only if the model expects a gain after costs in this situation. Until a model has seen five days of its own markets it follows only what at least two strategies say within 15 minutes, with half the risk.

## From 105 ideas to 2,344 strategies

There are not a thousand different ideas on social media: the same few dozen come back with other settings. So the settings are tried in an orderly way. Each idea runs

- with three **speeds**: candles of 5, 15 and 60 minutes, short ones (3, 10, 30) or long ones (10, 30, 120),
- with four **ways out**: its own target; a near target, which wins often but little; no target and a stop that follows the price; or the premium lock: no target, but once the option gained as much as was at risk, two thirds of its best gain are kept (since 1 January 2027),
- **with and without confirmation**: at least two of larger trend, high volume, and orders on the same side.

Eleven ideas depend on the clock or on orders, not on candles. They have one speed.

## Does the market condition decide?

Since 2 January 2027 a separate paper account looks at this. It learns nothing and takes any idea, but only while the market itself **and** NIFTY are further from their open than usual at this time of the day, in the direction of the trade. Every signal in the daily list also says whether that was so. What large firms do, and which of it can be tested here: [docs/INSTITUTIONS.md](docs/INSTITUTIONS.md).

## Few best trades

Six paper accounts follow one setup instead of many ideas: a 15-minute candle (crypto: 30 minutes) closes beyond a strong level of support or resistance with enough volume, the market and the one that leads it are outside their usual range, and there is room to the next level. Two of the six hold NIFTY calls or puts over the night. Entry, stop and target are fixed before the buy, clear cases get twice as many lots, and the stop climbs in steps of ₹2 once the option is well ahead. Rules, and how they did on old prices: [docs/SETUP.md](docs/SETUP.md).

## Combinations of two to six

A combination buys when all its ideas want the same side of the same market within 15 minutes, with usual candles. The last one to speak gives entry, stop and target. Pairs and triples are followed live. Combinations of four, five and six are counted every hour from the list of signals, if they have traded at least 20 times. One that was never seen, or only a few times, proves nothing.

## Luck

Among so many, some look wonderful by luck alone. A study of trading signals found that combining several picked signals misleads almost as much as picking the best of a far larger number of single ones ([Novy-Marx, 2015](https://www.nber.org/papers/w21329.pdf)). So two things are fixed:

- A result counts as more than luck only if it is clearer than the best of so many worthless strategies would be.
- On the evening of 12 January the best ten strategies and the best ten combinations of each kind of market are named. From then on they are counted anew, on days that had no part in choosing them. That is the real test.

Since 31 December each kind of market has its own learning model, beside the first one that stands for everything. Only the live test shows whether they are really better.

A coin flip runs along as a yardstick. A strategy that is not clearly better than the coin has shown nothing.

## Limits

- The rules of the strategies stay as they were on 29 December 2026. What was repaired or added since, and why, stands in [docs/CHANGES.md](docs/CHANGES.md).
- Prices are asked for every five seconds. This is not high-frequency trading.
- For Indian markets the split into buyers and sellers in a hurry is an estimate from the last price and the order book. For crypto it is measured.
- Paper trades do not move the market, and real orders can be filled worse.
- Even six months cannot prove a strategy. With so many of them, the best one is partly the luckiest one.

This is a technical experiment, not financial advice.

## Run it yourself

```
pip install .
export UPSTOX_ACCESS_TOKEN=...      # only for the Indian markets
league --minutes 60 --out out
```
