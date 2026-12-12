# ULTIMATE ROBOT V5 - SMART - NIFTY + BANKNIFTY + GOLD + SILVER + BTC + ETH
# SMART: India VIX + NSE PCR (Real OI) + News Sentiment (X/Twitter replacement) + Delta/Gamma + OI Proxy
# GitHub Secrets Version - No TOKEN here

import os
import yfinance as yf, pandas as pd, numpy as np, requests, math, json, urllib.request, urllib.parse
from math import log, sqrt
from scipy.stats import norm
import ta
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone

print("Ultimate Robot V5 SMART starting...")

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

# ================= SMART DATA V5 =================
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
    # FII/DII from NSE - May fail in GitHub, fallback neutral
    # We try NSE FII/DII API, if fails return 0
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
            return f"{name}: Market Closed - No Data"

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

        # ---- SMART FILTER V5 - Only for NIFTY / BANKNIFTY ----
        vix = pcr = news_score = None
        smart_block_reason = ""
        if is_option and smart_data:
            vix = smart_data.get('vix', 15)
            pcr = smart_data.get('pcr', 1.0)
            news_score = smart_data.get('news_score', 0)
            print(f"  SMART: VIX {vix:.2f} | PCR {pcr:.2f} | News Score {news_score}")

            # VIX: >20 = Too scared, don't trade options
            if vix > 20:
                smart_block_reason = f"VIX {vix:.1f} Too High - Market Scared"
            # PCR: >1.3 or <0.6 = Too extreme
            elif pcr > 1.35 or pcr < 0.60:
                smart_block_reason = f"PCR {pcr:.2f} Too Extreme"
            # News very negative + trying to BUY CE = Block
            # We check this after trend, so just store for now

            if smart_block_reason:
                print(f"  SMART BLOCKED: {smart_block_reason}")
                return f"{name}: WAIT ({smart_block_reason})"

        trend_up = price > vwap and ema9 > ema21 and macd > 0
        trend_down = price < vwap and ema9 < ema21 and macd < 0
        rsi_up_ok = 50 < rsi < 68
        rsi_down_ok = 32 < rsi < 50

        if is_option:
            delta_ok_up = 0.30 < delta_ce < 0.65 and gamma_ce < 0.05
            delta_ok_down = -0.65 < delta_pe < -0.30 and gamma_pe < 0.05
        else:
            delta_ok_up = delta_ok_down = True

        # News filter: If news very negative (-3 or less) and trend up, reduce confidence - force WAIT for CE
        news_block_ce = False
        news_block_pe = False
        if is_option and smart_data:
            ns = smart_data.get('news_score', 0)
            if ns <= -3 and trend_up:
                news_block_ce = True
            if ns >= 3 and trend_down:
                news_block_pe = True

        if trend_up and rsi_up_ok and oi_proxy_up and iv_ok and delta_ok_up and not news_block_ce:
            signal = "BUY CE" if is_option else "BUY"
            option = f"{name} {strike} CE" if is_option else f"{name} LONG"
            sl = price - atr*1.0
            target = price + atr*1.5
            delta_use, gamma_use = (delta_ce, gamma_ce) if is_option else (0,0)
        elif trend_down and rsi_down_ok and oi_proxy_up and iv_ok and delta_ok_down and not news_block_pe:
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
                msg = f"⚡ SMART V5 {signal}\n{name} Spot: {price:.2f}\nBuy: {option}\n1 Lot Only | Paper Trade\nSpot SL: {sl:.2f} | Target: {target:.2f}\nDelta: {delta_use} | Gamma: {gamma_use}\nOI Proxy: Vol +{oi_change_pct}% ✅\nVIX: {vix:.1f} (Calm ✅) | PCR: {pcr:.2f} (Normal ✅) | News: {news_score} ✅\nRSI: {rsi:.1f} | MACD: {macd:.2f} | IV: {volatility:.2f}%\nExit by 3:15 PM"
            else:
                msg = f"⚡ {signal} {name}\nPrice: {price:.2f}\nTrade: {option}\nSL: {sl:.2f} | Target: {target:.2f}\nOI Proxy: Vol +{oi_change_pct}% | RSI: {rsi:.1f} | MACD: {macd:.2f}"
            send(msg)
            return f"{name}: {signal} {option} Delta {delta_use} VIX {vix if vix else ''} PCR {pcr if pcr else ''}"
        else:
            return f"{name}: WAIT"
    except Exception as e:
        print(f"{name} error: {e}")
        return f"{name}: ERROR"

# ================= RUN =================
print("--- Fetching SMART Data (VIX + PCR + News) ---")
vix = get_india_vix()
pcr_nifty, ce_oi, pe_oi = get_pcr_nse("NIFTY")
news_nifty, _ = get_news_sentiment("NIFTY")
news_bank, _ = get_news_sentiment("BANK NIFTY")
fii_status = get_fii_dii()

smart_nifty = {'vix': vix, 'pcr': pcr_nifty, 'news_score': news_nifty}
# For BANKNIFTY, use same VIX, but its own PCR
pcr_bank, _, _ = get_pcr_nse("BANKNIFTY")
smart_bank = {'vix': vix, 'pcr': pcr_bank, 'news_score': news_bank}

print(f"SMART Summary: VIX {vix} | NIFTY PCR {pcr_nifty} News {news_nifty} | BANK PCR {pcr_bank} News {news_bank} | FII {fii_status}")

print("--- SCANNING 6 MARKETS V5 ---")
results = []
results.append(check_market("NIFTY", "^NSEI", step=50, is_option=True, smart_data=smart_nifty))
results.append(check_market("BANKNIFTY", "^NSEBANK", step=100, is_option=True, smart_data=smart_bank))
results.append(check_market("GOLD", "GC=F", is_option=False))
results.append(check_market("SILVER", "SI=F", is_option=False))
results.append(check_market("BTC", "BTC-USD", is_option=False))
results.append(check_market("ETH", "ETH-USD", is_option=False))

ist = timezone(timedelta(hours=5, minutes=30))
now_ist = datetime.now(ist).strftime("%d %b %Y %I:%M %p IST")

summary = f"✅ SMART V5 Robot Done - {now_ist}\nVIX: {vix:.1f} | NIFTY PCR: {pcr_nifty:.2f} | BANK PCR: {pcr_bank:.2f} | News NIFTY: {news_nifty}\n" + "\n".join(results) + "\nIf all WAIT = NO TRADE. Don't force."
print("\n" + summary)
send(summary)
print("Done!")
