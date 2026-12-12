# ULTIMATE ROBOT V4 - GitHub Version - Secrets Safe - NIFTY + BANKNIFTY + GOLD + SILVER + BTC + ETH
# No TOKEN here - it comes from GitHub Secrets

import os
import yfinance as yf, pandas as pd, numpy as np, requests, math
from math import log, sqrt
from scipy.stats import norm
import ta

print("Ultimate Robot starting...")

TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_TOKEN")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")

if not TELEGRAM_BOT_TOKEN or not TELEGRAM_CHAT_ID:
    print("ERROR: Secrets missing! Check GitHub Settings -> Secrets -> TELEGRAM_TOKEN and TELEGRAM_CHAT_ID")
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

# --- BLACK-SCHOLES - Delta / Gamma ---
def black_scholes_greeks(S, K, T=0.01, r=0.06, sigma=0.15, option_type="CE"):
    if S <= 0 or K <= 0:
        return 0, 0
    try:
        d1 = (log(S/K) + (r + 0.5*sigma**2)*T) / (sigma*sqrt(T))
        if option_type == "CE":
            delta = norm.cdf(d1)
        else:
            delta = norm.cdf(d1) - 1
        gamma = norm.pdf(d1) / (S * sigma * sqrt(T))
        return round(float(delta),3), round(float(gamma),4)
    except:
        return 0,0

def round_strike(price, step):
    return int(round(price/step)*step)

def check_market(name, symbol, step=50, is_option=False):
    try:
        interval = "1h" if "BTC" in symbol or "ETH" in symbol else "15m" if "GC" in symbol or "SI" in symbol else "5m"
        period = "5d" if interval in ["5m","15m"] else "7d"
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
        if len(df) < 30:
            return f"{name}: Not enough data"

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

        trend_up = price > vwap and ema9 > ema21 and macd > 0
        trend_down = price < vwap and ema9 < ema21 and macd < 0
        rsi_up_ok = 50 < rsi < 68
        rsi_down_ok = 32 < rsi < 50

        if is_option:
            delta_ok_up = 0.30 < delta_ce < 0.65 and gamma_ce < 0.05
            delta_ok_down = -0.65 < delta_pe < -0.30 and gamma_pe < 0.05
        else:
            delta_ok_up = delta_ok_down = True

        if trend_up and rsi_up_ok and oi_proxy_up and iv_ok and delta_ok_up:
            signal = "BUY CE" if is_option else "BUY"
            option = f"{name} {strike} CE" if is_option else f"{name} LONG"
            sl = price - atr*1.0
            target = price + atr*1.5
            delta_use, gamma_use = (delta_ce, gamma_ce) if is_option else (0,0)
        elif trend_down and rsi_down_ok and oi_proxy_up and iv_ok and delta_ok_down:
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

        print(f"--> {name} SIGNAL: {signal} | {option}")

        if signal != "WAIT":
            if is_option:
                msg = f"⚡ {signal}\n{name} Spot: {price:.2f}\nBuy: {option}\n1 Lot Only | Paper Trade\nSpot SL: {sl:.2f} | Target: {target:.2f}\nDelta: {delta_use} | Gamma: {gamma_use}\nOI Proxy: Volume +{oi_change_pct}% ✅\nRSI: {rsi:.1f} | MACD: {macd:.2f} | IV: {volatility:.2f}%\nExit by 3:15 PM for Index"
            else:
                msg = f"⚡ {signal} {name}\nPrice: {price:.2f}\nTrade: {option}\nSL: {sl:.2f} | Target: {target:.2f}\nOI Proxy: Volume +{oi_change_pct}% | RSI: {rsi:.1f} | MACD: {macd:.2f}"
            send(msg)
            return f"{name}: {signal} {option} Delta {delta_use}"
        else:
            return f"{name}: WAIT"
    except Exception as e:
        print(f"{name} error: {e}")
        return f"{name}: ERROR"

print("--- SCANNING 6 MARKETS ---")
results = []
results.append(check_market("NIFTY", "^NSEI", step=50, is_option=True))
results.append(check_market("BANKNIFTY", "^NSEBANK", step=100, is_option=True))
results.append(check_market("GOLD", "GC=F", is_option=False))
results.append(check_market("SILVER", "SI=F", is_option=False))
results.append(check_market("BTC", "BTC-USD", is_option=False))
results.append(check_market("ETH", "ETH-USD", is_option=False))

# Get IST time for message
from datetime import datetime, timedelta, timezone
ist = timezone(timedelta(hours=5, minutes=30))
now_ist = datetime.now(ist).strftime("%d %b %Y %I:%M %p IST")

summary = f"✅ Robot Scan Done - {now_ist}\n" + "\n".join(results) + "\nIf all WAIT = NO TRADE. Don't force."
print("\n" + summary)
send(summary)
print("Done!")
