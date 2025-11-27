# ============================================
# main.py | MoneyChung Global Scanner (LOCAL TICKER VERSION)
# ============================================

import pandas as pd
import yfinance as yf
from datetime import datetime
import os

DATA_DIR = "data"
os.makedirs(DATA_DIR, exist_ok=True)

# --------------------------------------------
# 1) 티커 리스트 불러오기 (웹X → 로컬CSV)
# --------------------------------------------
sp500 = pd.read_csv("data/tickers_sp500.csv", header=None)[0].tolist()
dow30 = pd.read_csv("data/tickers_dow30.csv", header=None)[0].tolist()
rus3k = pd.read_csv("data/tickers_russell3000.csv", header=None)[0].tolist()

tickers = list(set(sp500 + dow30 + rus3k))   # 중복 제거


# --------------------------------------------
# 2) 단일 티커 분석 함수
# --------------------------------------------
def analyze(ticker):
    try:
        info = yf.Ticker(ticker).info

        return {
            "Ticker": ticker,
            "Name": info.get("longName", ""),
            "Sector": info.get("sector", ""),
            "MarketCap": info.get("marketCap", None),
            "PER": info.get("forwardPE", None),
            "PSR": info.get("priceToSalesTrailing12Months", None),
            "PBR": info.get("priceToBook", None),
            "EPS_TTM": info.get("trailingEps", None),
            "EPS_Fwd": info.get("forwardEps", None),
            "Revenue_Growth(%)": info.get("revenueGrowth", None) * 100 if info.get("revenueGrowth") else None,
            "Profit_Margin(%)": info.get("profitMargins", None) * 100 if info.get("profitMargins") else None,
            "ROE(%)": info.get("returnOnEquity", None) * 100 if info.get("returnOnEquity") else None
        }
    except:
        return None


# --------------------------------------------
# 3) 전체 티커 스캔
# --------------------------------------------
results = []
for t in tickers:
    data = analyze(t)
    if data:
        results.append(data)

df = pd.DataFrame(results)


# --------------------------------------------
# 4) 매력도 점수 계산 (MoneyChung Score v1)
# --------------------------------------------
def score(row):
    s = 0
    if row["Revenue_Growth(%)"] and row["Revenue_Growth(%)"] > 10: s += 20
    if row["Profit_Margin(%)"] and row["Profit_Margin(%)"] > 10: s += 20
    if row["ROE(%)"] and row["ROE(%)"] > 12: s += 20
    if row["PER"] and row["PER"] < 25: s += 20
    if row["PBR"] and row["PBR"] < 5: s += 20
    return s

df["MoneyChung_Score"] = df.apply(score, axis=1)

# 점수 순 정렬
df = df.sort_values(by="MoneyChung_Score", ascending=False)


# --------------------------------------------
# 5) 저장
# --------------------------------------------
df["Date"] = datetime.now().strftime("%Y-%m-%d %H:%M")
df.to_csv(os.path.join(DATA_DIR, "global_rank.csv"), index=False)

print("✅ 글로벌 종합 랭킹 업데이트 완료 — data/global_rank.csv 생성됨")
