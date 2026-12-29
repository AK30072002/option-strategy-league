# Option strategy league

More than thirty option strategies compete for one month on **live prices with paper money**. A learning model watches all of them, learns after each day which one earns in which situation, and trades its own account with that.

**Results: branch [results](../../tree/results)** (new every 15 minutes, one page for each day).

- **Paper money only.** Nothing here can place an order. The Upstox token is the read-only Analytics Token.
- **Options are only bought** (calls and puts), never sold short, so a trade cannot lose more than was paid.
- **The strategies are fixed rules.** The same prices always give the same decision. The ideas come from the web, social media and our own work: [docs/SOURCES.md](docs/SOURCES.md).

## Markets and accounts

| Account | Money | Markets |
|---|---:|---|
| each strategy, India | ₹50,000 | NIFTY, Bank NIFTY, NIFTY Financial Services, NIFTY Midcap Select, SENSEX, and every stock with options on the NSE |
| each strategy, world | ₹50,000 | crude oil, natural gas, gold and silver (MCX), Bitcoin and Ethereum (Delta Exchange India) |
| the model | ₹50,000 | all of them |

At most ₹2,500 planned loss in one trade, three trades at a time, no new trades after −₹5,000 in a day. Indian trades are closed the same day. A trade buys at the asking price and sells at the bid, as deep as the order book is, and pays all charges.

## How it works

1. **One data flow.** Prices, volume, waiting orders, open interest, option chains and headlines are read once every few seconds. All strategies see the same.
2. **All strategies look at the live candle,** the one that is still forming, and never at the future (there is a test for that).
3. **Every signal is followed to its end,** also when an account had no room for it.
4. **At midnight the model learns.** Reward: the result of each signal after costs. It adjusts a table of expectations (strategy × situation) and a weight for each strategy. Same results in, same weights out.
5. **The next day it chooses:** a signal is bought only if the model expects a gain after costs in this situation. Until it has seen 600 finished signals it follows only what several strategies say at the same time, with half the risk.

A coin flip runs along as a yardstick. A strategy that is not clearly better than the coin has shown nothing.

## Limits

- The rules and settings stay as they were on 29 December 2026 for the whole month. Only faults are repaired.
- Prices are asked for every five seconds. This is not high-frequency trading.
- For Indian markets the split into buyers and sellers in a hurry is an estimate from the last price and the order book. For crypto it is measured.
- Paper trades do not move the market, and real orders can be filled worse.
- One month cannot prove a strategy. With more than thirty of them, the best one is partly the luckiest one.

This is a technical experiment, not financial advice.

## Run it yourself

```
pip install .
export UPSTOX_ACCESS_TOKEN=...      # only for the Indian markets
league --minutes 60 --out out
```
