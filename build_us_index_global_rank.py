import pandas as pd
import yfinance as yf
import requests
from pathlib import Path
import time

DATA_DIR = Path("data")
DATA_DIR.mkdir(exist_ok=True)

USER_AGENT = "Mozilla/5.0"


# -----------------------------------------------------------
# 유틸: HTML 테이블 읽기 (403 방지)
# -----------------------------------------------------------
def safe_read_html(url: str):
    headers = {"User-Agent": USER_AGENT}
    resp = requests.get(url, headers=headers, timeout=10)
    resp.raise_for_status()
    # FutureWarning 회피는 굳이 안 해도 되지만, 구조는 유지
    return pd.read_html(resp.text)


def clean_tickers(raw_list) -> list:
    """
    티커 문자열 클린업:
    - NaN 제거
    - 대문자 변환
    - 공백 제거
    - '2000' 같은 쓰레기 값 제거
    """
    s = pd.Series(raw_list, dtype="string")
    s = s.dropna().astype(str).str.upper().str.strip()
    s = s[s.str.len() > 0]
    s = s[s != "2000"]
    return s.unique().tolist()


def find_ticker_col(df: pd.DataFrame):
    """
    위키 테이블에서 티커 컬럼 자동 찾기:
    - 컬럼 이름에 'symbol' 또는 'ticker' 포함
    - 없으면 None
    """
    for c in df.columns:
        name = str(c).lower()
        if "symbol" in name or "ticker" in name:
            return c
    return None


# -----------------------------------------------------------
# S&P500
# -----------------------------------------------------------
def fetch_sp500() -> list:
    try:
        url = "https://en.wikipedia.org/wiki/List_of_S%26P_500_companies"
        tables = safe_read_html(url)

        tickers: list[str] = []
        for df in tables:
            col = find_ticker_col(df)
            if col is None:
                continue
            tickers.extend(df[col].tolist())

        tickers = clean_tickers(tickers)
        print(f"[INFO] S&P500 티커 수집 완료: {len(tickers)}")
        return tickers
    except Exception as e:
        print(f"[WARN] S&P500 티커 수집 실패: {e}")
        return []


# -----------------------------------------------------------
# NASDAQ100
# -----------------------------------------------------------
def fetch_nasdaq100() -> list:
    try:
        url = "https://en.wikipedia.org/wiki/Nasdaq-100"
        tables = safe_read_html(url)

        tickers: list[str] = []
        for df in tables:
            col = find_ticker_col(df)
            if col is None:
                continue
            tickers.extend(df[col].tolist())

        tickers = clean_tickers(tickers)
        print(f"[INFO] NASDAQ100 티커 수집 완료: {len(tickers)}")
        return tickers
    except Exception as e:
        print(f"[WARN] NASDAQ100 티커 수집 실패: {e}")
        return []


# -----------------------------------------------------------
# Russell 2000 – 사용자 제공 CSV
# -----------------------------------------------------------
def fetch_russell2000() -> list:
    path = DATA_DIR / "russell2000_tickers.csv"
    if not path.exists():
        print(f"[WARN] russell2000_tickers.csv 파일이 없습니다: {path}")
        return []
    try:
        df = pd.read_csv(path)
        if "Ticker" not in df.columns:
            print("[WARN] russell2000_tickers.csv 에 'Ticker' 컬럼이 없습니다.")
            return []
        tickers = clean_tickers(df["Ticker"].tolist())
        print(f"[INFO] Russell2000 티커 수집 완료 (CSV 기반): {len(tickers)}")
        return tickers
    except Exception as e:
        print(f"[WARN] Russell2000 CSV 읽기 실패: {e}")
        return []


# -----------------------------------------------------------
# yfinance 재무 수집
# -----------------------------------------------------------
def fetch_financials(ticker: str) -> dict:
    """
    yfinance info 기반 기본 재무/밸류 + MoneyChung 스코어에 필요한 최소 컬럼 수집
    """
    base = {
        "Ticker": ticker,
        "Name": "",
        "Sector": "",
        "MarketCap": None,
        "PER": None,
        "PSR": None,
        "PBR": None,
        "EPS_TTM": None,
        "EPS_Fwd": None,
        "Revenue_Growth(%)": 0.0,
        "Profit_Margin(%)": 0.0,
        "ROE(%)": 0.0,
        "DividendYield(%)": 0.0,
        # 추가 지표 (룰/스코어 강화용)
        "OperatingMargin(%)": 0.0,
        "DebtToEquity": None,
        "FreeCashFlowMargin": 0.0,
        "PEG": None,
        "EV_EBITDA": None,
    }

    try:
        t = yf.Ticker(ticker)
        info = t.info  # yfinance 최신 버전에서는 경고가 있을 수 있음

        base["Name"] = info.get("shortName", "") or ""
        base["Sector"] = info.get("sector", "") or ""
        base["MarketCap"] = info.get("marketCap", None)

        base["PER"] = info.get("trailingPE", None)
        base["PSR"] = info.get("priceToSalesTrailing12Months", None)
        base["PBR"] = info.get("priceToBook", None)

        base["EPS_TTM"] = info.get("trailingEps", None)
        base["EPS_Fwd"] = info.get("forwardEps", None)

        # 성장률
        rev_growth = info.get("revenueGrowth", None)
        if rev_growth is not None:
            base["Revenue_Growth(%)"] = float(rev_growth) * 100.0

        profit_m = info.get("profitMargins", None)
        if profit_m is not None:
            base["Profit_Margin(%)"] = float(profit_m) * 100.0

        # 수익성
        roe = info.get("returnOnEquity", None)
        if roe is not None:
            base["ROE(%)"] = float(roe) * 100.0

        # 배당
        div_y = info.get("dividendYield", None)
        if div_y is not None:
            base["DividendYield(%)"] = float(div_y) * 100.0

        # 추가: 운영마진, 부채비율, FCF 마진, PEG, EV/EBITDA
        opm = info.get("operatingMargins", None)
        if opm is not None:
            base["OperatingMargin(%)"] = float(opm) * 100.0

        dte = info.get("debtToEquity", None)
        if dte is not None:
            base["DebtToEquity"] = float(dte)

        total_rev = info.get("totalRevenue", None)
        fcf = info.get("freeCashflow", None)
        if total_rev not in (None, 0) and fcf is not None:
            try:
                base["FreeCashFlowMargin"] = float(fcf) / float(total_rev) * 100.0
            except Exception:
                pass

        peg = info.get("pegRatio", None)
        if peg is not None:
            base["PEG"] = float(peg)

        ev_ebitda = info.get("enterpriseToEbitda", None)
        if ev_ebitda is not None:
            base["EV_EBITDA"] = float(ev_ebitda)

        return base

    except Exception as e:
        print(f"[WARN] {ticker} 재무 수집 실패, 기본값 사용: {e}")
        return base


# -----------------------------------------------------------
# 본 처리
# -----------------------------------------------------------
def main():
    print("=== 미국 지수 기반 글로벌 랭크 생성 시작 ===")

    # 1) 지수별 티커 수집
    sp500 = fetch_sp500()
    nasdaq = fetch_nasdaq100()
    russell = fetch_russell2000()

    print(f"[TICKERS] S&P500: {len(sp500)}")
    print(f"[TICKERS] NASDAQ100: {len(nasdaq)}")
    print(f"[TICKERS] Russell2000: {len(russell)}")

    # 2) 인덱스 맵(us_index_tickers.csv) 생성 (Ticker + Index)
    rows = []
    for t in sp500:
        rows.append({"Ticker": t, "Index": "SP500"})
    for t in nasdaq:
        rows.append({"Ticker": t, "Index": "NDX100"})
    for t in russell:
        rows.append({"Ticker": t, "Index": "RUSSELL2000"})

    df_index = pd.DataFrame(rows)
    if not df_index.empty:
        df_index["Ticker"] = (
            df_index["Ticker"].astype(str).str.upper().str.strip()
        )
        df_index.drop_duplicates(subset=["Ticker", "Index"], inplace=True)

    df_index.to_csv(DATA_DIR / "us_index_tickers.csv", index=False, encoding="utf-8-sig")
    print(f"[INDEX] us_index_tickers.csv 생성 완료 → {DATA_DIR / 'us_index_tickers.csv'}")

    # 3) 전체 유니버스 티커
    all_tickers = sorted(df_index["Ticker"].unique().tolist())
    print(f"[TICKERS] 전체 유니크 티커 수: {len(all_tickers)}")

    # 4) yfinance 재무 수집
    fin_rows = []
    total = len(all_tickers)
    for i, tkr in enumerate(all_tickers, 1):
        print(f"[FIN] {i}/{total} 수집 중… {tkr}")
        fin_rows.append(fetch_financials(tkr))
        time.sleep(0.4)  # 과도한 차단 방지

    df = pd.DataFrame(fin_rows)

    # 5) MoneyChung_Score 기초 버전 (대시보드에서 정교하게 다시 계산됨)
    df["MoneyChung_Score"] = (
        df["Revenue_Growth(%)"].fillna(0) * 0.4
        + df["ROE(%)"].fillna(0) * 0.4
        + df["Profit_Margin(%)"].fillna(0) * 0.2
    )

    # 6) 저장
    df.to_csv(DATA_DIR / "global_rank.csv", index=False, encoding="utf-8-sig")
    print(f"[GLOBAL] global_rank.csv 생성 완료 → {DATA_DIR / 'global_rank.csv'}")
    print("=== 작업 완료 ===")


if __name__ == "__main__":
    main()

