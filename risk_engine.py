import io
import math
from pathlib import Path

import pandas as pd
import requests

DATA_DIR = Path("data")
DATA_DIR.mkdir(exist_ok=True)


# -----------------------------------------------------------
# FRED 유틸
#   - 각 시리즈는 FRED CSV를 직접 다운로드 (API 키 불필요)
#   - 예) https://fred.stlouisfed.org/graph/fredgraph.csv?id=DGS10
# -----------------------------------------------------------
FRED_BASE = "https://fred.stlouisfed.org/graph/fredgraph.csv"


def fetch_fred_series(series_id: str, start: str | None = None) -> pd.DataFrame:
    """
    FRED 시리즈를 CSV로 다운로드해서 DataFrame으로 반환
    컬럼: date, <series_id>
    """
    params = {"id": series_id}
    url = FRED_BASE
    resp = requests.get(url, params=params, timeout=15)
    resp.raise_for_status()

    df = pd.read_csv(io.StringIO(resp.text))
    # 일반적으로 첫 컬럼은 DATE, 두 번째 컬럼이 시리즈 값
    if df.shape[1] < 2:
        raise ValueError(f"Unexpected FRED format for {series_id}")

    df = df.rename(columns={df.columns[0]: "date", df.columns[1]: series_id})
    df["date"] = pd.to_datetime(df["date"], errors="coerce")
    df[series_id] = pd.to_numeric(df[series_id], errors="coerce")

    df = df.dropna(subset=["date"])
    if start is not None:
        df = df[df["date"] >= pd.to_datetime(start)]

    df = df.sort_values("date").reset_index(drop=True)
    return df


def pct_change_yoy(df: pd.DataFrame, col: str, new_col: str) -> pd.DataFrame:
    """
    전년동월대비(12개월 전 대비 %) 계산
    """
    df = df.copy()
    df[new_col] = df[col].pct_change(periods=12) * 100.0
    return df


def scale_risk(val: float | None, low: float, high: float) -> float | None:
    """
    val 을 [low, high] 범위 기준으로 10~90 점수로 스케일링.
    - low 이하면 10
    - high 이상이면 90
    - 중간은 선형 보간
    """
    if val is None or pd.isna(val):
        return None
    if val <= low:
        return 10.0
    if val >= high:
        return 90.0
    ratio = (val - low) / (high - low)
    return 10.0 + 80.0 * ratio


def calc_rate_risk(ten_yield: float | None) -> float | None:
    # 10년물 1% 이하 → 매우 저금리(리스크 낮음), 6% 이상 → 고금리(리스크 높음)
    return scale_risk(ten_yield, low=1.0, high=6.0)


def calc_vol_risk(vix: float | None) -> float | None:
    # VIX 10 이하 → 매우 안정, 40 이상 → 극단적 공포
    return scale_risk(vix, low=10.0, high=40.0)


def calc_inflation_risk(cpi_yoy: float | None) -> float | None:
    # CPI YoY 0% 이하 → 디플레 리스크(다른 의미지만 일단 낮은 리스크로 간주),
    # 8% 이상 → 고인플레이션 리스크
    return scale_risk(cpi_yoy, low=0.0, high=8.0)


def calc_macro_risk(unemp: float | None) -> float | None:
    # 실업률 3% 이하 → 매우 타이트, 9% 이상 → 불황
    return scale_risk(unemp, low=3.0, high=9.0)


def calc_liquidity_risk(fed_funds: float | None) -> float | None:
    # 기준금리 0% 부근 → 유동성 풍부, 6% 이상 → 유동성 타이트
    return scale_risk(fed_funds, low=0.0, high=6.0)


def compute_market_risk(df: pd.DataFrame) -> pd.DataFrame:
    """
    MoneyChung Market Risk Score 계산
    MarketRiskScore =
        0.30 * Rate_Risk +
        0.25 * Volatility_Risk +
        0.15 * Inflation_Risk +
        0.15 * Macro_Risk +
        0.15 * Liquidity_Risk
    """
    df = df.copy()

    df["rate_risk"] = df["ten_year_yield"].apply(calc_rate_risk)
    df["vol_risk"] = df["VIX"].apply(calc_vol_risk)
    df["inflation_risk"] = df["cpi_yoy"].apply(calc_inflation_risk)
    df["macro_risk"] = df["unemployment_rate"].apply(calc_macro_risk)
    df["liquidity_risk"] = df["fed_funds"].apply(calc_liquidity_risk)

    scores: list[float | None] = []
    for _, row in df.iterrows():
        parts = [
            (row.get("rate_risk"), 0.30),
            (row.get("vol_risk"), 0.25),
            (row.get("inflation_risk"), 0.15),
            (row.get("macro_risk"), 0.15),
            (row.get("liquidity_risk"), 0.15),
        ]
        num = 0.0
        den = 0.0
        for v, w in parts:
            if v is not None and not (isinstance(v, float) and math.isnan(v)):
                num += v * w
                den += w
        if den == 0:
            scores.append(None)
        else:
            scores.append(num / den)

    df["market_risk_score"] = scores
    return df


def main():
    print("=== MoneyChung Market Risk Engine 실행 시작 ===")

    # -------------------------------------------------------
    # 1) FRED 데이터 다운로드
    #    - DGS10    : 10년물 국채금리 (%)
    #    - VIXCLS   : VIX (공포지수)
    #    - CPIAUCSL : CPI 레벨
    #    - CPILFESL : Core CPI 레벨
    #    - PCEPI    : PCE 레벨
    #    - UNRATE   : 실업률 (%)
    #    - FEDFUNDS : 연준 기준금리 (%)
    # -------------------------------------------------------
    start_date = "2015-01-01"  # 필요하면 과거 길게 늘리면 됨

    print("[FRED] DGS10 (10Y) 다운로드 중…")
    df_dgs10 = fetch_fred_series("DGS10", start=start_date)

    print("[FRED] VIXCLS (VIX) 다운로드 중…")
    df_vix = fetch_fred_series("VIXCLS", start=start_date)

    print("[FRED] CPIAUCSL (CPI) 다운로드 중…")
    df_cpi = fetch_fred_series("CPIAUCSL", start=start_date)

    print("[FRED] CPILFESL (Core CPI) 다운로드 중…")
    df_core = fetch_fred_series("CPILFESL", start=start_date)

    print("[FRED] PCEPI (PCE) 다운로드 중…")
    df_pce = fetch_fred_series("PCEPI", start=start_date)

    print("[FRED] UNRATE (실업률) 다운로드 중…")
    df_unemp = fetch_fred_series("UNRATE", start=start_date)

    print("[FRED] FEDFUNDS (기준금리) 다운로드 중…")
    df_fed = fetch_fred_series("FEDFUNDS", start=start_date)

    # -------------------------------------------------------
    # 2) CPI / Core CPI / PCE YoY 계산
    # -------------------------------------------------------
    df_cpi = pct_change_yoy(df_cpi, "CPIAUCSL", "cpi_yoy")
    df_core = pct_change_yoy(df_core, "CPILFESL", "core_cpi_yoy")
    df_pce = pct_change_yoy(df_pce, "PCEPI", "pce_yoy")

    df_cpi = df_cpi[["date", "cpi_yoy"]]
    df_core = df_core[["date", "core_cpi_yoy"]]
    df_pce = df_pce[["date", "pce_yoy"]]

    df_unemp = df_unemp[["date", "UNRATE"]].rename(columns={"UNRATE": "unemployment_rate"})
    df_fed = df_fed[["date", "FEDFUNDS"]].rename(columns={"FEDFUNDS": "fed_funds"})

    # -------------------------------------------------------
    # 3) 일별 베이스 프레임 구성: 10년물 + VIX
    # -------------------------------------------------------
    df_base = pd.merge(df_dgs10, df_vix, on="date", how="outer")
    df_base = df_base.sort_values("date").reset_index(drop=True)
    df_base = df_base.rename(columns={"DGS10": "ten_year_yield", "VIXCLS": "VIX"})

    # -------------------------------------------------------
    # 4) 월별 지표들(물가/실업률/기준금리)을
    #    최근 값으로 backward fill (merge_asof)
    # -------------------------------------------------------
    df_base = df_base.sort_values("date")

    for df_macro in [df_cpi, df_core, df_pce, df_unemp, df_fed]:
        df_macro.sort_values("date", inplace=True)

    df_base = pd.merge_asof(df_base, df_cpi, on="date", direction="backward")
    df_base = pd.merge_asof(df_base, df_core, on="date", direction="backward")
    df_base = pd.merge_asof(df_base, df_pce, on="date", direction="backward")
    df_base = pd.merge_asof(df_base, df_unemp, on="date", direction="backward")
    df_base = pd.merge_asof(df_base, df_fed, on="date", direction="backward")

    # 추가 지표: 실질금리 (대략 10Y - CPI YoY)
    df_base["real_rate"] = df_base["ten_year_yield"] - df_base["cpi_yoy"]

    # -------------------------------------------------------
    # 5) 최근 N년만 사용 (차트/속도 고려)
    # -------------------------------------------------------
    if not df_base.empty:
        max_date = df_base["date"].max()
        cutoff = max_date - pd.Timedelta(days=3 * 365)
        df_base = df_base[df_base["date"] >= cutoff].reset_index(drop=True)

    # -------------------------------------------------------
