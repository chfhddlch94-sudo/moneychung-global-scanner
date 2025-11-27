# build_russell_from_iwm.py
# IWM(아이셰어즈 Russell 2000 ETF) 보유종목을 이용해
# data/russell2000_tickers.csv 생성
#
# 참고: IWM은 Russell 2000 지수를 추종하는 ETF라서
#       실제 Russell 2000 구성과 거의 동일한 소형주 바스켓을 제공함. 

from pathlib import Path

import pandas as pd
from yahooquery import Ticker

DATA_DIR = Path("data")
DATA_DIR.mkdir(exist_ok=True)


def build_russell_from_iwm():
    print("=== IWM 보유종목 기반 Russell2000 유사 티커 생성 시작 ===")

    # 1) IWM ETF 정보 조회
    try:
        t = Ticker("IWM")
        info = t.fund_holding_info
    except Exception as e:
        print(f"[IWM][ERROR] yahooquery 조회 실패: {e}")
        return

    # 2) 구조 체크
    if not isinstance(info, dict) or "IWM" not in info:
        print("[IWM][ERROR] fund_holding_info 안에 'IWM' 키가 없습니다.")
        return

    if "holdings" not in info["IWM"]:
        print("[IWM][ERROR] 'holdings' 데이터가 없습니다.")
        return

    raw_holdings = info["IWM"]["holdings"]

    # 3) DataFrame으로 변환
    df = pd.DataFrame(raw_holdings)

    if "symbol" not in df.columns:
        print("[IWM][ERROR] holdings 안에 'symbol' 컬럼이 없습니다.")
        print("실제 컬럼:", list(df.columns))
        return

    # 4) 티커만 추출 → Ticker 컬럼으로 이름 변경
    df_tickers = (
        df[["symbol"]]
        .rename(columns={"symbol": "Ticker"})
        .dropna()
        .drop_duplicates()
        .sort_values("Ticker")
    )

    out_path = DATA_DIR / "russell2000_tickers.csv"
    df_tickers.to_csv(out_path, index=False, encoding="utf-8-sig")

    print(f"[IWM] 총 {len(df_tickers)}개 티커 저장 완료 → {out_path}")
    print("=== 작업 완료 ===")


if __name__ == "__main__":
    build_russell_from_iwm()
