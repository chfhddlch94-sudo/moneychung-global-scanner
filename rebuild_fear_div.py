# rebuild_fear_div.py
# data/global_rank.csv 기준으로
#   - fear_scan.csv (공포 매수 스캔)
#   - dividend_scan.csv (고배당 + 저평가 스캔)
# 을 다시 생성하는 보조 스크립트

from pathlib import Path
import pandas as pd

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"

GLOBAL_CSV = DATA_DIR / "global_rank.csv"
FEAR_CSV   = DATA_DIR / "fear_scan.csv"
DIV_CSV    = DATA_DIR / "dividend_scan.csv"


def to_num(df: pd.DataFrame, cols):
    for c in cols:
        if c in df.columns:
            df[c] = pd.to_numeric(df[c], errors="coerce")
    return df


def rebuild_dividend_scan(df_global: pd.DataFrame, top_n: int = 50) -> pd.DataFrame:
    """
    고배당 + 저평가 스캔
    - 1순위: Dividend_Yield(%)가 있으면 고배당 위주
    - 없으면 PER, PBR, Profit_Margin(%) 기준으로 '저평가 + 흑자'를 근사
    """
    df = df_global.copy()
    df = to_num(df, ["PER", "PBR", "Dividend_Yield(%)", "Profit_Margin(%)"])

    if "Dividend_Yield(%)" in df.columns:
        # 배당 수익률 2% 이상, 흑자, PER 양수
        mask = pd.Series(True, index=df.index)
        mask &= df["Dividend_Yield(%)"].fillna(0) >= 2

        if "Profit_Margin(%)" in df.columns:
            mask &= df["Profit_Margin(%)"].fillna(-999) >= 0

        if "PER" in df.columns:
            mask &= df["PER"].fillna(-1) > 0

        df = df[mask].copy()

        # 고배당 + 저평가 순으로 정렬
        sort_cols = []
        ascending = []
        sort_cols.append("Dividend_Yield(%)"); ascending.append(False)
        if "PBR" in df.columns:
            sort_cols.append("PBR"); ascending.append(True)
        if "PER" in df.columns:
            sort_cols.append("PER"); ascending.append(True)

        if sort_cols:
            df = df.sort_values(sort_cols, ascending=ascending)
    else:
        # 배당 데이터가 없을 때: PER·PBR·흑자로 '저평가 배당 가능주' 근사
        mask = pd.Series(True, index=df.index)
        if "PER" in df.columns:
            mask &= (df["PER"] > 0) & (df["PER"] < 15)
        if "PBR" in df.columns:
            mask &= (df["PBR"] > 0) & (df["PBR"] < 2.0)
        if "Profit_Margin(%)" in df.columns:
            mask &= df["Profit_Margin(%)"] >= 0

        df = df[mask].copy()

        sort_cols = []
        ascending = []
        if "PBR" in df.columns:
            sort_cols.append("PBR"); ascending.append(True)
        if "PER" in df.columns:
            sort_cols.append("PER"); ascending.append(True)

        if sort_cols:
            df = df.sort_values(sort_cols, ascending=ascending)

    return df.head(top_n)


def rebuild_fear_scan(df_global: pd.DataFrame, top_n: int = 50) -> pd.DataFrame:
    """
    공포 매수 스캔 (근사)
    - 매출 성장률은 괜찮은데 (>= 10%)
    - 흑자이거나 흑자 근처
    - PER·PBR이 낮거나, MoneyChung_Score가 낮은 종목 중심
    실제 '공포 지수'는 아니지만, '펀더멘털 대비 저평가' 컨셉으로 근사.
    """
    df = df_global.copy()
    df = to_num(df, ["PER", "PBR", "Revenue_Growth(%)", "Profit_Margin(%)", "MoneyChung_Score"])

    mask = pd.Series(True, index=df.index)
    if "Revenue_Growth(%)" in df.columns:
        mask &= df["Revenue_Growth(%)"].fillna(0) >= 10  # 어느 정도 성장
    if "Profit_Margin(%)" in df.columns:
        mask &= df["Profit_Margin(%)"].fillna(-999) >= -5  # 적자 폭이 너무 크지 않게

    df = df[mask].copy()

    # 정렬 기준: (1) MoneyChung_Score 낮은 순, (2) PER, (3) PBR
    sort_cols = []
    ascending = []
    if "MoneyChung_Score" in df.columns:
        sort_cols.append("MoneyChung_Score"); ascending.append(True)
    if "PER" in df.columns:
        sort_cols.append("PER"); ascending.append(True)
    if "PBR" in df.columns:
        sort_cols.append("PBR"); ascending.append(True)

    if sort_cols:
        df = df.sort_values(sort_cols, ascending=ascending)

    return df.head(top_n)


def main():
    print("=== global_rank 기반 고배당/공포 스캔 재생성 시작 ===")

    if not GLOBAL_CSV.exists():
        print(f"[ERROR] {GLOBAL_CSV} 파일이 없습니다. 먼저 auto_scheduler.py 등을 돌려 global_rank.csv를 생성하세요.")
        return

    df_global = pd.read_csv(GLOBAL_CSV)

    # 고배당 + 저평가
    df_div = rebuild_dividend_scan(df_global, top_n=50)
    df_div.to_csv(DIV_CSV, index=False, encoding="utf-8-sig")
    print(f"[DIV] 고배당 + 저평가 스캔 {len(df_div)}종목 저장 완료 → {DIV_CSV}")

    # 공포 매수
    df_fear = rebuild_fear_scan(df_global, top_n=50)
    df_fear.to_csv(FEAR_CSV, index=False, encoding="utf-8-sig")
    print(f"[FEAR] 공포 매수 스캔 {len(df_fear)}종목 저장 완료 → {FEAR_CSV}")

    print("=== 작업 완료 ===")


if __name__ == "__main__":
    main()
