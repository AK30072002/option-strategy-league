import gzip,json,time,urllib.request,collections,datetime as d
from urllib.parse import quote
H={"User-Agent":"Mozilla/5.0 option-strategy-league","Accept":"application/json"}
def get(u,raw=False):
    try:
        with urllib.request.urlopen(urllib.request.Request(u,headers=H),timeout=30) as f:
            b=f.read(); return b if raw else json.loads(b)
    except Exception as x:
        return {"error":f"{type(x).__name__} {x} {getattr(x,'read',lambda:b'')()[:200]}"}
A="https://assets.upstox.com/market-quote/instruments/exchange/"
now=time.time()*1000
R={}
for ex in ("NSE","BSE","MCX"):
    b=get(A+ex+".json.gz",True)
    if isinstance(b,dict): print(ex,b); continue
    R[ex]=json.loads(gzip.decompress(b)); print(ex,len(R[ex]),collections.Counter((r.get('segment'),r.get('instrument_type')) for r in R[ex]).most_common(12))
fo=[r for r in R["NSE"] if r["segment"]=="NSE_FO" and r["instrument_type"] in("CE","PE")]
und=collections.Counter(r["underlying_symbol"] for r in fo); print("NSE underlyings",len(und),sorted(und)[:300])
print(fo[0]); print([r for r in R["NSE"] if r["segment"]=="NSE_FO" and r["instrument_type"]=="FUT"][0])
for u in ("NIFTY","BANKNIFTY","FINNIFTY","MIDCPNIFTY","NIFTYNXT50","RELIANCE"): print(u,sorted({str(d.date.fromtimestamp(r["expiry"]/1000)) for r in fo if r["underlying_symbol"]==u})[:6],{r["lot_size"] for r in fo if r["underlying_symbol"]==u},{r["underlying_key"] for r in fo if r["underlying_symbol"]==u})
b=[r for r in R["BSE"] if r["segment"]=="BSE_FO" and r["instrument_type"] in("CE","PE")]; print("BSE",collections.Counter(r["underlying_symbol"] for r in b).most_common(5)); print(b[0])
m=[r for r in R["MCX"] if r["instrument_type"] in("CE","PE")]; print("MCX options",collections.Counter((r.get("underlying_symbol"),r["lot_size"],r.get("qty_multiplier")) for r in m).most_common(40)); print(m[0])
mf=[r for r in R["MCX"] if r["instrument_type"]=="FUT"]; print("MCX futures",[(r["trading_symbol"],r["lot_size"],r["instrument_key"]) for r in sorted(mf,key=lambda r:r["expiry"]) if any(k in r["trading_symbol"] for k in("CRUDE","NATURAL","NATGAS","GOLD","SILVER"))][:40])
for u in ("CRUDEOIL","CRUDEOILM","NATURALGAS","NATGASMINI","GOLDM","SILVERM"):
    x=[r for r in m if r.get("underlying_symbol")==u]; print(u,sorted({str(d.date.fromtimestamp(r["expiry"]/1000)) for r in x})[:4],{r["underlying_key"] for r in x},len(x))
U="https://api.upstox.com/v3/historical-candle/"
t=str(d.date.today()); y=str(d.date.today()-d.timedelta(days=6))
cr=min((r for r in mf if r["trading_symbol"].startswith("CRUDEOIL FUT") and r["expiry"]>now),key=lambda r:r["expiry"],default=None)
keys=["NSE_INDEX|Nifty Bank","NSE_INDEX|Nifty Fin Service","BSE_INDEX|SENSEX","NSE_EQ|INE002A01018"]+([cr["instrument_key"]] if cr else [])
nf=min((r for r in R["NSE"] if r["segment"]=="NSE_FO" and r["instrument_type"]=="FUT" and r["underlying_symbol"]=="NIFTY" and r["expiry"]>now),key=lambda r:r["expiry"]); keys.append(nf["instrument_key"])
for k in keys:
    q=quote(k,safe="")
    for u in (U+f"{q}/minutes/1/{t}/{y}",U+f"intraday/{q}/minutes/1"):
        r=get(u); c=(r.get("data") or {}).get("candles") or []; print(k,"hist" if "intraday" not in u else "today",len(c),c[:1],c[-1:],r.get("error"))
D="https://api.india.delta.exchange"
for a in ("BTC","ETH"):
    r=get(D+f"/v2/tickers?contract_types=call_options,put_options&underlying_asset_symbols={a}"); x=r.get("result") or []; print(a,"options",len(x),r.get("error")); 
    if x: print(json.dumps(x[len(x)//2])[:1500]); print(sorted({s["symbol"].split("-")[-1] for s in x}))
    p=get(D+f"/v2/products/{a}USD"); print(json.dumps(p)[:700])
p=get(D+"/v2/products?contract_types=call_options&states=live&page_size=100"); x=p.get("result") or []; print(collections.Counter(q["underlying_asset"]["symbol"] for q in x)); 
print({q["underlying_asset"]["symbol"]:(q["contract_value"],q["tick_size"],q["taker_commission_rate"]) for q in x})
r=get(D+"/v2/tickers?contract_types=perpetual_futures"); print([(q["symbol"],q.get("oi"),q.get("turnover_usd")) for q in (r.get("result") or []) if q["symbol"] in("BTCUSD","ETHUSD")])
for n,u in (("binance","https://data-api.binance.vision/api/v3/klines?symbol=ETHUSDT&interval=1m&limit=3"),("bybit book","https://api.bybit.com/v5/market/orderbook?category=linear&symbol=ETHUSDT&limit=50"),("delta book",D+"/v2/l2orderbook/ETHUSD")): print(n,json.dumps(get(u))[:300])
