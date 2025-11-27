import gspread
from oauth2client.service_account import ServiceAccountCredentials
import json

# Load config
with open("config.json", "r", encoding="utf-8") as f:
    cfg = json.load(f)

scope = [
    "https://www.googleapis.com/auth/spreadsheets",
    "https://www.googleapis.com/auth/drive"
]

creds = ServiceAccountCredentials.from_json_keyfile_name("moneychung-cred.json", scope)
gc = gspread.authorize(creds)

sh = gc.open_by_url(cfg["sheet_url"])

def ensure_sheet(title, header):
    try:
        ws = sh.worksheet(title)
    except:
        ws = sh.add_worksheet(title=title, rows="2000", cols="50")
    ws.update("A1", [header])

ensure_sheet("Universe", ["Ticker", "Name", "Sector", "MarketCap", "Country"])
ensure_sheet("Financials", ["Ticker", "Revenue_TTM", "EPS_TTM", "EPS_Fwd", "ROE", "OPM"])
ensure_sheet("Valuation", ["Ticker", "PER", "PEG", "EV_EBITDA", "PBR", "FCF_Margin"])

print("✅ 시트 구조 자동 생성 완료")
