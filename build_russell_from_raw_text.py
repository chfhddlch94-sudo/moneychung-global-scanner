# build_russell_from_raw_text.py
# data/russell_raw.txt 에 붙여 넣은 IWM 텍스트에서
# 티커만 골라 data/russell2000_tickers.csv 생성

from pathlib import Path
import re
import pandas as pd

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
DATA_DIR.mkdir(exist_ok=True)

RAW_FILE = DATA_DIR / "russell_raw.txt"
OUT_CSV  = DATA_DIR / "russell2000_tickers.csv"


def build_from_raw_file():
    print("=== russell_raw.txt → Russell 2000 티커 추출 시작 ===")

    if not RAW_FILE.exists():
        print(f"[ERROR] {RAW_FILE} 파일이 없습니다.")
        print("→ C:\\MoneyChung_Global_Scanner\\data 폴더에 russell_raw.txt 를 만들고,")
        print("   IWM 텍스트 전체를 그대로 붙여 넣은 뒤 다시 실행하세요.")
        return

    # 1) 텍스트 읽기
    text = RAW_FILE.read_text(encoding="utf-8", errors="ignore")

    # 2) 콤마를 공백으로 치환 후 공백 기준 토큰화
    tokens = text.replace(",", " ").split()

    # 3) '대문자/숫자 1~6자리'만 티커 후보로 사용
    pat = re.compile(r"^[A-Z0-9]{1,6}$")
    bad_words = {"TICKER", "Ticker", "TICKERS", "--"}

    tickers = set()
    for t in tokens:
        if t in bad_words:
            continue
        if pat.match(t):
            tickers.add(t)

    tickers = sorted(tickers)
    print(f"[INFO] 추출된 유니크 티커 수: {len(tickers)}")

    # 4) CSV 저장
    df = pd.DataFrame({"Ticker": tickers})
    OUT_CSV.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(OUT_CSV, index=False, encoding="utf-8-sig")

    print(f"[OK] russell2000_tickers.csv 생성 완료 → {OUT_CSV}")
    print("=== 작업 완료 ===")


if __name__ == "__main__":
    build_from_raw_file()
