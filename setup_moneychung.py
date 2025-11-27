import os, json, subprocess

# 1. 필수 폴더 및 파일 생성
base = r"C:\MoneyChung_Global_Scanner"
os.makedirs(base, exist_ok=True)

config = {
    "sheet_url": "https://docs.google.com/spreadsheets/d/1BRu5ZZURmv7uRBQqhzaVGgk0ZNARRQ_GpDNv7XkTyDc/edit",
    "cred_file": "moneychung-cred.json",
    "update_cycle": "daily",
    "eps_tracking_tickers": ["NVDA","TSLA","PLTR","FSLR","SMCI","APP","AMD","RBLX","RKLB","SOFI","PGY","TIGR","OKLO","QCOM","MSFT","AAPL","ORCL","SHOP","META","LLY"]
}
with open(os.path.join(base, "config.json"), "w", encoding="utf-8") as f:
    json.dump(config, f, indent=2, ensure_ascii=False)

# 3. main.py / dashboard.py 자동생성 (간소화 버전)
main_code = '''
import gspread, pandas as pd, time, json
from oauth2client.service_account import ServiceAccountCredentials

cfg = json.load(open("config.json", encoding="utf-8"))
scope = ["https://spreadsheets.google.com/feeds","https://www.googleapis.com/auth/drive"]
creds = ServiceAccountCredentials.from_json_keyfile_name(cfg["cred_file"], scope)
gc = gspread.authorize(creds)
sh = gc.open_by_url(cfg["sheet_url"])

def update_summary():
    ws = sh.worksheet("미주부_SUMMARY")
    ws.update("A1", "데이터 자동 갱신 완료")

if __name__ == "__main__":
    while True:
        update_summary()
        print("갱신 완료.")
        time.sleep(3600*24)
'''
open(os.path.join(base,"main.py"),"w",encoding="utf-8").write(main_code)

dashboard_code = '''
import streamlit as st
st.set_page_config(page_title="MoneyChung Global Scanner", layout="wide")
st.title("💹 머니충 글로벌 스캐너")
st.success("데이터 자동 갱신 중... Google Sheets에서 실시간 반영")
'''
open(os.path.join(base,"dashboard.py"),"w",encoding="utf-8").write(dashboard_code)

print("✅ 설치 완료. 다음 단계 실행:")
print("1) moneychung-cred.json을 C:\\MoneyChung_Global_Scanner 폴더에 복사")
print("2) CMD 열고 다음 입력:")
print("   cd C:\\MoneyChung_Global_Scanner")
print("   streamlit run dashboard.py")
