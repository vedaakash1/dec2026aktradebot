# V9.3 DAILY - Range Predictor - Mon-Fri 10 AM - Tracks Daily Change
import yfinance as yf, math, requests, os
from datetime import datetime

TELEGRAM_TOKEN = os.environ.get("TELEGRAM_TOKEN")
TELEGRAM_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID")

def send_msg(t):
    if TELEGRAM_TOKEN:
        try: requests.post(f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage", json={"chat_id": TELEGRAM_CHAT_ID, "text": t}, timeout=20)
        except Exception as e: print("Telegram fail", e)
    print(t)

def main():
    nifty = yf.Ticker("^NSEI")
        hist = nifty.history(period="5d")
    if hasattr(hist.columns, "nlevels") and hist.columns.nlevels > 1:
        hist.columns = hist.columns.get_level_values(0)
    spot = float(hist["Close"].iloc[-1])
    prev_close = float(hist["Close"].iloc[-2]) if len(hist) > 1 else spot
    change = spot - prev_close
    change_pct = change / prev_close * 100 if prev_close else 0
        vix_df = yf.download("^INDIAVIX", period="1y", interval="1d", progress=False, auto_adjust=False)
    # FIX: Flatten Yahoo double columns, else float() fails
    if hasattr(vix_df.columns, "nlevels") and vix_df.columns.nlevels > 1:
        vix_df.columns = vix_df.columns.get_level_values(0)
    # FIX: Use .squeeze() to make sure it's a single number, not Series
    vix_close = vix_df["Close"]
    if hasattr(vix_close, "squeeze"):
        vix_close = vix_close.squeeze()
    vix = float(vix_close.iloc[-1])
    vix_min, vix_max = float(vix_close.min()), float(vix_close.max())
    iv_rank = (vix - vix_min) / (vix_max - vix_min) * 100 if vix_max != vix_min else 50
    daily_move = spot * (vix/100) * math.sqrt(1/365)
    weekly_move = spot * (vix/100) * math.sqrt(7/365)
    daily_low, daily_high = spot - daily_move, spot + daily_move
    weekly_low, weekly_high = spot - weekly_move, spot + weekly_move
    try:
        opts = nifty.option_chain(nifty.options[0])
        calls, puts = opts.calls, opts.puts
        atm = min(calls["strike"], key=lambda x: abs(x-spot))
        ce = calls[calls["strike"]==atm].iloc[0]; pe = puts[puts["strike"]==atm].iloc[0]
        straddle = float(ce["lastPrice"]) + float(pe["lastPrice"])
        max_ce = int(calls.loc[calls["openInterest"].idxmax(), "strike"])
        max_pe = int(puts.loc[puts["openInterest"].idxmax(), "strike"])
        pcr = float(puts["openInterest"].sum() / max(1, calls["openInterest"].sum()))
        coi_note = "Check NSE Change in OI at 10 AM: If OI Rising at Wall = Wall Strong"
    except Exception as e:
        print("Chain fail", e)
        straddle=180; atm=round(spot/100)*100; max_ce=round((spot+600)/100)*100; max_pe=round((spot-600)/100)*100; pcr=1.0; coi_note="Option Chain Not Available"
    final_daily_low = round((daily_low + max_pe)/2/100)*100 if max_pe else round(daily_low/100)*100
    final_daily_high = round((daily_high + max_ce)/2/100)*100 if max_ce else round(daily_high/100)*100
    sd15_low = spot - weekly_move*1.5
    sd15_high = spot + weekly_move*1.5
    condor_sell_ce = round(sd15_high/100)*100
    condor_sell_pe = round(sd15_low/100)*100
    if vix < 12:
        decision = "⛔ SKIP - VIX <12, Premium Too Thin"
    elif vix > 20:
        decision = "⛔ SKIP - VIX >20, Move Too Big"
    else:
        decision = "✅ GOOD TO SELL - VIX 12-20"
    if abs(change_pct) > 1.0:
        trend = "🔥 Big Move Yesterday - Range May Expand Today, Be Careful Selling"
    elif abs(change_pct) < 0.3:
        trend = "😴 Market Stuck - Range Shrinking, Best Time For Iron Fly"
    else:
        trend = "🟡 Normal Day - Range Normal"
    msg = f"""📊 V9.3 DAILY RANGE - {datetime.now().strftime('%a %d %b, 10:00 AM')}
NIFTY: {spot:.0f} ({change:+.0f} / {change_pct:+.2f}% vs Yesterday) | VIX: {vix:.1f} | IV Rank: {iv_rank:.0f}% | PCR: {pcr:.2f}
{trend}

📅 TODAY'S DAILY RANGE (For Intraday + 0DTE):
VIX Daily Move: +/- {daily_move:.0f} pts
Daily Range: {daily_low:.0f} - {daily_high:.0f}
OI Walls: {max_pe} PUT - {max_ce} CALL
✅ FINAL DAILY RANGE: {final_daily_low} - {final_daily_high}

📆 WEEKLY RANGE (For Iron Condor, Till Tue Expiry):
VIX Weekly Move: +/- {weekly_move:.0f} pts
Weekly Range: {weekly_low:.0f} - {weekly_high:.0f}
1.5 SD (0.15 Delta) Range: {sd15_low:.0f} - {sd15_high:.0f}

🎯 TODAY'S CONDOR (If You Want To Sell Today):
Sell {condor_sell_ce} CE + Buy {condor_sell_ce+200} CE
Sell {condor_sell_pe} PE + Buy {condor_sell_pe-200} PE
ATM Straddle: ₹{straddle:.0f} | Max Pain ~{atm} (Weak Signal)
{coi_note}

{decision}
⚡ TRACKING: Save this message daily. If Daily Range is shrinking 3 days in a row = Market Stuck = Sell. If Expanding = Don't Sell.
Exit: Book 50-60% Profit, Close by Wed EOD if Weekly, Close Same Day 3 PM if Daily.
⛔ SKIP if RBI / Budget / CPI / FOMC Today"""
    send_msg(msg)

if __name__ == "__main__":
    main()
