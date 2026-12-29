# The strategies and where the ideas come from

The ideas come from public pages, videos and social media. The exact rules are our own reading of them, written in [strategies.py](../src/league/strategies.py). They were fixed on 29 December 2026 before the first trade and stay the same all month. What a page promises about its own idea ("60% success", for example) is not taken over: the month will show it.

Every trade buys a call or a put. The stop and the target are prices of the market, not of the option. The stop is kept between 0.8 and 5 usual 5-minute candles. Indian trades are closed the same day.

## 1. Opening range breakout, 15 minutes

Price leaves the range of the first 15 minutes with more volume than usual.

- Markets: indices, stocks, commodities, crypto. At most 2 signals per market and day, 60 minutes apart.
- Idea from: [AlgoTest, seven intraday strategies](https://algotest.in/blog/best-intraday-trading-strategies-rules-tips.md); [TradingView, option buying strategies](https://in.tradingview.com/chart/ETHUSD/OgFP79zD-Option-Buying-Strategies-Beginner-to-Advanced-Complete-Guide/)

## 2. Opening range: breakout, then retest

After the breakout of the first 30 minutes price comes back to the edge, holds it and turns.

- Markets: indices, stocks, commodities, crypto. At most 2 signals per market and day, 60 minutes apart.
- Idea from: [TradingView India, intraday setups](https://in.tradingview.com/ideas/intradaysetup)

## 3. Break of yesterday's high or low

Price goes beyond yesterday's high or low with volume.

- Markets: indices, stocks, commodities, crypto. At most 2 signals per market and day, 60 minutes apart.
- Idea from: [TradingView, intraday index option trades](https://br.tradingview.com/chart/NIFTY/uPVqJnCe-How-I-Find-the-Best-Intraday-Index-Option-Trades-in-Nifty)

## 4. Turtle breakout, 20 candles of 15 minutes

The highest or lowest price of the last 20 candles is broken; the stop is far, the target further.

- Markets: indices, stocks, commodities, crypto. At most 2 signals per market and day, 180 minutes apart.
- Idea from: [Turtle entry, therighttrader.com](https://therighttrader.com/learn/trading-strategies) (rules of Richard Dennis and William Eckhardt)

## 5. Squeeze: quiet, then a burst

The Bollinger bands were inside the Keltner channel for at least six candles; now price bursts out.

- Markets: indices, stocks, commodities, crypto. At most 2 signals per market and day, 60 minutes apart.
- Idea from: [StockCharts, Bollinger band squeeze](https://chartschool.stockcharts.com/table-of-contents/trading-strategies-and-models/trading-strategies), [Keltner channel squeeze](https://journalplus.co/strategies/keltner-channel-strategy)

## 6. Inside candle breakout, 15 minutes

A 15-minute candle lies fully inside the one before; price leaves the larger candle.

- Markets: indices, stocks, commodities, crypto. At most 2 signals per market and day, 60 minutes apart.
- Idea from: Power of Stocks (YouTube), as written down in [TradingView scripts](https://www.tradingview.com/script/0cUu6m0O-PowerOfStocks-5EMA/) and [here](https://jp.tradingview.com/scripts/powerofstock)

## 7. Narrow central pivot range

Yesterday's pivots lie close together, which often comes before a day with a trend; price leaves them.

- Markets: indices, stocks, commodities, crypto. At most 2 signals per market and day, 60 minutes apart.
- Idea from: [TradingView, central pivot range](https://www.tradingview.com/script/izSwZfNX-Central-Pivot-Range-CPR-with-Signals/), [Groww](https://groww.in/blog/central-pivot-range)

## 8. London and New York open

Price leaves the range of the hour before the large session opens.

- Markets: commodities, crypto. At most 2 signals per market and day, 60 minutes apart.
- Idea from: Instagram reel [Dhac8VRxd8Z](https://www.instagram.com/reel/Dhac8VRxd8Z/) on trading sessions

## 9. US oil and gas stock report

On Wednesday (crude) and Thursday (gas) at 10:30 New York time: ignore the first half minute, then follow the way out of the 15 minutes before.

- Markets: commodities. At most 1 signals per market and day, 60 minutes apart.
- Idea from: [Day Trading Toolkit, oil report playbook](https://daytradingtoolkit.com/strategies/traders-playbook-eia-oil-report), [Energy Journal 2023 on the report and momentum](https://digital.library.adelaide.edu.au/dspace/bitstream/2440/141224/2/hdl_141224.pdf)

## 10. Gap and go

The market opened well away from yesterday's close and goes on the same way after 15 minutes.

- Markets: indices, stocks. At most 1 signals per market and day, 60 minutes apart.
- Idea from: [TradingView India, intraday setups](https://in.tradingview.com/ideas/intradaysetup)

## 11. Pullback to the day's average price

In a trend price comes back to the average price of the day and turns there.

- Markets: indices, stocks, commodities, crypto. At most 3 signals per market and day, 60 minutes apart.
- Idea from: [Univest, five rule-based setups](https://univest.in/blogs/intraday-trading-strategies-5-rules-based-setups-india); [TradingView, option buying strategies](https://in.tradingview.com/chart/ETHUSD/OgFP79zD-Option-Buying-Strategies-Beginner-to-Advanced-Complete-Guide/)

## 12. 9 and 26 average cross

The 9 average crosses the 26 average on finished 5-minute candles.

- Markets: indices, stocks, commodities, crypto. At most 2 signals per market and day, 120 minutes apart.
- Idea from: [Marketcalls, average crossover with option buying](https://www.marketcalls.in/quant-trading/simple-ema-crossover-option-buying-strategy-do-simple-trading-strategies-really-work-part5.html)

## 13. 9 average and the day's pivot

A 5-minute candle closes beyond the 9 average and beyond the pivot of the day.

- Markets: indices, stocks, commodities, crypto. At most 2 signals per market and day, 60 minutes apart.
- Idea from: [TradingView, option buying strategy by Raj Pandya](https://in.tradingview.com/script/LPxQSiAv-Option-Buying-Strategy-By-Raj-Pandya)

## 14. Supertrend 10, 3

The supertrend of 5 minutes turns in the direction of the supertrend of 15 minutes.

- Markets: indices, stocks, commodities, crypto. At most 2 signals per market and day, 60 minutes apart.
- Idea from: [TradingView, option buying strategies](https://in.tradingview.com/chart/ETHUSD/OgFP79zD-Option-Buying-Strategies-Beginner-to-Advanced-Complete-Guide/)

## 15. MACD with the 200 average

MACD crosses its signal line on 5 minutes, and price is on the same side of the 200 average.

- Markets: indices, stocks, commodities, crypto. At most 2 signals per market and day, 120 minutes apart.
- Idea from: [TradingView, option buying strategies](https://in.tradingview.com/chart/ETHUSD/OgFP79zD-Option-Buying-Strategies-Beginner-to-Advanced-Complete-Guide/)

## 16. Clean momentum

More than a third of the ground of the last hour was progress in one direction, and price makes a new extreme.

- Markets: indices, stocks, commodities, crypto. At most 2 signals per market and day, 90 minutes apart.
- Idea from: Our own work on NIFTY, [nifty50-mtf-trading-system](https://github.com/AK30072002/nifty50-mtf-trading-system)

## 17. Strongest against the market

The market's leader or laggard since the open, going on in a trend.

- Markets: stocks, crypto. At most 1 signals per market and day, 60 minutes apart.
- Idea from: Our own work on NIFTY, [nifty50-mtf-trading-system](https://github.com/AK30072002/nifty50-mtf-trading-system)

## 18. Last half hour follows the first

Research: the first half hour of an index often points the way of the last one.

- Markets: indices. At most 1 signals per market and day, 60 minutes apart.
- Idea from: Research on intraday momentum (Gao, Han, Li and Zhou: the first half hour and the last), quoted in [this paper on oil](https://law-journals-books.vlex.com/vid/intraday-return-predictability-in-947273500)

## 19. 5 average: alert candle

Sell: a 5-minute candle floats fully above the 5 average and its low breaks. Buy: the same upside down on 15 minutes. Target three stops.

- Markets: indices, stocks, commodities, crypto. At most 3 signals per market and day, 45 minutes apart.
- Idea from: Power of Stocks (YouTube), as written down in [TradingView scripts](https://www.tradingview.com/script/0cUu6m0O-PowerOfStocks-5EMA/) and [here](https://jp.tradingview.com/scripts/powerofstock)

## 20. Connors RSI 2

In a trend a very low or high RSI of two candles shows a short dip; buy when price turns back.

- Markets: indices, stocks, commodities, crypto. At most 3 signals per market and day, 60 minutes apart.
- Idea from: [MQL5, Larry Connors' RSI 2 during the day](https://www.mql5.com/en/articles/17636)

## 21. Stop hunt and return

Price takes out a high or low that many can see and closes back inside; the trade goes the other way.

- Markets: indices, stocks, commodities, crypto. At most 3 signals per market and day, 60 minutes apart.
- Idea from: Instagram reels on liquidity sweeps, order blocks and fair value gaps, among them [DhcRBy2xqsd](https://www.instagram.com/reel/DhcRBy2xqsd/)

## 22. Fair value gap

A strong move left a gap between three candles; price comes back into it for the first time and turns with the trend.

- Markets: indices, stocks, commodities, crypto. At most 3 signals per market and day, 45 minutes apart.
- Idea from: Instagram reels on liquidity sweeps, order blocks and fair value gaps, among them [DhcRBy2xqsd](https://www.instagram.com/reel/DhcRBy2xqsd/)

## 23. Order block

The last candle against a strong move that broke the structure; price comes back to it for the first time and turns.

- Markets: indices, stocks, commodities, crypto. At most 3 signals per market and day, 45 minutes apart.
- Idea from: Instagram reels on liquidity sweeps, order blocks and fair value gaps, among them [DhcRBy2xqsd](https://www.instagram.com/reel/DhcRBy2xqsd/)

## 24. Back into yesterday's value area

The market opened outside the area where 70% of yesterday's volume traded, comes back in and stays: it often crosses the area.

- Markets: indices, stocks, commodities, crypto. At most 1 signals per market and day, 60 minutes apart.
- Idea from: Instagram reels on the volume profile, among them [DgfjJNsgqtX](https://www.instagram.com/reel/DgfjJNsgqtX/)

## 25. Yesterday's busy price

Price returns to a price where much was traded yesterday and closes back out of it, in yesterday's direction.

- Markets: indices, stocks, commodities, crypto. At most 2 signals per market and day, 60 minutes apart.
- Idea from: Instagram reel [DgavO5_TTLf](https://www.instagram.com/reel/DgavO5_TTLf/) on NIFTY and volume by price

## 26. Order flow breakout

Buyers or sellers in a hurry clearly lead for five minutes and price leaves the range of the last half hour.

- Markets: indices, stocks, commodities, crypto. At most 3 signals per market and day, 45 minutes apart.
- Idea from: Instagram reels on order flow and the order book, among them [DfPjnKhNOIZ](https://www.instagram.com/reel/DfPjnKhNOIZ/)

## 27. Absorption

Many orders in a hurry on one side, but price does not move: the other side takes them all, and price turns.

- Markets: indices, stocks, commodities, crypto. At most 3 signals per market and day, 45 minutes apart.
- Idea from: Instagram reels on order flow and the order book, among them [DfPjnKhNOIZ](https://www.instagram.com/reel/DfPjnKhNOIZ/)

## 28. Pressure in the order book

Waiting orders lean clearly to one side for three minutes, and price is on the same side of the day's average.

- Markets: indices, stocks, commodities, crypto. At most 3 signals per market and day, 60 minutes apart.
- Idea from: Instagram reels on order flow and the order book, among them [DfPjnKhNOIZ](https://www.instagram.com/reel/DfPjnKhNOIZ/)

## 29. Fresh positions

Price and open interest rise together (buyers) or price falls while open interest rises (sellers).

- Markets: indices, stocks, commodities, crypto. At most 2 signals per market and day, 60 minutes apart.
- Idea from: [NiftyTrader, open interest build-up](https://www.niftytrader.in/markets/open-interest-oi-long-short-build-up-guide/), [TradingView, reading positions](https://de.tradingview.com/chart/NIFTY/JQTL8XYx-Smart-OI-Analysis-Read-Positioning-Not-Just-Numbers/)

## 30. Positions closed in a hurry

Price moves fast while open interest falls: those on the wrong side are leaving.

- Markets: indices, stocks, commodities, crypto. At most 2 signals per market and day, 60 minutes apart.
- Idea from: [NiftyTrader, open interest build-up](https://www.niftytrader.in/markets/open-interest-oi-long-short-build-up-guide/), [TradingView, reading positions](https://de.tradingview.com/chart/NIFTY/JQTL8XYx-Smart-OI-Analysis-Read-Positioning-Not-Just-Numbers/)

## 31. Break of the option wall

Price goes through the strike with the most open calls (or puts), where sellers of options have to give way.

- Markets: indices, crypto. At most 2 signals per market and day, 60 minutes apart.
- Idea from: [NiftyTrader, open interest build-up](https://www.niftytrader.in/markets/open-interest-oi-long-short-build-up-guide/), [TradingView, reading positions](https://de.tradingview.com/chart/NIFTY/JQTL8XYx-Smart-OI-Analysis-Read-Positioning-Not-Just-Numbers/)

## 32. Fresh news

A headline of the last half hour, a jump in volume, and price goes the way of the headline.

- Markets: indices, stocks, commodities, crypto. At most 1 signals per market and day, 60 minutes apart.
- Idea from: Our own: public headlines and a fixed word list

## 33. Coin flip (yardstick, not an idea)

Buys at fixed times on a side fixed by the calendar. A real idea has to beat it.

- Markets: indices, stocks, commodities, crypto. At most 3 signals per market and day, 60 minutes apart.
- Idea from: Our own yardstick
