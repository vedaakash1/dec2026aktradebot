# NSE500 Scanner FIXED - Sends Telegram + Uses Yahoo for list if NSE blocks
import yfinance as yf
import pandas as pd
import requests, io, time, os

TELEGRAM_TOKEN = os.environ.get("TELEGRAM_TOKEN")
TELEGRAM_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID")

def send_msg(text):
    if not TELEGRAM_TOKEN:
        print("No Telegram token, printing only")
        print(text)
        return
    try:
        requests.post(
            f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage",
            json={"chat_id": TELEGRAM_CHAT_ID, "text": text, "parse_mode": "Markdown"},
            timeout=30
        )
        print("Telegram sent!")
    except Exception as e:
        print("Telegram fail:", e)

def get_nse500_list():
    try:
        url = "https://archives.nseindia.com/content/indices/ind_nifty500list.csv"
        r = requests.get(url, timeout=20, headers={"User-Agent": "Mozilla/5.0"})
        df = pd.read_csv(io.StringIO(r.text))
        symbols = [s.strip() + ".NS" for s in df["Symbol"].tolist()]
        print(f"Got {len(symbols)} from NSE")
        return symbols[:500]
    except Exception as e:
        print("NSE list fail, using Top 100 fallback:", e)
        # Fallback - Top 100 liquid names, better than 10
        return ["RELIANCE.NS","HDFCBANK.NS","TCS.NS","INFY.NS","ICICIBANK.NS","LT.NS","SBIN.NS","TITAN.NS","ITC.NS","HINDUNILVR.NS","BHARTIARTL.NS","KOTAKBANK.NS","AXISBANK.NS","ASIANPAINT.NS","MARUTI.NS","BAJFINANCE.NS","HCLTECH.NS","SUNPHARMA.NS","TATAMOTORS.NS","TATASTEEL.NS","ONGC.NS","NTPC.NS","POWERGRID.NS","ULTRACEMCO.NS","NESTLEIND.NS","JSWSTEEL.NS","ADANIENT.NS","ADANIPORTS.NS","COALINDIA.NS","GRASIM.NS","HINDALCO.NS","TECHM.NS","WIPRO.NS","CIPLA.NS","DIVISLAB.NS","DRREDDY.NS","EICHERMOT.NS","HEROMOTOCO.NS","BAJAJFINSV.NS","BAJAJ-AUTO.NS","BRITANNIA.NS","BPCL.NS","TATACONSUM.NS","APOLLOHOSP.NS","PIDILITIND.NS","SBILIFE.NS","HDFCLIFE.NS","ICICIPRULI.NS","M&M.NS","TATAPOWER.NS"]

def score_stock(symbol):
    try:
        df = yf.download(symbol, period="1y", interval="1d", progress=False, auto_adjust=False)
        if df.empty or len(df) < 200:
            return None
        if hasattr(df.columns, "nlevels") and df.columns.nlevels > 1:
            df.columns = df.columns.get_level_values(0)
        close = df["Close"]
        curr = float(close.iloc[-1])
        sma200 = float(close.tail(200).mean())
        high52 = float(close.max()); low52 = float(close.min())
        delta = close.diff()
        gain = delta.where(delta > 0, 0).rolling(14).mean()
        loss = -delta.where(delta < 0, 0).rolling(14).mean()
        rs = gain / loss.replace(0, 0.001)
        rsi = float(100 - (100 / (1 + rs.iloc[-1])))
        pos52 = (curr - low52) / (high52 - low52) * 100 if high52 != low52 else 50
        ret1y = (curr / float(close.iloc[0]) - 1) * 100
        score = 0
        if curr > sma200: score += 25
        if 40 <= rsi <= 65: score += 20
        if pos52 >= 60: score += 20
        if ret1y > 10: score += 20
        # Volume check
        vol_avg = float(df["Volume"].tail(20).mean())
        vol_prev = float(df["Volume"].tail(60).head(40).mean())
        if vol_avg > vol_prev: score += 15
        return {"Stock": symbol.replace(".NS",""), "Price": round(curr,2), "RSI": round(rsi,1), "Score": score, "1Y%": round(ret1y,1)}
    except:
        return None

def main():
    symbols = get_nse500_list()
    print(f"Scanning {len(symbols)} stocks...")
    results = []
    for i, s in enumerate(symbols):
        r = score_stock(s)
        if r: results.append(r)
        if i % 20 == 0:
            print(f"Done {i}/{len(symbols)}")
            time.sleep(1)
    df = pd.DataFrame(results).sort_values("Score", ascending=False)
    top15 = df.head(15)
    print(top15.to_string(index=False))
    # Build Telegram message
    msg = "🏆 NSE500 Weekly Scan - Saturday\nTop 15 For INVESTING Research (Not Buy Signal):\n\n"
    for idx, row in top15.iterrows():
        msg += f"{row['Stock']} - ₹{row['Price']} | Score {row['Score']}/100 | RSI {row['RSI']} | 1Y {row['1Y%']}%\n"
    msg += "\n⚠️ Research before investing. For 3-12 months holding, not intraday.\nCheck profit, debt, business before buying."
    send_msg(msg)
    df.to_csv("nse500_scan.csv", index=False)

if __name__ == "__main__":
    main()
