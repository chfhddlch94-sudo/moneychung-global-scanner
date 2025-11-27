# ============================================
# eps_tracker.py | MoneyChung Global Scanner (보강판)
# ============================================

import gspread
from oauth2client.service_account import ServiceAccountCredentials
import pandas as pd
import yfinance as yf
from datetime import datetime
import os

# -----------------------------
# ① 구글 시트 연결 설정
# -----------------------------
scope = ["https://spreadsheets.google.com/feeds", "https://www.googleapis.com/auth/drive"]
cred_path = "moneychung-cred.json"
sheet_url = "https://docs.google.com/spreadsheets/d/1BRu5ZZURmv7uRBQqhzaVGgk0ZNARRQ_GpDNv7XkTyDc/edit"

creds = ServiceAccountCredentials.from_json_keyfile_name(cred_path, scope)
client = gspread.authorize(creds)
sheet = client.open_by_url(sheet_url)
ticker_sheet = sheet.worksheet("EPS_Tickers")

# -----------------------------
# ② 티커 목록 불러오기
# -----------------------------
tickers = [t.strip().upper() for t in ticker_sheet.col_values(1) if t and t.strip() != "Ticker"]
if not tickers:
    tickers = [
        "NVDA", "AMD", "SMCI", "MPWR", "FSLR", "ORCL", "PLTR", "RBLX", "PGY", "SOFI",
        "SYM", "RKLB", "TIGR", "APP", "TSLA", "LLY", "ASML", "ADBE", "NOW", "SHOP"
    ]

# -----------------------------
# ③ EPS 성장률 데이터 수집
# -----------------------------
eps_data = []
print("▶ EPS 데이터 수집 중...")

for t in tickers:
    try:
        info = yf.Ticker(t).info
        eps_fwd = info.get("forwardEps", None)
        eps_ttm = info.get("trailingEps", None)
        eps_growth = None
        if eps_ttm and eps_fwd and eps_ttm > 0:
            eps_growth = ((eps_fwd - eps_ttm) / eps_ttm) * 100
        eps_data.append({
            "Ticker": t,
            "EPS_TTM": eps_ttm,
            "EPS_Fwd": eps_fwd,
            "EPS_Growth(%)": round(eps_growth, 2) if eps_growth else None,
            "Status": "OK"
        })
    except Exception as e:
        eps_data.append({
            "Ticker": t,
            "EPS_TTM": None,
            "EPS_Fwd": None,
            "EPS_Growth(%)": None,
            "Status": f"Error: {e}"
        })

# -----------------------------
# ④ 로그 저장
# -----------------------------
df = pd.DataFrame(eps_data)
df["Date"] = datetime.now().strftime("%Y-%m-%d %H:%M")

os.makedirs("data", exist_ok=True)
log_path = os.path.join("data", "eps_history.csv")

if os.path.exists(log_path):
    old_df = pd.read_csv(log_path)
    combined = pd.concat([old_df, df], ignore_index=True)
else:
    combined = df

combined.to_csv(log_path, index=False, encoding="utf-8-sig")

# -----------------------------
# ⑤ 요약 출력
# -----------------------------
print("✅ EPS 추적 완료 — data/eps_history.csv 생성 또는 갱신됨")
print(df.head(5))
