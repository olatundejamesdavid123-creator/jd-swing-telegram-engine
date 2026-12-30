"""JD Swing Pro V2 Setup A + Continuation Telegram signal runner.

Port of the current phone monitor's live-check logic (not a full Pine execution engine).
It evaluates CLOSED 15m candles only, calculates selected HTF zones automatically,
and sends Telegram messages for candidate signals. Always verify with TradingView.
"""
import json, os, urllib.parse, urllib.request, datetime, math, time
API = "https://biquote.io/api"
TOKEN = os.environ["TELEGRAM_BOT_TOKEN"].strip()
CHAT_ID = os.environ["TELEGRAM_CHAT_ID"].strip()
ZONE_TF = os.getenv("ZONE_TF", "1h")
SYMBOLS = ["EURUSD", "GBPUSD", "USDJPY", "USDCHF", "USDCAD", "AUDUSD", "NZDUSD", "GBPJPY", "BTCUSD", "XAUUSD", "XAGUSD", os.getenv("NAS100_SYMBOL", "USTEC")]
WICK_RATIO = float(os.getenv("WICK_RATIO", "2")); LOOKBACK = int(os.getenv("SWEEP_LOOKBACK", "12"))
PIVOT = int(os.getenv("CONT_PIVOT", "3")); CONT_EXPIRY = int(os.getenv("CONT_EXPIRY", "40"))
RR_FALLBACK = float(os.getenv("RR_FALLBACK", "3")); BUFFER_TICKS = float(os.getenv("BUFFER_TICKS", "5"))
FIBS = [0.382, 0.5, 0.618]; ALLOW_BOS_RETEST = True

def get_json(url):
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "JD-Swing-Telegram-Runner/0.1"}
    )
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=25) as r:
                return json.loads(r.read().decode())
        except Exception:
            if attempt == 2:
                raise
            wait = 2 * (attempt + 1)
            print(f"[RETRY] Connection failed. Trying again in {wait}s...")
            time.sleep(wait)
def candles(symbol, interval, limit=500):
    raw=get_json(f"{API}/{urllib.parse.quote(symbol)}/ohlc?interval={interval}&limit={limit}")
    bars=[b for b in raw.get("bars",[]) if not b.get("isOpen")]
    bars.sort(key=lambda x:x.get("openTime", ""))
    return bars

def zone_engine(cs, strength=3, fvg_lookback=3):
    ph=pl=None; dt=db=st=sb=None; bull_fvg=bear_fvg=None
    for i,c in enumerate(cs):
        center=i-strength
        if center>=strength:
            hi=float(cs[center]['high']); lo=float(cs[center]['low'])
            if all(float(cs[j]['high'])<hi for j in range(center-strength,center+strength+1) if j!=center): ph=hi
            if all(float(cs[j]['low'])>lo for j in range(center-strength,center+strength+1) if j!=center): pl=lo
        if i<2: continue
        prev=cs[i-1]; cclose=float(c['close']); pclose=float(prev['close'])
        bull_bos=ph is not None and cclose>ph and pclose<=ph
        bear_bos=pl is not None and cclose<pl and pclose>=pl
        if float(c['low'])>float(cs[i-2]['high']): bull_fvg=i
        if float(c['high'])<float(cs[i-2]['low']): bear_fvg=i
        bear_recent=bear_fvg is not None and i-bear_fvg<=fvg_lookback
        bull_recent=bull_fvg is not None and i-bull_fvg<=fvg_lookback
        last_bear=next((x for x in reversed(cs[:i+1]) if float(x['close'])<float(x['open'])),None)
        last_bull=next((x for x in reversed(cs[:i+1]) if float(x['close'])>float(x['open'])),None)
        if bull_bos and bull_recent and last_bear: dt=float(last_bear['high']); db=float(last_bear['low'])
        if bear_bos and bear_recent and last_bull: st=float(last_bull['high']); sb=float(last_bull['low'])
    return dt,db,st,sb

def pivots(arr,strength,typ):
    out=[]
    for i in range(strength,len(arr)-strength):
        v=float(arr[i]['high' if typ=='H' else 'low'])
        ok=True
        for j in range(i-strength,i+strength+1):
            if j==i: continue
            x=float(arr[j]['high' if typ=='H' else 'low'])
            if (typ=='H' and x>=v) or (typ=='L' and x<=v): ok=False; break
        if ok: out.append((i,v))
    return out

def rejection(c,p):
    o,h,l,cl=map(float,(c['open'],c['high'],c['low'],c['close']))
    po,pc=float(p['open']),float(p['close']); body=max(abs(cl-o),1e-5)
    uw=h-max(o,cl); lw=min(o,cl)-l
    bull_eng=cl>o and pc<po and cl>=po and o<=pc
    bear_eng=cl<o and pc>po and cl<=po and o>=pc
    return (lw>=body*WICK_RATIO and cl>o) or bull_eng, (uw>=body*WICK_RATIO and cl<o) or bear_eng

def detect(symbol):
    m15=candles(symbol,"15m",192)
    zonebars=candles(symbol,ZONE_TF,500)
    if len(m15)<30 or len(zonebars)<30: raise RuntimeError(f"Not enough candles for {symbol}")
    # Keep latest completed bar; ignore any forming candle returned by provider.
    b,p=m15[-1],m15[-2]
    dt,db,st,sb=zone_engine(zonebars)
    bullrej,bearrej=rejection(b,p)
    prior=m15[-(LOOKBACK+1):-1]
    priorlow=min(float(x['low']) for x in prior); priorhigh=max(float(x['high']) for x in prior)
    low,high,close=float(b['low']),float(b['high']),float(b['close'])
    demand=dt is not None and db is not None and low<priorlow and close>=db and close<=dt
    supply=st is not None and sb is not None and high>priorhigh and close<=st and close>=sb
    signals=[]
    if demand and bullrej: signals.append(("BUY A",(high+low)/2,low-BUFFER_TICKS*0.00001,sb))
    if supply and bearrej: signals.append(("SELL A",(high+low)/2,high+BUFFER_TICKS*0.00001,dt))
    highs=pivots(m15,PIVOT,'H'); lows=pivots(m15,PIVOT,'L')
    bull_bos=bear_bos=None
    for i in range(max(2,PIVOT*2),len(m15)):
        hist=m15[:i+1]; hh=pivots(hist,PIVOT,'H'); ll=pivots(hist,PIVOT,'L')
        h1,h2=hh[-1:] and hh[-1],hh[-2] if len(hh)>1 else (None,None)
        l1,l2=ll[-1:] and ll[-1],ll[-2] if len(ll)>1 else (None,None)
        # assign clearly (avoid conditional tuple quirks)
        h1=hh[-1] if hh else None; h2=hh[-2] if len(hh)>1 else None
        l1=ll[-1] if ll else None; l2=ll[-2] if len(ll)>1 else None
        up=h1 and h2 and l1 and l2 and h1[1]>h2[1] and l1[1]>l2[1]
        down=h1 and h2 and l1 and l2 and h1[1]<h2[1] and l1[1]<l2[1]
        ci=float(hist[i]['close']); pi=float(hist[i-1]['close'])
        if up and ci>h1[1] and pi<=h1[1]: bull_bos=(i,h1[1],l1[1],float(hist[i]['high']))
        if down and ci<l1[1] and pi>=l1[1]: bear_bos=(i,l1[1],h1[1],float(hist[i]['low']))
    idx=len(m15)-1
    if bull_bos and idx-bull_bos[0]<=CONT_EXPIRY:
        _,level,lo,hi=bull_bos; ran=hi-lo
        fib=any(low<=hi-ran*f and close>=hi-ran*f for f in FIBS)
        ret=ALLOW_BOS_RETEST and low<=level and close>=level
        if (fib or ret) and bullrej: signals.append(("BUY CONT",close,low-BUFFER_TICKS*0.00001,sb))
    if bear_bos and idx-bear_bos[0]<=CONT_EXPIRY:
        _,level,hi,lo=bear_bos; ran=hi-lo
        fib=any(high>=lo+ran*f and close<=lo+ran*f for f in FIBS)
        ret=ALLOW_BOS_RETEST and high>=level and close<=level
        if (fib or ret) and bearrej: signals.append(("SELL CONT",close,high+BUFFER_TICKS*0.00001,dt))
    stamp=b.get('openTime','unknown')
    for side,entry,sl,zone_tp in signals:
        buy=side.startswith("BUY"); risk=entry-sl if buy else sl-entry
        if risk<=0: continue
        target=zone_tp if zone_tp is not None and ((buy and zone_tp>entry) or (not buy and zone_tp<entry)) else (entry+risk*RR_FALLBACK if buy else entry-risk*RR_FALLBACK)
        rr=(target-entry)/risk if buy else (entry-target)/risk
        key=f"{symbol}|{side}|{stamp}"
        yield {"key":key,"symbol":symbol,"side":side,"time":stamp,"entry":entry,"sl":sl,"tp":target,"rr":rr}

def send(text):
    url=f"https://api.telegram.org/bot{TOKEN}/sendMessage"
    data=urllib.parse.urlencode({"chat_id":CHAT_ID,"text":text}).encode()
    req=urllib.request.Request(url,data=data,method="POST")
    with urllib.request.urlopen(req,timeout=25) as r:
        result=json.loads(r.read().decode())
        if not result.get("ok"): raise RuntimeError("Telegram API returned failure")

def main():
    # GitHub Actions job runs once each quarter-hour. Latest closed bar signal is checked.
    # Duplicate suppression relies on a small state file committed by the workflow.
    state_path="sent_signals.json"
    try: sent=set(json.load(open(state_path,encoding="utf-8")))
    except Exception: sent=set()
    new=[]
    for symbol in SYMBOLS:
        try:
            for sig in detect(symbol):
                if sig['key'] not in sent:
                    msg=(f"JD SWING PRO V2 · CANDIDATE SIGNAL\n{sig['symbol']} · 15M\n{sig['side']}\nClosed candle: {sig['time']}\nEntry: {sig['entry']:.5f}\nSL: {sig['sl']:.5f}\nTP: {sig['tp']:.5f}\nR:R: {sig['rr']:.2f}\n\nFeed: Biquote (indicative)\nPlease verify the same symbol/time/signal in TradingView before considering a trade. This runner is a monitor port, not guaranteed Pine parity.")
                    send(msg); sent.add(sig['key']); new.append(sig)
        except Exception as e:
            print(f"[WARN] {symbol}: {e}")
    json.dump(sorted(sent)[-500:],open(state_path,"w",encoding="utf-8"),indent=2)
    print(f"Scan finished. {len(new)} new alert(s).")
if __name__=="__main__": main()
