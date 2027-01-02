# The strategies and where the ideas come from

The ideas come from public pages, videos and social media. The exact rules are our own reading of them, written in [strategies.py](../src/league/strategies.py) and [patterns.py](../src/league/patterns.py). The first 32 were fixed on 29 December 2026 before the first trade, the others later on the same evening. All stay the same for the whole test. What a page promises about its own idea ("60% success", for example) is not taken over: the live test will show it.

Every trade buys a call or a put. The stop and the target are prices of the market, not of the option. The stop is kept between 0.8 and 5 usual 5-minute candles. Indian trades are closed the same day.

Each idea runs in up to 24 forms: usual, short and long candles, four ways out (the premium lock since 1 January 2027), with and without confirmation ([variants.py](../src/league/variants.py)). Combinations of two to six ideas run as well ([combos.py](../src/league/combos.py), [deep.py](../src/league/deep.py)).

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

## 33. Engulfing candle at a level

A 5-minute candle swallows the one before right at a price that many watch: yesterday's high or low, the day's average, the 21 average.

- Markets: indices, stocks, commodities, crypto. At most 2 signals per market and day, 60 minutes apart.
- Idea from: [TradingView, gap and engulfing candle](https://in.tradingview.com/script/2TGauvfR-Scalping-Strategy-FVG-Engulfing)

## 34. Hammer and shooting star

A 15-minute candle with a long tail at the end of a move; price leaves it on the other side.

- Markets: indices, stocks, commodities, crypto. At most 2 signals per market and day, 60 minutes apart.
- Idea from: [TradingView, a test of the reversal candles in a well-known video](https://th.tradingview.com/script/RezOvAzR-Myth-Busting-E02-Quick-Flip-Scalper-PyneSys/)

## 35. Three soldiers, three crows

Three strong 5-minute candles in a row out of a quiet time.

- Markets: indices, stocks, commodities, crypto. At most 2 signals per market and day, 60 minutes apart.
- Idea from: Common chart lore, shown in countless videos and reels; no single source

## 36. Morning star, evening star

Large candle, small candle, large candle the other way, on 15 minutes at the end of a move.

- Markets: indices, stocks, commodities, crypto. At most 2 signals per market and day, 60 minutes apart.
- Idea from: Common chart lore, shown in countless videos and reels; no single source

## 37. Heikin Ashi turn

The averaged 15-minute candles change their colour after at least three of the other one, with a clean new candle.

- Markets: indices, stocks, commodities, crypto. At most 2 signals per market and day, 60 minutes apart.
- Idea from: [TradingView, Heikin Ashi strategies](https://tr.tradingview.com/scripts/search/backtest/page-26)

## 38. Open is the low, open is the high

After 15 minutes the first price is still the lowest (or highest) of the day, and price goes on.

- Markets: indices, stocks. At most 1 signals per market and day, 60 minutes apart.
- Idea from: [Kotak Securities, open high open low](https://www.kotaksecurities.com/investing-guide/intraday-trading/understand-open-high-open-low-strategy), [StockGro](https://www.stockgro.club/blogs/intraday-trading/open-high-low-strategy/)

## 39. One candle: break, return, go

High and low of the first 5-minute candle; price closes outside, comes back to the edge and turns. Target three stops.

- Markets: indices, stocks, commodities, crypto. At most 2 signals per market and day, 60 minutes apart.
- Idea from: [TradingView, one candle and retest, after a well-known video channel](https://in.tradingview.com/script/wWbiUTgx-One-Candle-5min-Retest-Strategy), [three steps at 9:30](https://in.tradingview.com/script/uX2xBOFa-Three-Step-9-30-Range-Scalping)

## 40. 9:20 breakout

Price leaves the first 5-minute candle of the day within the first hour.

- Markets: indices, stocks. At most 2 signals per market and day, 60 minutes apart.
- Idea from: [TradingView, first five minutes](https://ar.tradingview.com/scripts/5minute)

## 41. Gap fill

The market opened well away from yesterday's close, turns after the first minutes and goes back to it.

- Markets: indices, stocks. At most 1 signals per market and day, 60 minutes apart.
- Idea from: [ICFM, intraday strategies for India](https://www.icfmindia.com/blog/intraday-trading-for-beginners-in-india-2026-how-to-start-strategies-risk-management-real-market-insights)

## 42. Camarilla breakout, H4 and L4

Price goes through the outer Camarilla line of the day on the right side of the 21 average.

- Markets: indices, stocks, commodities, crypto. At most 2 signals per market and day, 60 minutes apart.
- Idea from: [LuxAlgo, breakouts of H4 and L4](https://www.luxalgo.com/library/indicator/11Of2i0P-camarilla-strategy-breakouts-of-h4-and-l4/), [TradingView, Camarilla with an average](https://in.tradingview.com/script/0Y4mi2k0-Camarilla-Pivots-20-EMA-Strategy)

## 43. Camarilla reversal, H3 and L3

In a market without a trend price touches the inner Camarilla line and turns back.

- Markets: indices, stocks, commodities, crypto. At most 2 signals per market and day, 60 minutes apart.
- Idea from: [LuxAlgo, breakouts of H4 and L4](https://www.luxalgo.com/library/indicator/11Of2i0P-camarilla-strategy-breakouts-of-h4-and-l4/), [TradingView, Camarilla with an average](https://in.tradingview.com/script/0Y4mi2k0-Camarilla-Pivots-20-EMA-Strategy)

## 44. Narrowest day of seven

Yesterday had the smallest range of seven days; price leaves the first half hour. Target three stops.

- Markets: indices, stocks, commodities, crypto. At most 2 signals per market and day, 60 minutes apart.
- Idea from: Common chart lore, shown in countless videos and reels; no single source

## 45. Golden zone, 50 to 61.8 percent

A clear move gives back half to two thirds and turns there in its old direction.

- Markets: indices, stocks, commodities, crypto. At most 2 signals per market and day, 60 minutes apart.
- Idea from: [TradingView, pullback into the golden zone](https://in.tradingview.com/script/GL00qIOc-Precision-Pullback/)

## 46. Far from the day's average price

Price went two standard deviations away from the average price of the day, comes back inside and goes home.

- Markets: indices, stocks, commodities, crypto. At most 2 signals per market and day, 60 minutes apart.
- Idea from: [TradingView, scripts on the day's average price and its bands](https://fr.tradingview.com/scripts/search/VWAP/page-26)

## 47. Bollinger band reversal

A 15-minute candle closed outside the band, the next one inside again, in a market without a trend; target is the middle.

- Markets: indices, stocks, commodities, crypto. At most 2 signals per market and day, 60 minutes apart.
- Idea from: [TradingView, built-in strategies](https://www.tradingview.com/support/folders/43000587406-built-in-strategies/)

## 48. RSI divergence

Price makes a new low, the RSI does not (or the other way round), and price turns.

- Markets: indices, stocks, commodities, crypto. At most 2 signals per market and day, 60 minutes apart.
- Idea from: [TradingView, RSI divergence](https://my.tradingview.com/scripts/search/the%20strat/page-35)

## 49. Double bottom, double top

Two lows at the same price (W) or two highs (M) on 15 minutes; price breaks the line between them.

- Markets: indices, stocks, commodities, crypto. At most 2 signals per market and day, 60 minutes apart.
- Idea from: [TradingView, chart patterns](https://in.tradingview.com/scripts/search/backtesting/page-13)

## 50. Ichimoku cross and cloud

The fast line crosses the slow line on 15 minutes and price is beyond the cloud.

- Markets: indices, stocks, commodities, crypto. At most 2 signals per market and day, 60 minutes apart.
- Idea from: [TradingView, Ichimoku strategies](https://in.tradingview.com/scripts/search/the%20strat/page-32)

## 51. Parabolic SAR

The parabolic stop of 15 minutes jumps to the other side, on the right side of the 200 average of 5 minutes.

- Markets: indices, stocks, commodities, crypto. At most 2 signals per market and day, 60 minutes apart.
- Idea from: [TradingView, built-in strategies](https://www.tradingview.com/support/folders/43000587406-built-in-strategies/)

## 52. ADX and directional movement

The buyers' line crosses the sellers' line on 15 minutes while the ADX is above 20 and rises.

- Markets: indices, stocks, commodities, crypto. At most 2 signals per market and day, 60 minutes apart.
- Idea from: [TradingView, momentum and trend indicators](https://br.tradingview.com/scripts/search/Trailing%20stop/page-7)

## 53. Stochastic turn in a trend

The stochastic of 14 candles leaves its extreme in the direction of the trend of 15 minutes and one hour.

- Markets: indices, stocks, commodities, crypto. At most 2 signals per market and day, 60 minutes apart.
- Idea from: Common chart lore, shown in countless videos and reels; no single source

## 54. Pullback to the 21 average

The 9, 21 and 50 averages lie in order; price dips to the 21 average and turns.

- Markets: indices, stocks, commodities, crypto. At most 2 signals per market and day, 60 minutes apart.
- Idea from: [Algoram, option buying setups](https://algoram.in/blog/nifty-options-buying-strategy.html)

## 55. Keltner channel breakout

Price leaves the channel of two usual 15-minute candles around the 21 average, in the direction of the hour.

- Markets: indices, stocks, commodities, crypto. At most 2 signals per market and day, 60 minutes apart.
- Idea from: [TradingView, built-in strategies](https://www.tradingview.com/support/folders/43000587406-built-in-strategies/)

## 56. 50 and 200 average cross

The 50 average crosses the 200 average on 5-minute candles.

- Markets: indices, stocks, commodities, crypto. At most 1 signals per market and day, 60 minutes apart.
- Idea from: [Forex Geek, popular TradingView strategies](https://theforexgeek.com/best-tradingview-strategies/)

## 57. Round number

Price goes through a round number that everybody sees, with buyers (or sellers) in a hurry.

- Markets: indices, stocks, commodities, crypto. At most 2 signals per market and day, 60 minutes apart.
- Idea from: Common chart lore, shown in countless videos and reels; no single source

## 58. London takes the Asian range

In the early hours of London price takes out the high or low of the Asian morning and comes back inside.

- Markets: commodities, crypto. At most 1 signals per market and day, 60 minutes apart.
- Idea from: Instagram reel [Dhac8VRxd8Z](https://www.instagram.com/reel/Dhac8VRxd8Z/) on trading sessions

## 59. Change of character

After falling highs and lows price breaks the last high (or the other way round): the structure turns.

- Markets: indices, stocks, commodities, crypto. At most 2 signals per market and day, 60 minutes apart.
- Idea from: Instagram reels on liquidity sweeps, order blocks and fair value gaps, among them [DhcRBy2xqsd](https://www.instagram.com/reel/DhcRBy2xqsd/)

## 60. Outside candle

A 15-minute candle is larger than the one before on both sides; price goes on in the direction it closed.

- Markets: indices, stocks, commodities, crypto. At most 2 signals per market and day, 60 minutes apart.
- Idea from: [TradingView, built-in strategies](https://www.tradingview.com/support/folders/43000587406-built-in-strategies/)

## 61. Breakout after lunch

Price leaves the quiet range of 12:00 to 13:30 in the last two hours.

- Markets: indices, stocks. At most 1 signals per market and day, 60 minutes apart.
- Idea from: [ICFM, five option setups](https://www.icfmindia.com/blog/master-intraday-options-trading-5-winning-strategies-for-consistent-profits) (buying after 1 PM); ours is used on every day, not only on expiry days

## 62. Volume climax

A huge 5-minute candle with three times the usual volume at a new extreme; price then gives back half of it.

- Markets: indices, stocks, commodities, crypto. At most 2 signals per market and day, 60 minutes apart.
- Idea from: Common chart lore, shown in countless videos and reels; no single source

## 63. Flag

A strong move, a short rest that gives back little, and price leaves the rest in the old direction.

- Markets: indices, stocks, commodities, crypto. At most 2 signals per market and day, 60 minutes apart.
- Idea from: [TradingView, chart patterns](https://in.tradingview.com/scripts/search/backtesting/page-13)

## 64. Day's average price won back

After fifty minutes on one side price goes through the average price of the day with volume.

- Markets: indices, stocks, commodities, crypto. At most 2 signals per market and day, 60 minutes apart.
- Idea from: [Bank Nifty intraday setup](https://bankniftyoptions.com/artigos/banknifty-intraday-setup)

## 65. Box theory

Yesterday's high and low are a box: buy where price turns near the bottom, sell where it turns near the top, nothing in the middle.

- Markets: indices, stocks, commodities, crypto. At most 2 signals per market and day, 60 minutes apart.
- Idea from: Instagram reel by the.rumers: [box theory, watched](https://www.instagram.com/reel/DWDUW26DYbZ/)

## 66. Half of yesterday's candle

Price takes out yesterday's high or low, stays back inside for three candles, and goes to the middle of yesterday's range.

- Markets: indices, stocks, commodities, crypto. At most 1 signals per market and day, 60 minutes apart.
- Idea from: Instagram reel by decodingnq: [half of the daily candle](https://www.instagram.com/reel/DgNKirXPQwD/)

## 67. Busiest price of the last move

Volume by price over the last strong move; price comes back to the busiest price of that move and turns.

- Markets: indices, stocks, commodities, crypto. At most 2 signals per market and day, 60 minutes apart.
- Idea from: Instagram reel by keshav_trades: [volume profile over the last move, watched](https://www.instagram.com/reel/DdjiFRLzTgs/)

## 68. Pivot break on the right side of the average

Above the day's average price only up, below only down; enter when price crosses the next pivot, target the pivot after that.

- Markets: indices, stocks, commodities, crypto. At most 2 signals per market and day, 60 minutes apart.
- Idea from: Instagram reel by wisestockresearch: [average price and pivots](https://www.instagram.com/reel/DXYtuk1ki4C/)

## 69. Market breadth, then breakout

Most stocks go the same way, this one is already one to four percent up (or down), and it leaves its first 15 minutes.

- Markets: stocks. At most 1 signals per market and day, 60 minutes apart.
- Idea from: Instagram reel by learningstock__: [breadth, active stocks, breakout](https://www.instagram.com/reel/DgaB7EITVc6/)

## 70. Rest on the 9 and 21 averages

Price rests for at least three small candles on the right side of both averages, then leaves the rest.

- Markets: indices, stocks, commodities, crypto. At most 2 signals per market and day, 60 minutes apart.
- Idea from: Instagram reel by tradexpavan: [rest on two averages](https://www.instagram.com/reel/DfRpzxbI7sF/)

## 71. First candle with a gap

Price leaves the first 5-minute candle with a gap between three candles, returns into the gap, and a candle swallows the one before. Target three stops.

- Markets: indices, stocks, commodities, crypto. At most 1 signals per market and day, 60 minutes apart.
- Idea from: Instagram reel by tradinggaintg: [first candle rule](https://www.instagram.com/reel/DgkQpd7B_O7/)

## 72. Yesterday's lower high

Yesterday's high was below the high of the day before: price often visits yesterday's low (and the other way round).

- Markets: indices, stocks, commodities, crypto. At most 1 signals per market and day, 60 minutes apart.
- Idea from: Instagram reel by mohitlamba._: [situations after Tom Hougaard](https://www.instagram.com/reel/DSkhuEIjKPq/)

## 73. Heavier side of the option chain

Open puts at the price and three strikes above against open calls at the price and three strikes below: the trade goes with those who sold more. Not on the day the options end.

- Markets: indices, crypto. At most 2 signals per market and day, 60 minutes apart.
- Idea from: Instagram reel by mohitlamba._: [option chain close to the price](https://www.instagram.com/reel/DSaAkECjPxh/)

## 74. Averages, ADX, RSI and volume together

The 9 average is beyond the 21 average, the ADX is above 25, the RSI beyond 55 (or below 45) and volume is high, for the first time.

- Markets: indices, stocks, commodities, crypto. At most 2 signals per market and day, 120 minutes apart.
- Idea from: Instagram reel by pankaj.kumar0001: [averages, ADX, RSI, volume](https://www.instagram.com/reel/DYMwwVqjuSB/)

## 75. Daily candle: sweep, shift, gap

Price takes out yesterday's high or low, turns with a strong move that leaves a gap, and returns into that gap.

- Markets: indices, stocks, commodities, crypto. At most 1 signals per market and day, 60 minutes apart.
- Idea from: Instagram reel by 1minscalping: [daily candle, sweep, shift, gap](https://www.instagram.com/reel/DYuLAARy-60/)

## 76. Supertrend touch with the 200 average

Price is on the right side of the 200 average, comes back to the supertrend line and turns there.

- Markets: indices, stocks, commodities, crypto. At most 2 signals per market and day, 60 minutes apart.
- Idea from: Instagram reel by prajwaltrades01: [supertrend and 200 average, watched](https://www.instagram.com/reel/DWIwoufkey4/)

## 77. Break of structure, then return

Price closed beyond the last high (or low) in a trend; do not follow the break, wait for the return to that level.

- Markets: indices, stocks, commodities, crypto. At most 2 signals per market and day, 60 minutes apart.
- Idea from: Instagram reel by wong.wft: [break of structure and return](https://www.instagram.com/reel/Deo-uhczkrF/)

## 78. Line touched often: where is the volume?

A price is touched at least three times. If most of the volume has moved up to just below it, follow the break. If the volume stayed far away, the break is fake: go back to where the volume is. Added on 31 December 2026.

- Markets: indices, stocks, commodities, crypto. At most 2 signals per market and day, 60 minutes apart.
- Idea from: Instagram reel by challengedesk: [break or fake](https://www.instagram.com/reel/Dhlb9F7u-hO/)

## 79. Turn at the option wall

The strike with the most open calls is a ceiling, the one with the most open puts a floor: price touches it, sellers of options do not leave, and price turns. Added on 31 December 2026. The break of the same wall is idea "Break of the option wall", in the test since the beginning.

- Markets: indices, crypto. At most 2 signals per market and day, 60 minutes apart.
- Idea from: Instagram reel by tradewithkiru: [support and resistance from the option chain](https://www.instagram.com/reel/DhnO0nig3hx/)

## 80. Trend line break

A line over falling highs (or under rising lows) was touched at least three times; price breaks it with volume.

- Markets: indices, stocks, commodities, crypto. At most 2 signals per market and day, 60 minutes apart. Added on 31 December 2026.
- Idea from: [TrendSpider, trading trend lines with chart patterns](https://trendspider.com/learning-center/chart-pattern-trendline-trading-strategies/); [TradeZero, the three entries of a breakout](https://tradezero.com/en-nl/blog/the-anatomy-of-a-high-probability-breakout)

## 81. Third touch of the trend line

In a trend price comes back to the line under its lows (or over its highs) for the third time and turns there.

- Markets: indices, stocks, commodities, crypto. At most 2 signals per market and day, 60 minutes apart. Added on 31 December 2026.
- Idea from: [TrendSpider, trading trend lines with chart patterns](https://trendspider.com/learning-center/chart-pattern-trendline-trading-strategies/); [TradeZero, the three entries of a breakout](https://tradezero.com/en-nl/blog/the-anatomy-of-a-high-probability-breakout)

## 82. Triangle

Lower highs and higher lows run together; price leaves the triangle on one side. The target is its height.

- Markets: indices, stocks, commodities, crypto. At most 2 signals per market and day, 60 minutes apart. Added on 31 December 2026.
- Idea from: [Trade Ideas, rules for chart patterns](https://www.trade-ideas.com/learning-center/trading-strategies/chart-pattern-trading-strategies/); [Dhan, intraday chart patterns](https://dhan.co/blog/intraday-trading/intraday-trading-chart-patterns.md); [Investing.com, stop and measured target](https://www.investing.com/academy/analysis/using-technical-patterns-for-trading)

## 83. Wedge

Both lines rise and run together: price is tired and breaks down (or both fall, and it breaks up).

- Markets: indices, stocks, commodities, crypto. At most 2 signals per market and day, 60 minutes apart. Added on 31 December 2026.
- Idea from: [Trade Ideas, rules for chart patterns](https://www.trade-ideas.com/learning-center/trading-strategies/chart-pattern-trading-strategies/); [Dhan, intraday chart patterns](https://dhan.co/blog/intraday-trading/intraday-trading-chart-patterns.md); [Investing.com, stop and measured target](https://www.investing.com/academy/analysis/using-technical-patterns-for-trading)

## 84. Head and shoulders

Three highs, the middle one the highest (or three lows upside down); price breaks the line under them. The target is the height of the head.

- Markets: indices, stocks, commodities, crypto. At most 2 signals per market and day, 60 minutes apart. Added on 31 December 2026.
- Idea from: [Trade Ideas, rules for chart patterns](https://www.trade-ideas.com/learning-center/trading-strategies/chart-pattern-trading-strategies/); [Dhan, intraday chart patterns](https://dhan.co/blog/intraday-trading/intraday-trading-chart-patterns.md); [Investing.com, stop and measured target](https://www.investing.com/academy/analysis/using-technical-patterns-for-trading)

## 85. Cup and handle

A long rounded dip back to the old high, a small rest, and price leaves the high behind (or the same upside down).

- Markets: indices, stocks, commodities, crypto. At most 1 signals per market and day, 60 minutes apart. Added on 31 December 2026.
- Idea from: [Trade Ideas, rules for chart patterns](https://www.trade-ideas.com/learning-center/trading-strategies/chart-pattern-trading-strategies/); [Dhan, intraday chart patterns](https://dhan.co/blog/intraday-trading/intraday-trading-chart-patterns.md); [Investing.com, stop and measured target](https://www.investing.com/academy/analysis/using-technical-patterns-for-trading)

## 86. Narrower and narrower

Three rests under the same high, each much smaller than the one before, with falling volume; then price breaks out with volume.

- Markets: indices, stocks, commodities, crypto. At most 1 signals per market and day, 60 minutes apart. Added on 31 December 2026.
- Idea from: [TradingView, breakout from a zone that gets narrower](https://th.tradingview.com/chart/GOLD/k9Ocnlg8-Intra-Day-Strategies-Part-2-Breakout-Momentum)

## 87. Candle range: sweep and other side

One hour sets a range, the next takes out one end and closes back inside, the third often goes to the other end.

- Markets: indices, stocks, commodities, crypto. At most 2 signals per market and day, 60 minutes apart. Added on 31 December 2026.
- Idea from: [Quantum Algo, the three-candle model](https://www.quantum-algo.com/blog/guides/candle-range-theory-crt/); [El Trader Financiado, rules and data](https://www.eltraderfinanciado.com/en/blog/crt-trading), which says that nobody has published proof that it works on short candles

## 88. Silver bullet hours

Only 3 to 4, 10 to 11 AM and 2 to 3 PM New York time: price takes out a high or low, turns so fast that it leaves a gap, and goes on.

- Markets: commodities, crypto. At most 2 signals per market and day, 60 minutes apart. Added on 31 December 2026.
- Idea from: [TradingView, Silver Bullet by GBB](https://www.tradingview.com/script/teL2dDvS/), whose own test found nothing special about these hours; [TMGM, times and rules](https://www.tmgm.com/en/academy/trading-academy/silver-bullet-strategy)

## 89. Gap that failed

A gap left by a fall is closed by a strong candle through it: it now holds from below. Price returns to it once and goes on (or upside down).

- Markets: indices, stocks, commodities, crypto. At most 2 signals per market and day, 45 minutes apart. Added on 31 December 2026.
- Idea from: [TradingView, guide to ICT concepts](https://in.tradingview.com/chart/BTCUSDT.P/XrrOfC4G-Mastering-ICT-Concepts-The-Ultimate-Trading-Strategy-Guide)

## 90. Breaker block

The last rise before a fall was broken from below: that candle now holds. Price returns to it once and goes on (or upside down).

- Markets: indices, stocks, commodities, crypto. At most 2 signals per market and day, 45 minutes apart. Added on 31 December 2026.
- Idea from: [TradingView, guide to ICT concepts](https://in.tradingview.com/chart/BTCUSDT.P/XrrOfC4G-Mastering-ICT-Concepts-The-Ultimate-Trading-Strategy-Guide)

## 91. Two markets disagree

Two markets that move together: one makes a new low, the other does not follow, and price turns (or the same at a high).

- Markets: indices, commodities, crypto. At most 2 signals per market and day, 60 minutes apart. Added on 31 December 2026.
- Idea from: [TradingView, SMT divergence engine](https://in.tradingview.com/script/jPlj9ENX-SMT-Divergence-Engine/); [TradingView, what is SMT divergence](https://www.tradingview.com/ideas/smartmoneydivergence)

## 92. Two markets break out together

Two markets that move together leave the range of their last hour in the same minutes.

- Markets: indices, commodities, crypto. At most 2 signals per market and day, 60 minutes apart. Added on 31 December 2026.
- Idea from: [TradingView, SMT divergence engine](https://in.tradingview.com/script/jPlj9ENX-SMT-Divergence-Engine/); [TradingView, what is SMT divergence](https://www.tradingview.com/ideas/smartmoneydivergence)

## 93. 9 and 15 averages at an angle

Both averages rise steeply; a candle dips to them and closes strong; buy above that candle (or upside down). Target two stops.

- Markets: indices, stocks, commodities, crypto. At most 2 signals per market and day, 60 minutes apart. Added on 31 December 2026.
- Idea from: [Scribd, 9 and 15 average setting](https://www.scribd.com/document/696030774/9-15-EMA); [TradingView, 9 and 15 averages for NIFTY and Bank NIFTY](https://th.tradingview.com/script/KOaQG8mK-ITM-EMA-Scalper-9-15-Dual-Index-Confirmation)

## 94. First hour breakout

The first hour was narrow; price leaves it on the right side of the day's average price. The target is the size of that hour.

- Markets: indices, stocks, commodities, crypto. At most 1 signals per market and day, 60 minutes apart. Added on 31 December 2026.
- Idea from: [TradingView, first hour breakout with the average price](https://de.tradingview.com/script/yc6JyC1T-Initial-Balance-Breakout-samjNQ-v3/); [TradingView, opening ranges and failed breakouts](https://in.tradingview.com/scripts/search/high%20low/page-19)

## 95. Opening trap

Price leaves the range of the first 15 minutes, does not get far and comes back inside: those who followed are caught. The trade goes to the other side.

- Markets: indices, stocks, commodities, crypto. At most 1 signals per market and day, 60 minutes apart. Added on 31 December 2026.
- Idea from: [TradingView, first hour breakout with the average price](https://de.tradingview.com/script/yc6JyC1T-Initial-Balance-Breakout-samjNQ-v3/); [TradingView, opening ranges and failed breakouts](https://in.tradingview.com/scripts/search/high%20low/page-19)

## 96. Order flow does not confirm

Price makes a new low, but fewer sellers were in a hurry than at the last one (or the same at a high), and price turns.

- Markets: indices, stocks, commodities, crypto. At most 2 signals per market and day, 60 minutes apart. Added on 31 December 2026.
- Idea from: [NexusFi, delta divergence](https://nexusfi.com/a/market-structure/delta-divergence-futures-trading)

## 97. Fast lane between busy prices

Yesterday little was traded between two busy prices; price leaves one of them and often runs quickly to the next.

- Markets: indices, stocks, commodities, crypto. At most 2 signals per market and day, 60 minutes apart. Added on 31 December 2026.
- Idea from: [ATAS, busy and thin prices in the volume profile](https://atas.net/blog/volume-profile-strategy-nq-futures/)

## 98. Flush and turn

Price runs fast, many positions are closed by force at the same time, then it turns: nobody is left to push it further.

- Markets: indices, stocks, crypto. At most 2 signals per market and day, 60 minutes apart. Added on 31 December 2026.
- Idea from: A common idea among crypto traders, in our own rules. Background on positions that are too crowded: [Ledger Academy](https://www.ledger.com/academy/topics/economics-and-regulation/cme-gap-funding-rates)

## 99. Expiry day, last hours

On the day options end, price leaves the range of the last hour and a half in the afternoon while sellers of options give up. We buy the options of the next date.

- Markets: indices, crypto. At most 1 signals per market and day, 60 minutes apart. Added on 31 December 2026.
- Idea from: [Sahi, expiry day playbook](https://www.sahi.com/blogs/nifty-expiry-day-strategies-scalping-guide); [TradingView, expiry day](https://in.tradingview.com/ideas/expirydaystrategy)

## 100. Pull of max pain

On the day options end, price often drifts to the strike where all options together pay the least.

- Markets: indices, crypto. At most 1 signals per market and day, 60 minutes apart. Added on 31 December 2026.
- Idea from: [Sahi, expiry day playbook](https://www.sahi.com/blogs/nifty-expiry-day-strategies-scalping-guide); [TradingView, expiry day](https://in.tradingview.com/ideas/expirydaystrategy)

## 101. Leader at 11:15

Two hours after the open the noise of the morning is over: buy calls on the five stocks that are up most since the open, never puts.

- Markets: stocks. At most 1 signals per market and day, 60 minutes apart. Added on 1 January 2027.
- Idea from: Kirubakaran Rajendran (tradewithkiru), [Intraday Trend Following Strategy](https://www.linkedin.com/pulse/intraday-trend-following-strategy-kirubakaran-rajendran), 2020. Only the excerpt in the web search was open to us: only long, entry at the close of 11:15, stop at the day's open, out by 3:20 PM. How he picks the stocks was not shown, so "the five that are up most" is our own choice.
- Different from his rule: his stop at the day's open is often too far away for an option in a ₹50,000 account, so ours is at most 1.5 usual 15-minute candles away. Target three stops. Closed at 3:15 PM like all stock options here.

## 102. Sudden move with open interest

Price suddenly runs and leaves the range of the last 15 minutes, with the trend, with no open gap zone and no strike with many or many new open options close in front. No fixed target: once the gain is as large as the risk, two thirds of the best gain are kept.

- Markets: indices, stocks, commodities, crypto. At most 6 signals per market and day, 15 minutes apart. Added on 1 January 2027.
- Idea from: the owner of this test, from his own NIFTY chart of 29 December to 1 January with 14 marked moves, his gap zones, and his experience that a good gain was lost again while he waited for the target.
- **Start:** at least 0.8 usual 5-minute candles in three minutes, beyond the high or low of the 15 minutes before. The 9 average is beyond the 21 average on 15-minute candles, and price is on the right side of the day's average price.
- **Gap zones** (5-minute candles, a gap of more than 0.15 of a usual candle that no candle has closed beyond): none closer than one candle in front of price.
- **Open interest by strike,** read live (every 15 seconds for indices, commodities, crypto and stocks that begin to move, every 3 minutes for the other stocks; the exchange itself gives new numbers only every one to three minutes): the strike in front with the most open calls (puts on the way down) and the one where most were added today must both be more than three candles away. What calls and puts did in the last ten minutes is written down with each trade, but decides nothing.
- **Way out:** stop at 1.5 usual candles. No fixed target. Once the option could be sold with a gain as large as the planned loss, it is sold as soon as a third of the best gain is gone. At the latest after two hours.
- How it did on old prices: [CHANGES.md](CHANGES.md).

## 103. Fall, box, gap: buy the return

After a strong fall (or rise) along a line price rests in a narrow box for at least two hours; a strong 15-minute candle breaks out against the fall and leaves a gap. Bought is the first return into that gap. Stop behind the box, target: the next open gap zone.

- Markets: indices, stocks, commodities, crypto. At most 2 signals per market and day, 60 minutes apart. Added on 2 January 2027.
- Idea from: the owner of this test, his NIFTY chart of 30 and 31 December 2026 ("trend line, gap, consolidation").
- **Fall:** at least four usual 15-minute candles from the last high to the top of the box. **Box:** at least eight candles within three usual candles. **Breakout:** a body of at least 0.8 of a usual candle that closes beyond the box; the gap is at least a tenth of a usual candle. The return must come within four hours on the same day. Without a gap zone in front the target is two stops; if the zone is nearer than 1.2 stops, nothing is bought.
- How it did on old prices: [CHANGES.md](CHANGES.md).

## 104. Out of the usual range

NIFTY is usually only so far from its open at each time of the day. Every half hour: if it is further away than on the last 14 days and on that side of the day's average price, buy in that direction and hold, if possible until the close.

- Markets: NIFTY only. At most 2 signals per day. Added on 2 January 2027.
- Idea from: Zarattini, Aziz and Barbon, [Beat the Market: An Effective Intraday Momentum Strategy for S&P500 ETF (SPY)](https://www.alexandria.unisg.ch/handle/20.500.14171/122124), 2024, for an American index fund.
- **Usual range:** the higher (lower) of today's open and yesterday's close, plus (minus) the average distance from the open at this time of the day over the last 14 days.
- **Different from the paper:** they move the stop every half hour and size the trade by volatility. Ours has one stop, back at the edge of the range or the average price, at least 3 and at most 8 usual 5-minute candles away, and a target of three stops. The other three ways out run beside it as for every idea.
- How it did on old prices: [CHANGES.md](CHANGES.md).

## 105. Nearly all stocks go one way

In a 5-minute candle that has just ended, at least 85 percent of the thirty largest stocks went the same way, and NIFTY is on that side of its open: it often goes on.

- Markets: NIFTY only. At most 3 signals per day. Added on 2 January 2027.
- Idea from: a reel of option_x_ ("new model"), in a screen recording sent by the owner. He speaks of 80 to 90 percent and of two cases: the break goes on, or the day turns. Only the first case held on old prices, so only that is used.
- **Stop:** behind the candle, at least 1.5 and at most 5 usual 5-minute candles away. Target: three stops, otherwise the close. He names neither.
- How it did on old prices: [CHANGES.md](CHANGES.md).

## 106. Coin flip (yardstick, not an idea)

Buys at fixed times on a side fixed by the calendar. A real idea has to beat it.

- Markets: indices, stocks, commodities, crypto. At most 3 signals per market and day, 60 minutes apart.
- Idea from: Our own yardstick

## Looked at and left out

- **CME gap of Bitcoin:** the futures exchange in Chicago no longer closes at the weekend for Bitcoin, so there is no new gap each week ([Ledger Academy](https://www.ledger.com/academy/topics/economics-and-regulation/cme-gap-funding-rates)).
- **Selling straddles, strangles and spreads:** this test only buys options. Selling them can lose far more than was paid.
- **Option chain guide by anuvamshishetty** ([Instagram post](https://www.instagram.com/p/DhpWd5JDpRc/), four pictures, sent by the owner on 1 January 2027): premium and open interest together (buildup, unwinding, covering), the put-call ratio, max pain. Max pain and the heavier side of the chain are ideas 100 and 73. The rest was tested and brought nothing, see [CHANGES.md](CHANGES.md).
- **tradewithkiru (Kirubakaran Rajendran), looked at on 1 January 2027** through his [website and blog](https://www.kirubakaranrajendran.com/blog/), because Instagram asks programs not to read his profile. Most of what he trades is **selling** options (straddles at 9:16 or 9:20, iron condors, Bitcoin options of the day), which this test does not do. His filter for trending and sideways markets, the [Kaufman efficiency ratio](https://www.kirubakaranrajendran.com/blog/kaufman-efficiency-ratio-trending-sideways-markets/), is the same measure that our idea "Clean momentum" uses since the first day. Buying the biggest loser of the day and selling it tomorrow needs a night, and this test closes Indian trades the same day.
- **Screen recording with 21 reels and 2 pictures, sent by the owner on 2 January 2027.** This time the speech was written down and read as well (Tamil, Hindi, English). One new idea: number 105. The others:
  - Already here: stop behind the sweep (be_a_tradee), sweep, shift and gap (boomingbulls, zoom_trader), order block with five checks (palaktrades) or three (trade_with__ar5), golden zone after a change of character (trading_school__tamil), absorption (option_x_, orderflowfx_, aditya.trades18, dr1bex), equal highs taken out (dhruvtradess), levels and retest (trading.bf, traderstockup), price swings (tradeewithflow), what the footprint shows (orderflowtradess).
  - Tested and left out: "premium range, 25 points every day" (optionmentortamil), "line of balance" (strikepulse.in), "50 points in the money" (ott_option_tamil), "order block or gap, the third candle decides" (the_disciplined_trader_2026). Results: [CHANGES.md](CHANGES.md).
  - No rule given: math_trade_hub and alextrades.nq show a tool of their own.
  - ronequant ranks the tools of order flow: the picture of waiting orders last, because most are cancelled, and the hedging of option sellers first. That fits what was seen here: waiting orders help for seconds only.
- **14 reels sent by the owner on 2 January 2027** (pictures, captions and text on the screen; the sound could not be heard). Nothing new to add:
  - [oskar.vollmer](https://www.instagram.com/reel/DhqKWMEgTwz/), [harlan.trades](https://www.instagram.com/reel/DgEH4L6gGdA/): zone at the busiest price of a move. Already here as "Busiest price of the last move".
  - [sonnyslyfe](https://www.instagram.com/reel/DhqEsXvIVAU/): sweep, change of character, gap. All already here.
  - [imelcapitanx](https://www.instagram.com/reel/DbUGaVAtQDU/): a robot for trends and one for returns to the average. No rule is shown.
  - Ten of vigneshchartlogic: round numbers and strikes with much open interest, a five-minute break, and the footprint chart. The parts are here (order flow, absorption, option wall, round number, false break). His claim that a trap with the orders behind it turns was tested on Bitcoin and Ether with real buyers and sellers from 2022 to November 2026: it did not turn, price went on in the direction of the break by 0.13 to 0.21 of a usual candle, less than the costs.
- **Same-day "hero zero" options:** the options that end the same day lose most of their value in hours. Idea "Expiry day, last hours" follows the same move with options of the next date.
- **Reels that promise 87% or 92% winners** without showing a rule: there is nothing to test.
- **Instagram's topic pages:** Instagram asks programs not to read them. Reels that the owner sends are looked at one by one.
