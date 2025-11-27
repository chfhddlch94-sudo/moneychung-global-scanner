# ============================================
# fear_dividend.py | MoneyChung 공포·배당 분석기
# ============================================

import yfinance as yf
import pandas as pd
from datetime import datetime
import os

# 분석 티커 (기본값, 향후 시트 연동 가능)
TICKERS = [
    "NVDA","AMD","SMCI","MPWR","FSLR","ORCL","PLTR","RBLX","PGY","SOFI",
    "SYM","RKLB","TIGR","APP","TSLA","LLY","ASML","ADBE","NOW","SHOP"
]

os.makedirs("data", exist_ok=True)

def calc_rsi(data, period=14):
    delta = data["Close"].diff()
    gain = (delta.where(delta > 0, 0)).rolling(window=period).mean()
    loss = (-delta.where(delta < 0, 0)).rolling(window=period).mean()
    rs = gain / loss
    return 100 - (100 / (1 + rs))

results = []

print("▶ Fear & Dividend 데이터 수집 중...")

for t in TICKERS:
    try:
        df = yf.download(t, period="6mo", interval="1d", progress=False)
        df["RSI"] = calc_rsi(df)
        rsi_now = df["RSI"].iloc[-1]

        info = yf.Ticker(t).info
        div_yield = info.get("dividendYield", 0)
        eps_growth = info.get("earningsGrowth", 0)
        rev_growth = info.get("revenueGrowth", 0)

        score = 0
        if rsi_now and rsi_now <= 40:
            score += 2  # 공포 가점
        if div_yield and div_yield > 0.02:
            score += 1  # 배당 가점
        if eps_growth and eps_growth < 0:
            score -= 1  # 실적감점
        if rev_growth and rev_growth < 0:
            score -= 1  # 매출감점

        results.append({
            "Ticker": t,
            "RSI": round(rsi_now, 2),
            "DividendYield(%)": round(div_yield * 100, 2) if div_yield else 0,
            "EPS_Growth(%)": round(eps_growth * 100, 2) if eps_growth else 0,
            "Revenue_Growth(%)": round(rev_growth * 100, 2) if rev_growth else 0,
            "FearDividendScore": score
        })
    except Exception as e:
        results.append({"Ticker": t, "Error": str(e)})

df = pd.DataFrame(results)
df["Date"] = datetime.now().strftime("%Y-%m-%d %H:%M")

path = os.path.join("data", "fear_dividend.csv")
df.to_csv(path, index=False, encoding="utf-8-sig")

print("✅ Fear & Dividend 분석 완료 — data/fear_dividend.csv 생성됨")
print(df.head(5))
