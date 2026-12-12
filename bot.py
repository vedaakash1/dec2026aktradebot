# ULTIMATE ROBOT V6 - SMART + OPENING RANGE (OR)
# NIFTY + BANKNIFTY + GOLD + SILVER + BTC + ETH + SOL
# SMART: VIX + NSE PCR (Real OI) + News Sentiment + Delta/Gamma + OI Proxy + OR 9:15-9:30 + Volume 1.5x
# GitHub Secrets Version - No TOKEN here

import os
import yfinance as yf, pandas as pd, numpy as np, requests, math, json, urllib.request, urllib.parse
from math import log, sqrt
from scipy.stats import norm
import ta
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone

print("Ultimate Robot V6 SMART + OR starting...")

TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_TOKEN")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")

if not TELEGRAM_BOT_TOKEN or not TELEGRAM_CHAT_ID:
    print("ERROR: Secrets missing! Check GitHub Settings -> Secrets")
else:
    print("Secrets loaded OK")

def send(msg):
    url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
    try:
        r = requests.post(url, json={"chat_id": TELEGRAM_CHAT_ID, "text": msg}, timeout=20)
        print(f"Telegram status: {r.status_code}")
        if r.status_code != 200:
            print("Telegram error:", r.text)
    except Exception as e:
        print("Telegram fail:", e)

# ================= SMART DATA V5/V6 =================
def get_india_vix():
    try:
        df = yf.download("^INDIAVIX", period="2d", interval="1d", auto_adjust=True, progress=False)
        if isinstance(df.columns, pd.MultiIndex):
            df.columns = df.columns.get_level_values(0)
        vix = float(df['Close'].iloc[-1])
        print(f"India VIX: {vix:.2f}")
        return vix
    except Exception as e:
        print(f"VIX failed: {e}")
        return 15.0

def get_pcr_nse(symbol="NIFTY"):
    try:
        url = f"https://www.nseindia.com/api/option-chain-indices?symbol={symbol}"
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0", "Accept": "application/json", "Accept-Language": "en-US,en;q=0.9"})
        with urllib.request.urlopen(req, timeout=12) as r:
            data = json.loads(r.read())
        ce_oi = sum([x.get('CE', {}).get('openInterest', 0) for x in data['records']['data'] if 'CE' in x])
        pe_oi = sum([x.get('PE', {}).get('openInterest', 0) for x in data['records']['data'] if 'PE' in x])
        pcr = pe_oi / ce_oi if ce_oi > 0 else 1.0
        print(f"NSE PCR {symbol}: {pcr:.2f} CE OI {ce_oi} PE OI {pe_oi} (Real OI from NSE)")
        return round(float(pcr), 2), ce_oi, pe_oi
    except Exception as e:
        print(f"PCR NSE failed (NSE blocks GitHub sometimes): {e}, using neutral 1.0")
        return 1.0, 0, 0

def get_news_sentiment(query="NIFTY"):
    try:
        q = urllib.parse.quote(query + " stock market")
        url = f"https://news.google.com/rss/search?q={q}&hl=en-IN&gl=IN&ceid=IN:en"
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=10) as r:
            xml_data = r.read()
        root = ET.fromstring(xml_data)
        titles = []
        for item in root.findall(".//item")[:6]:
            title = item.find("title").text if item.find("title") is not None else ""
            titles.append(title.lower())
        pos_words = ["up", "gain", "rise", "high", "bull", "rally", "surge", "positive", "growth", "record", "strong"]
        neg_words = ["down", "fall", "drop", "low", "bear", "crash", "decline", "negative", "fear", "selloff", "weak"]
        pos = sum(1 for t in titles for w in pos_words if w in t)
        neg = sum(1 for t in titles for w in neg_words if w in t)
        score = pos - neg
        print(f"News {query}: Pos {pos} Neg {neg} Score {score}")
        if titles:
            print(f"  Top news: {titles[0][:100]}")
        return score, titles
    except Exception as e:
        print(f"News failed: {e}")
        return 0, []

def get_fii_dii():
    try:
        url = "https://www.nseindia.com/api/fiidii-trade-date"
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0", "Accept": "application/json"})
        with urllib.request.urlopen(req, timeout=10) as r:
            data = json.loads(r.read())
        print(f"FII/DII data fetched: {str(data)[:200]}")
        return "Fetched"
    except Exception as e:
        print(f"FII/DII NSE blocked, skipping: {e}")
        return "Neutral (NSE blocked)"

# ================= OPENING RANGE V6 =================
def get_opening_range(df, name):
    # OR = 9:15 to 9:30 IST - First 3 candles of 5-min chart
    try:
        df_or = df.copy()
        # Get today's date from last candle
        today = df_or.index[-1].date()
        df_today = df_or[df_or.index.date == today]
        
        # OR candles: 9:15, 9:20, 9:25 - minute 15 to <30
        or_candles = df_today[(df_today.index.hour == 9) & (df_today.index.minute >= 15) & (df_today.index.minute < 30)]
        
        if len(or_candles) < 2:
            print(f"OR {name}: Not formed yet - only {len(or_candles)} candles, before 9:30")
            return None
        
        or_high = float(or_candles['High'].max())
        or_low = float(or_candles['Low'].min())
        
        # Volume check: 9:30 candle vs 9:15 candle
        candle_915 = df_today[(df_today.index.hour == 9) & (df_today.index.minute == 15)]
        candle_930 = df_today[(df_today.index.hour == 9) & (df_today.index.minute == 30)]
        
        vol_915 = float(candle_915['Volume'].iloc[0]) if len(candle_915) > 0 else 0
        vol_930 = float(candle_930['Volume'].iloc[0]) if len(candle_930) > 0 else 0
        
        volume_ok = vol_930 > vol_915 * 1.5 if vol_915 > 0 else False
        volume_ratio = round(vol_930 / vol_915, 2) if vol_915 > 0 else 0
        
        formed = len(or_candles) >= 3
        
        print(f"OR {name} Today {today}: High {or_high:.2f} Low {or_low:.2f} Range {or_high-or_low:.2f} Formed={formed}")
        print(f"  Vol 9:15 {vol_915:.0f} Vol 9:30 {vol_930:.0f} Ratio {volume_ratio}x Volume OK (1.5x)? {volume_ok}")
        
        return {
            'high': or_high,
            'low': or_low,
            'range': or_high - or_low,
            'vol_915': vol_915,
            'vol_930': vol_930,
            'volume_ratio': volume_ratio,
            'volume_ok': volume_ok,
            'formed': formed
        }
    except Exception as e:
        print(f"OR failed for {name}: {e}")
        return None

# ================= BLACK-SCHOLES =================
def black_scholes_greeks(S, K, T=0.01, r=0.06, sigma=0.15, option_type="CE"):
    if S <= 0 or K <= 0:
        return 0, 0
    try:
        d1 = (log(S/K) + (r + 0.5*sigma**2)*T) / (sigma*sqrt(T))
        delta = norm.cdf(d1) if option_type == "CE" else norm.cdf(d1) - 1
        gamma = norm.pdf(d1) / (S * sigma * sqrt(T))
        return round(float(delta),3), round(float(gamma),4)
    except:
        return 0,0

def round_strike(price, step):
    return int(round(price/step)*step)

# ================= MAIN CHECK =================
def check_market(name, symbol, step=50, is_option=False, smart_data=None):
    try:
        interval = "1h" if "BTC" in symbol or "ETH" in symbol else "15m" if "GC" in symbol or "SI" in symbol else "5m"
        period = "10d" if interval in ["5m","15m"] else "7d"
        df = yf.download(symbol, period=period, interval=interval, auto_adjust=True, progress=False)
        if isinstance(df.columns, pd.MultiIndex):
            df.columns = df.columns.get_level_values(0)
        df['EMA9'] = ta.trend.ema_indicator(df['Close'], window=9)
        df['EMA21'] = ta.trend.ema_indicator(df['Close'], window=21)
        df['RSI'] = ta.momentum.rsi(df['Close'], window=14)
        df['MACD'] = ta.trend.macd_diff(df['Close'])
        df['ATR'] = ta.volatility.average_true_range(df['High'], df['Low'], df['Close'], window=14)
        df['VWAP'] = (df['Close']*df['Volume']).cumsum()/df['Volume'].cumsum()
        df = df.dropna()
        if len(df) < 10:
            return f"{name}: Market Closed - No Data", None

        price = float(df['Close'].iloc[-1])
        rsi = float(df['RSI'].iloc[-1])
        atr = float(df['ATR'].iloc[-1])
        vwap = float(df['VWAP'].iloc[-1])
        ema9 = float(df['EMA9'].iloc[-1])
        ema21 = float(df['EMA21'].iloc[-1])
        macd = float(df['MACD'].iloc[-1])
        vol_today = float(df['Volume'].iloc[-1])
        vol_avg = float(df['Volume'].iloc[-10:].mean())
        oi_proxy_up = vol_today > vol_avg * 1.2
        oi_change_pct = round((vol_today/vol_avg-1)*100,1) if vol_avg>0 else 0
        volatility = float(df['Close'].pct_change().rolling(20).std().iloc[-1]*100)
        iv_ok = volatility < 2.5

        strike = round_strike(price, step) if is_option else 0
        delta_ce, gamma_ce = black_scholes_greeks(price, strike, option_type="CE") if is_option else (0,0)
        delta_pe, gamma_pe = black_scholes_greeks(price, strike, option_type="PE") if is_option else (0,0)

        print(f"\n{name} Price {price:.2f} RSI {rsi:.1f} MACD {macd:.2f} VolChange {oi_change_pct}% IV {volatility:.2f}%")
        if is_option:
            print(f"  Strike {strike} Delta CE {delta_ce} Gamma {gamma_ce} | Delta PE {delta_pe} Gamma {gamma_pe}")

        # ---- SMART FILTER V5 ----
        vix = pcr = news_score = None
        smart_block_reason = ""
        if is_option and smart_data:
            vix = smart_data.get('vix', 15)
            pcr = smart_data.get('pcr', 1.0)
            news_score = smart_data.get('news_score', 0)
            print(f"  SMART: VIX {vix:.2f} | PCR {pcr:.2f} | News Score {news_score}")

            if vix > 20:
                smart_block_reason = f"VIX {vix:.1f} Too High - Market Scared"
            elif pcr > 1.35 or pcr < 0.60:
                smart_block_reason = f"PCR {pcr:.2f} Too Extreme"

            if smart_block_reason:
                print(f"  SMART BLOCKED: {smart_block_reason}")
                return f"{name}: WAIT ({smart_block_reason})", None

        # ---- OPENING RANGE V6 ----
        or_data = None
        or_breakout = "NO_OR"
        if is_option:
            or_data = get_opening_range(df, name)
            if or_data and or_data['formed']:
                if price > or_data['high']:
                    or_breakout = "ABOVE"
                elif price < or_data['low']:
                    or_breakout = "BELOW"
                else:
                    or_breakout = "INSIDE"
                print(f"  OR Breakout: {or_breakout} Price {price:.2f} vs OR High {or_data['high']:.2f} Low {or_data['low']:.2f}")
            elif or_data and not or_data['formed']:
                print(f"  OR not formed yet - Before 9:30, waiting for 3 candles")

        trend_up = price > vwap and ema9 > ema21 and macd > 0
        trend_down = price < vwap and ema9 < ema21 and macd < 0
        rsi_up_ok = 50 < rsi < 68
        rsi_down_ok = 32 < rsi < 50

        if is_option:
            delta_ok_up = 0.30 < delta_ce < 0.65 and gamma_ce < 0.05
            delta_ok_down = -0.65 < delta_pe < -0.30 and gamma_pe < 0.05
        else:
            delta_ok_up = delta_ok_down = True

        news_block_ce = False
        news_block_pe = False
        if is_option and smart_data:
            ns = smart_data.get('news_score', 0)
            if ns <= -3 and trend_up:
                news_block_ce = True
            if ns >= 3 and trend_down:
                news_block_pe = True

        # V6: OR Logic
        or_ok_up = (or_breakout == "ABOVE" and or_data and or_data['volume_ok']) if or_data and or_data['formed'] else True
        or_ok_down = (or_breakout == "BELOW" and or_data and or_data['volume_ok']) if or_data and or_data['formed'] else True
        
        # If OR formed but price INSIDE OR, force WAIT
        if or_data and or_data['formed'] and or_breakout == "INSIDE":
            print(f"  Price INSIDE OR - WAIT, no breakout yet")
            or_text_short = f"Inside OR {or_data['low']:.0f}-{or_data['high']:.0f}"
            return f"{name}: WAIT ({or_text_short})", or_data

        # If OR formed but Volume NOT 1.5x, breakout is weak - force WAIT for options
        if or_data and or_data['formed'] and or_breakout in ["ABOVE", "BELOW"] and not or_data['volume_ok']:
            print(f"  OR Breakout {or_breakout} but Volume weak {or_data['volume_ratio']}x < 1.5x - WAIT, fake breakout?")
            return f"{name}: WAIT (OR {or_breakout} but Vol {or_data['volume_ratio']}x < 1.5x - Weak)", or_data

        if trend_up and rsi_up_ok and oi_proxy_up and iv_ok and delta_ok_up and not news_block_ce and or_ok_up:
            signal = "BUY CE" if is_option else "BUY"
            option = f"{name} {strike} CE" if is_option else f"{name} LONG"
            sl = price - atr*1.0
            target = price + atr*1.5
            delta_use, gamma_use = (delta_ce, gamma_ce) if is_option else (0,0)
        elif trend_down and rsi_down_ok and oi_proxy_up and iv_ok and delta_ok_down and not news_block_pe and or_ok_down:
            signal = "BUY PE" if is_option else "SELL / SHORT"
            option = f"{name} {strike} PE" if is_option else f"{name} SHORT"
            sl = price + atr*1.0
            target = price - atr*1.5
            delta_use, gamma_use = (delta_pe, gamma_pe) if is_option else (0,0)
        else:
            signal = "WAIT"
            option = "NO TRADE"
            sl = target = price
            delta_use, gamma_use = 0,0
            if news_block_ce or news_block_pe:
                print(f"  News blocked trade - News Score {smart_data.get('news_score')} opposite to trend")

        print(f"--> {name} SIGNAL: {signal} | {option}")

        if signal != "WAIT":
            if is_option:
                if or_data and or_data['formed']:
                    or_text = f"\nOR 9:15-9:30: High {or_data['high']:.2f} Low {or_data['low']:.2f}\nOR Breakout: {or_breakout} ✅ | Vol 9:30 {or_data['vol_930']:.0f} vs 9:15 {or_data['vol_915']:.0f} = {or_data['volume_ratio']}x ✅"
                else:
                    or_text = "\nOR: Not Formed Yet (Before 9:30)"
                msg = f"⚡ SMART V6 {signal}\n{name} Spot: {price:.2f}\nBuy: {option}\n1 Lot Only | Paper Trade\nSpot SL: {sl:.2f} | Target: {target:.2f}\nDelta: {delta_use} | Gamma: {gamma_use}\nOI Proxy: Vol +{oi_change_pct}% ✅\nVIX: {vix:.1f} | PCR: {pcr:.2f} | News: {news_score} ✅{or_text}\nRSI: {rsi:.1f} | MACD: {macd:.2f} | IV: {volatility:.2f}%\nExit by 3:15 PM"
            else:
                msg = f"⚡ {signal} {name}\nPrice: {price:.2f}\nTrade: {option}\nSL: {sl:.2f} | Target: {target:.2f}\nOI Proxy: Vol +{oi_change_pct}% | RSI: {rsi:.1f} | MACD: {macd:.2f}"
            send(msg)
            return f"{name}: {signal} {option} Delta {delta_use} VIX {vix if vix else ''} PCR {pcr if pcr else ''}", or_data
        else:
            return f"{name}: WAIT", or_data
    except Exception as e:
        print(f"{name} error: {e}")
        import traceback
        traceback.print_exc()
        return f"{name}: ERROR", None

# ================= RUN =================
print("--- Fetching SMART Data (VIX + PCR + News) ---")
vix = get_india_vix()
pcr_nifty, ce_oi, pe_oi = get_pcr_nse("NIFTY")
news_nifty, _ = get_news_sentiment("NIFTY")
news_bank, _ = get_news_sentiment("BANK NIFTY")
fii_status = get_fii_dii()

smart_nifty = {'vix': vix, 'pcr': pcr_nifty, 'news_score': news_nifty}
pcr_bank, _, _ = get_pcr_nse("BANKNIFTY")
smart_bank = {'vix': vix, 'pcr': pcr_bank, 'news_score': news_bank}

print(f"SMART Summary: VIX {vix} | NIFTY PCR {pcr_nifty} News {news_nifty} | BANK PCR {pcr_bank} News {news_bank} | FII {fii_status}")

print("--- SCANNING 6 MARKETS V6 ---")
results = []
or_nifty = None
or_bank = None

res_nifty, or_nifty = check_market("NIFTY", "^NSEI", step=50, is_option=True, smart_data=smart_nifty)
results.append(res_nifty)
res_bank, or_bank = check_market("BANKNIFTY", "^NSEBANK", step=100, is_option=True, smart_data=smart_bank)
results.append(res_bank)

res_gold, _ = check_market("GOLD", "GC=F", is_option=False)
results.append(res_gold)
res_silver, _ = check_market("SILVER", "SI=F", is_option=False)
results.append(res_silver)
res_btc, _ = check_market("BTC", "BTC-USD", is_option=False)
results.append(res_btc)
res_eth, _ = check_market("ETH", "ETH-USD", is_option=False)
results.append(res_eth)

ist = timezone(timedelta(hours=5, minutes=30))
now_ist = datetime.now(ist).strftime("%d %b %Y %I:%M %p IST")

# OR Summary for Telegram
or_summary = ""
if or_nifty and or_nifty['formed']:
    or_summary += f"\n📊 NIFTY OR: High {or_nifty['high']:.2f} Low {or_nifty['low']:.2f} Range {or_nifty['range']:.2f} | Vol 9:30 {or_nifty['vol_930']:.0f} vs 9:15 {or_nifty['vol_915']:.0f} = {or_nifty['volume_ratio']}x {'✅' if or_nifty['volume_ok'] else '❌ Weak'}"
elif or_nifty and not or_nifty['formed']:
    or_summary += f"\n📊 NIFTY OR: Not Formed Yet (Before 9:30)"
else:
    or_summary += f"\n📊 NIFTY OR: No Data (Weekend / Market Closed)"

if or_bank and or_bank['formed']:
    or_summary += f"\n📊 BANK OR: High {or_bank['high']:.2f} Low {or_bank['low']:.2f} Range {or_bank['range']:.2f} | Vol 9:30 {or_bank['vol_930']:.0f} vs 9:15 {or_bank['vol_915']:.0f} = {or_bank['volume_ratio']}x {'✅' if or_bank['volume_ok'] else '❌ Weak'}"
elif or_bank and not or_bank['formed']:
    or_summary += f"\n📊 BANK OR: Not Formed Yet (Before 9:30)"
else:
    or_summary += f"\n📊 BANK OR: No Data (Weekend / Market Closed)"

summary = f"✅ SMART V6 Robot Done - {now_ist}\nVIX: {vix:.1f} | NIFTY PCR: {pcr_nifty:.2f} | BANK PCR: {pcr_bank:.2f} | News NIFTY: {news_nifty}{or_summary}\n" + "\n".join(results) + "\nIf all WAIT = NO TRADE. Don't force."
print("\n" + summary)
send(summary)
print("Done!")
