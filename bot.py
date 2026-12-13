# V7 FINAL - NIFTY + BANKNIFTY Intraday OR + VIX + News + FII/DII
# Yahoo Only - No Upstox - No Gift Nifty - No Scanner
import yfinance as yf
import requests
import os
from datetime import datetime, timedelta

TELEGRAM_TOKEN = os.environ.get("TELEGRAM_TOKEN")
TELEGRAM_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID")

def send_msg(text):
    if not TELEGRAM_TOKEN:
        print(text)
        return
    try:
        requests.post(
            f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage",
            json={"chat_id": TELEGRAM_CHAT_ID, "text": text, "parse_mode": "Markdown"},
            timeout=20
        )
    except Exception as e:
        print("Send fail:", e)

def get_fii_dii():
    # V7 - Try NSE API with session, else fallback
    try:
        s = requests.Session()
        s.headers.update({"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36", "Accept": "application/json", "Referer": "https://www.nseindia.com/"})
        s.get("https://www.nseindia.com", timeout=10)
        r = s.get("https://www.nseindia.com/api/fiidiiTradeReco", timeout=15)
        if r.status_code == 200:
            rows = r.json().get("data", [])
            if rows:
                last = rows[-1]
                return float(last.get("fiiCash") or 0), float(last.get("diiCash") or 0), last.get("date", "")
    except Exception as e:
        print("FII NSE fail:", e)
    # Fallback - if NSE blocks, we return None, bot continues
    return None, None, None

def get_news_sentiment():
    # Simple headline sentiment - NIFTY related
    try:
        # Use Yahoo news via yfinance ticker
        t = yf.Ticker("^NSEI")
        news = t.news or []
        pos = neg = 0
        pos_words = ["gain", "rise", "surge", "record", "bull", "growth", "rally", "buy", "positive"]
        neg_words = ["fall", "drop", "plunge", "crash", "bear", "sell", "fear", "weak", "decline"]
        for n in news[:8]:
            title = (n.get("title", "") or "").lower()
            if any(w in title for w in pos_words):
                pos += 1
            if any(w in title for w in neg_words):
                neg += 1
        if pos > neg:
            return f"🟢 Bullish ({pos} + / {neg} -)", pos - neg
        elif neg > pos:
            return f"🔴 Bearish ({pos} + / {neg} -)", pos - neg
        else:
            return f"🟡 Neutral ({pos} + / {neg} -)", 0
    except:
        return "🟡 News Not Available", 0

def analyze_symbol(symbol, name):
    try:
        # 15-min data for today, India time
        df = yf.download(symbol, period="2d", interval="15m", progress=False, auto_adjust=False)
        if df.empty or len(df) < 5:
            return f"\n{name}: Data Not Available"
        # Flatten columns if MultiIndex
        if hasattr(df.columns, "nlevels") and df.columns.nlevels > 1:
            df.columns = df.columns.get_level_values(0)
        # Today only - last date in df
        last_date = df.index[-1].date()
        today = df[df.index.date == last_date]
        # OR = First 30 min candle: 9:15-9:45 = first 2 x 15m candles
        if len(today) < 3:
            return f"\n{name}: Waiting for 9:50 candles"
        or_high = float(today["High"].iloc[0:2].max())
        or_low = float(today["Low"].iloc[0:2].min())
        or_vol = float(today["Volume"].iloc[0:2].sum())
        # Avg volume of same time last 5 days approx - use last 10 candles avg *2
        avg_vol = float(df["Volume"].tail(10).mean() * 2) if len(df) >= 10 else or_vol
        vol_ratio = or_vol / avg_vol if avg_vol > 0 else 1.0
        curr = float(today["Close"].iloc[-1])
        # VIX
        vix = 0
        try:
            vix_df = yf.download("^INDIAVIX", period="1d", interval="1d", progress=False, auto_adjust=False)
            if not vix_df.empty:
                vix = float(vix_df["Close"].iloc[-1])
        except:
            pass
        # Signal
        if curr > or_high and vol_ratio >= 1.5:
            signal = f"🟢 BUY CE - Breakout Above {or_high:.2f}"
            action = "BUY"
        elif curr < or_low and vol_ratio >= 1.5:
            signal = f"🔴 BUY PE - Breakdown Below {or_low:.2f}"
            action = "SELL"
        elif curr > or_high and vol_ratio < 1.5:
            signal = f"🟡 Breakout Above {or_high:.2f} BUT Volume Low {vol_ratio:.2f}x - WAIT"
            action = "WAIT"
        elif curr < or_low and vol_ratio < 1.5:
            signal = f"🟡 Breakdown Below {or_low:.2f} BUT Volume Low {vol_ratio:.2f}x - WAIT"
            action = "WAIT"
        else:
            signal = f"🟡 Inside OR - No Trade"
            action = "NO_TRADE"
        return f"\n{name}:\nOR: {or_low:.2f} - {or_high:.2f} | Price: {curr:.2f} | Vol: {vol_ratio:.2f}x\n{signal}\nVIX: {vix:.2f}", action, vix
    except Exception as e:
        return f"\n{name}: Error {e}", "ERROR", 0

def main():
    # FII/DII
    fii, dii, fii_date = get_fii_dii()
    if fii is not None:
        fii_str = f"🟢 +₹{fii:,.0f} Cr" if fii > 0 else f"🔴 ₹{fii:,.0f} Cr"
        dii_str = f"🟢 +₹{dii:,.0f} Cr" if dii > 0 else f"🔴 ₹{dii:,.0f} Cr"
        net = fii + dii
        if net > 1000:
            net_str = "BULLISH - Big Money Buying"
        elif net < -1000:
            net_str = "BEARISH - Big Money Selling"
        else:
            net_str = "NEUTRAL - No Clear Money Flow"
        fii_msg = f"\n💰 FII/DII ({fii_date}):\nFII: {fii_str} | DII: {dii_str}\nNet: ₹{net:,.0f} Cr = {net_str}"
        # FII/DII Rule
        if fii < -2500 and dii < 2500:
            fii_rule = "\n⚠️ FII Selling Big + DII Not Supporting - SKIP BUY, Only SELL if breaks down"
        elif fii < -2500 and dii >= 2500:
            fii_rule = "\n⚠️ TRAP DAY - FII Selling, DII Supporting - OR BUY may fail, SKIP or Tight SL"
        elif fii > 1500 and dii > 1000:
            fii_rule = "\n✅ BEST DAY - Both Buying - Trust OR BUY"
        else:
            fii_rule = "\n🟡 Normal Money Flow - Trust OR Only"
    else:
        fii_msg = "\n💰 FII/DII: Data Not Available - Trade With Caution (Use OR Only)"
        fii_rule = ""
    news_msg, news_score = get_news_sentiment()
    # Analyze both
    nifty_txt, nifty_action, vix = analyze_symbol("^NSEI", "📊 NIFTY")
    bank_txt, bank_action, _ = analyze_symbol("^NSEBANK", "🏦 BANKNIFTY")
    # VIX Rule
    if vix > 0 and vix >= 18:
        vix_rule = "⚠️ VIX High - Market Fearful - Reduce Size / Tight SL"
    elif vix > 0 and vix <= 13:
        vix_rule = "✅ VIX Low - Calm Market - Normal Trade"
    else:
        vix_rule = "🟡 VIX Normal"
    msg = f"""🤖 V7 - 9:50 OR SIGNAL - {datetime.now().strftime('%d %b %Y, %I:%M %p')}
{nifty_txt}
{bank_txt}
📰 News: {news_msg}
{fii_msg}
{fii_rule}
📏 VIX Rule: {vix_rule}
---
⚡ RULES: 1 Trade/Day | 1 Lot | Paper Only | Exit by 11:30 or SL Hit
FII/DII tells you to TRUST or SKIP OR. OR gives entry."""
    print(msg)
    send_msg(msg)

if __name__ == "__main__":
    main()
