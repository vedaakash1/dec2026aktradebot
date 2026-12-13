# NSE500 Investment Scanner - WEEKLY, Sunday Only - For Investing, NOT Intraday
# Recommends stocks to RESEARCH, not to blindly BUY
import yfinance as yf
import pandas as pd
import requests, io, time

def get_nse500_list():
    # NSE official NIFTY 500 list
    try:
        url = "https://archives.nseindia.com/content/indices/ind_nifty500list.csv"
        r = requests.get(url, timeout=20, headers={"User-Agent": "Mozilla/5.0"})
        df = pd.read_csv(io.StringIO(r.text))
        # Column is 'Symbol'
        symbols = [s.strip() + ".NS" for s in df["Symbol"].tolist()]
        return symbols[:500]
    except Exception as e:
        print("NSE list fail, using fallback:", e)
        # Fallback - top 50 known names if NSE blocks
        return ["RELIANCE.NS","HDFCBANK.NS","TCS.NS","INFY.NS","ICICIBANK.NS","LT.NS","SBIN.NS","TITAN.NS","ITC.NS","HINDUNILVR.NS"]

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
        high52 = float(close.max())
        low52 = float(close.min())
        # RSI 14
        delta = close.diff()
        gain = delta.where(delta > 0, 0).rolling(14).mean()
        loss = -delta.where(delta < 0, 0).rolling(14).mean()
        rs = gain / loss.replace(0, 0.001)
        rsi = float(100 - (100 / (1 + rs.iloc[-1])))
        pos52 = (curr - low52) / (high52 - low52) * 100 if high52 != low52 else 50
        ret1y = (curr / float(close.iloc[0]) - 1) * 100
        vol_avg = float(df["Volume"].tail(20).mean())
        vol_prev = float(df["Volume"].tail(60).head(40).mean())
        score = 0
        reason = []
        if curr > sma200:
            score += 25; reason.append("Above 200DMA")
        if 40 <= rsi <= 65:
            score += 20; reason.append(f"RSI {rsi:.0f} Healthy")
        if pos52 >= 60:
            score += 20; reason.append(f"Near 52W High {pos52:.0f}%")
        if vol_avg > vol_prev:
            score += 15; reason.append("Volume Rising")
        if ret1y > 10:
            score += 20; reason.append(f"1Y +{ret1y:.0f}%")
        return {"Stock": symbol.replace(".NS",""), "Price": round(curr,2), "RSI": round(rsi,1), "Score": score, "1Y%": round(ret1y,1), "Why": ", ".join(reason)}
    except:
        return None

def main():
    symbols = get_nse500_list()
    print(f"Scanning {len(symbols)} stocks... This takes 8-12 mins, be patient")
    results = []
    for i, s in enumerate(symbols):
        r = score_stock(s)
        if r:
            results.append(r)
        if i % 50 == 0:
            print(f"Done {i}/{len(symbols)}")
            time.sleep(2)  # Avoid Yahoo block
    df = pd.DataFrame(results).sort_values("Score", ascending=False)
    print("\n🏆 TOP 15 FOR INVESTING RESEARCH (Score / 100) - NOT BUY SIGNAL")
    print(df.head(15).to_string(index=False))
    print("\n🔴 BOTTOM 10 - AVOID FOR NOW")
    print(df.tail(10).to_string(index=False))
    df.to_csv("nse500_scan.csv", index=False)
    print("\nSaved to nse500_scan.csv")

if __name__ == "__main__":
    main()
