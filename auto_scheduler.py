# auto_scheduler.py — MoneyChung 스캐너 빌더
#
# 역할:
#   1) data/global_rank.csv 를 "읽어서"만 사용 (절대 덮어쓰지 않음)
#   2) 아래 4개 CSV를 생성:
#        - eps_history.csv
#        - fear_scan.csv
#        - dividend_scan.csv
#        - rule40_scan.csv
#
#   ※ Russell 2000 포함 전체 유니버스는
#      build_us_index_global_rank.py 만이 global_rank.csv 를 생성하도록 설계.

from pathlib import Path
import pandas as pd

DATA_DIR = Path("data")
DATA_DIR.mkdir(exist_ok=True)


# -----------------------------------------------------------
# 공통: global_rank 로드
# -----------------------------------------------------------
def load_global_rank() -> pd.DataFrame | None:
    path = DATA_DIR / "global_rank.csv"
    if not path.exists():
        print(f"[ERROR] global_rank.csv 파일이 없습니다: {path}")
        return None

    df = pd.read_csv(path)

    if "Ticker" in df.columns:
        df["Ticker"] = df["Ticker"].astype(str).str.upper().str.strip()

    return df


# -----------------------------------------------------------
# 1) EPS History (단순 버전: TTM/Fwd + 성장률 추정)
# -----------------------------------------------------------
def build_eps_history(df: pd.DataFrame) -> None:
    cols = []
    for c in ["Ticker", "Name", "Sector", "EPS_TTM", "EPS_Fwd", "Revenue_Growth(%)", "ROE(%)"]:
        if c in df.columns:
            cols.append(c)

    if not cols:
        print("[EPS] 사용할 컬럼이 없어 eps_history.csv를 생성하지 않습니다.")
        return

    out = df[cols].copy()

    # EPS 성장률 추정: (Fwd / TTM - 1) * 100
    if "EPS_TTM" in out.columns and "EPS_Fwd" in out.columns:
        ttm = pd.to_numeric(out["EPS_TTM"], errors="coerce")
        fwd = pd.to_numeric(out["EPS_Fwd"], errors="coerce")
        with pd.option_context("mode.use_inf_as_na", True):
            eps_g = (fwd / ttm - 1.0) * 100.0
        out["EPS_Growth_Est(%)"] = eps_g.round(2)

    out = out.sort_values("Ticker").reset_index(drop=True)

    path = DATA_DIR / "eps_history.csv"
    out.to_csv(path, index=False, encoding="utf-8-sig")
    print(f"[EPS] eps_history.csv 생성 완료 → {path}")


# -----------------------------------------------------------
# 2) Dividend Scan (고배당 + 저평가 스캐너)
# -----------------------------------------------------------
def build_dividend_scan(df: pd.DataFrame) -> None:
    if "DividendYield(%)" not in df.columns:
        print("[DIV] global_rank.csv 에 'DividendYield(%)' 컬럼이 없습니다. dividend_scan.csv 생략.")
        return

    d = df.copy()

    # 숫자 컬럼 변환
    d["DividendYield(%)"] = pd.to_numeric(d["DividendYield(%)"], errors="coerce")
    if "PER" in d.columns:
        d["PER"] = pd.to_numeric(d["PER"], errors="coerce")
    if "EPS_TTM" in d.columns:
        d["EPS_TTM"] = pd.to_numeric(d["EPS_TTM"], errors="coerce")

    # 배당률 3% 이상, EPS>0, PER>0 필터
    cond = d["DividendYield(%)"] >= 3.0
    if "EPS_TTM" in d.columns:
        cond &= d["EPS_TTM"] > 0
    if "PER" in d.columns:
        cond &= d["PER"] > 0

    d = d[cond].copy()

    if d.empty:
        print("[DIV] 조건에 맞는 종목이 없어 dividend_scan.csv가 비어있습니다.")
        # 그래도 빈 파일 구조라도 저장
        path = DATA_DIR / "dividend_scan.csv"
        d.to_csv(path, index=False, encoding="utf-8-sig")
        print(f"[DIV] 빈 dividend_scan.csv 저장 → {path}")
        return

    # PER < 전체 중위값 → 저평가 가정
    if "PER" in d.columns:
        per_median = d["PER"].median(skipna=True)
        d = d[d["PER"] <= per_median].copy()

    # dashboard용: DividendYield (0~1) 컬럼도 같이 제공 (대시보드에서 %로 다시 변환)
    d["DividendYield"] = (d["DividendYield(%)"] / 100.0).round(4)

    # 정렬: 배당수익률 내림차순, 그다음 MoneyChung_Score 있으면 같이
    if "MoneyChung_Score" in d.columns:
        d = d.sort_values(
            ["DividendYield(%)", "MoneyChung_Score"],
            ascending=[False, False],
        )
    else:
        d = d.sort_values("DividendYield(%)", ascending=False)

    path = DATA_DIR / "dividend_scan.csv"
    d.to_csv(path, index=False, encoding="utf-8-sig")
    print(f"[DIV] dividend_scan.csv 생성 완료 → {path}")


# -----------------------------------------------------------
# 3) Fear Scan (공포 구간 우량주 스캐너: 저PER + 성장/수익성)
# -----------------------------------------------------------
def build_fear_scan(df: pd.DataFrame) -> None:
    d = df.copy()

    # 숫자 변환
    for col in ["PER", "Revenue_Growth(%)", "ROE(%)", "Profit_Margin(%)", "MoneyChung_Score"]:
        if col in d.columns:
            d[col] = pd.to_numeric(d[col], errors="coerce")

    # 기본 필터:
    #   - PER>0 & PER <= 전체 30% 분위수 → 저밸류
    #   - Revenue_Growth(%) > 0 → 매출 성장
    #   - ROE(%) > 10 또는 Profit_Margin(%) > 5 → 일정 수준 수익성
    cond = pd.Series(True, index=d.index)

    if "PER" in d.columns:
        per_pos = d["PER"] > 0
        per_q30 = d["PER"].quantile(0.3)
        cond &= per_pos & (d["PER"] <= per_q30)

    if "Revenue_Growth(%)" in d.columns:
        cond &= d["Revenue_Growth(%)"] > 0

    if "ROE(%)" in d.columns or "Profit_Margin(%)" in d.columns:
        roe_ok = d["ROE(%)"] > 10 if "ROE(%)" in d.columns else False
        pm_ok = d["Profit_Margin(%)"] > 5 if "Profit_Margin(%)" in d.columns else False
        cond &= (roe_ok | pm_ok)

    d = d[cond].copy()

    if d.empty:
        print("[FEAR] 조건에 맞는 종목이 없어 fear_scan.csv가 비어있습니다.")
        path = DATA_DIR / "fear_scan.csv"
        d.to_csv(path, index=False, encoding="utf-8-sig")
        print(f"[FEAR] 빈 fear_scan.csv 저장 → {path}")
        return

    # 정렬: MoneyChung_Score가 있으면 그걸 기준으로
    if "MoneyChung_Score" in d.columns:
        d = d.sort_values("MoneyChung_Score", ascending=False)
    elif "Revenue_Growth(%)" in d.columns:
        d = d.sort_values("Revenue_Growth(%)", ascending=False)

    # 상위 200개 정도만
    d = d.head(200).reset_index(drop=True)

    path = DATA_DIR / "fear_scan.csv"
    d.to_csv(path, index=False, encoding="utf-8-sig")
    print(f"[FEAR] fear_scan.csv 생성 완료 → {path}")


# -----------------------------------------------------------
# 4) Rule of 40 스캐너
#    Rule40 = Revenue_Growth(%) + Margin(%)
#    Margin은 OperatingMargin(%) → Profit_Margin(%) 순으로 사용
# -----------------------------------------------------------
def build_rule40_scan(df: pd.DataFrame) -> None:
    d = df.copy()

    for col in ["Revenue_Growth(%)", "OperatingMargin(%)", "Profit_Margin(%)"]:
        if col in d.columns:
            d[col] = pd.to_numeric(d[col], errors="coerce")

    if "Revenue_Growth(%)" not in d.columns:
        print("[R40] 'Revenue_Growth(%)' 컬럼이 없어 rule40_scan.csv 생략.")
        return

    # 마진 후보 선택
    if "OperatingMargin(%)" in d.columns:
        margin = d["OperatingMargin(%)"]
    elif "Profit_Margin(%)" in d.columns:
        margin = d["Profit_Margin(%)"]
    else:
        print("[R40] 마진 컬럼이 없어 rule40_scan.csv 생략.")
        return

    d["Rule40"] = d["Revenue_Growth(%)"].fillna(0) + margin.fillna(0)

    # Rule40 >= 0 이상, 그중 >= 40 우선
    d_pos = d[d["Rule40"] >= 0].copy()
    if d_pos.empty:
        print("[R40] 유효한 Rule40 데이터가 없어 rule40_scan.csv가 비어있습니다.")
        path = DATA_DIR / "rule40_scan.csv"
        d_pos.to_csv(path, index=False, encoding="utf-8-sig")
        print(f"[R40] 빈 rule40_scan.csv 저장 → {path}")
        return

    d_pos["Rule40_OK"] = d_pos["Rule40"] >= 40

    # 정렬: Rule40_OK(True 먼저) → Rule40 큰 순 → Revenue_Growth 큰 순
    d_pos = d_pos.sort_values(
        ["Rule40_OK", "Rule40", "Revenue_Growth(%)"],
        ascending=[False, False, False],
    )

    path = DATA_DIR / "rule40_scan.csv"
    d_pos.to_csv(path, index=False, encoding="utf-8-sig")
    print(f"[R40] rule40_scan.csv 생성 완료 → {path}")


# -----------------------------------------------------------
# main
# -----------------------------------------------------------
def main():
    print("=== MoneyChung Auto Scheduler 시작 ===")

    df = load_global_rank()
    if df is None or df.empty:
        print("[MAIN] global_rank.csv 가 없거나 비어 있습니다. 먼저 build_us_index_global_rank.py를 실행하세요.")
        return

    # 여기서는 global_rank.csv 를 절대 덮어쓰지 않는다.

    build_eps_history(df)
    build_dividend_scan(df)
    build_fear_scan(df)
    build_rule40_scan(df)

    print("=== MoneyChung Auto Scheduler 종료 ===")


if __name__ == "__main__":
    main()
