# dashboard.py — MoneyChung 글로벌 스캐너 + Market Risk (확장판)
import sys
import subprocess
from pathlib import Path

import pandas as pd
import streamlit as st

# ------------------------------------------------------------
# 기본 설정
# ------------------------------------------------------------
DATA_DIR = Path("data")
DATA_DIR.mkdir(exist_ok=True)

st.set_page_config(page_title="MoneyChung Global Scanner", layout="wide")
st.title("📊 MoneyChung 글로벌 스캐너 대시보드")

# Dow 30 티커 (2025 기준, 필요시 수동 업데이트)
DOW30_TICKERS = [
    "AAPL", "AMGN", "AXP", "BA", "CAT",
    "CRM", "CSCO", "CVX", "DIS", "DOW",
    "GS", "HD", "HON", "IBM", "INTC",
    "JNJ", "JPM", "KO", "MCD", "MMM",
    "MRK", "MSFT", "NKE", "PG", "TRV",
    "UNH", "V", "VZ", "WBA", "WMT",
]

# ------------------------------------------------------------
# 유틸: 외부 파이썬 스크립트 실행
# ------------------------------------------------------------
def run_py(script_name: str, cwd: Path = Path(".")) -> tuple[int, str, str]:
    """
    같은 파이썬 인터프리터(sys.executable)로 스크립트 실행.
    return: (returncode, stdout, stderr)
    """
    py = sys.executable
    try:
        proc = subprocess.run(
            [py, str(cwd / script_name)],
            cwd=str(cwd),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        return proc.returncode, proc.stdout, proc.stderr
    except Exception as e:
        return 1, "", f"[run_py ERROR] {e}"

# ------------------------------------------------------------
# 유틸: CSV 로더 (캐시)
# ------------------------------------------------------------
@st.cache_data(show_spinner=False, ttl=60)
def load_csv(path: Path):
    if path.exists():
        try:
            return pd.read_csv(path)
        except Exception:
            return None
    return None

def load_all():
    return {
        "global": load_csv(DATA_DIR / "global_rank.csv"),
        "eps": load_csv(DATA_DIR / "eps_history.csv"),
        "fear": load_csv(DATA_DIR / "fear_scan.csv"),
        "div": load_csv(DATA_DIR / "dividend_scan.csv"),
        "rule40": load_csv(DATA_DIR / "rule40_scan.csv"),
        "risk": load_csv(DATA_DIR / "market_risk.csv"),
        "index_map": load_csv(DATA_DIR / "us_index_tickers.csv"),
        "russell_raw": load_csv(DATA_DIR / "russell2000_tickers.csv"),
    }

# ------------------------------------------------------------
# Risk 해석 텍스트 유틸 (MoneyChung 커스텀 룰)
# ------------------------------------------------------------
def describe_rate_level(yield_pct: float) -> str:
    if pd.isna(yield_pct):
        return "• 데이터 없음"
    y = float(yield_pct)
    if y < 2:
        return "• 초저금리 / 성장주 강한 우호 구간"
    elif y < 3:
        return "• 성장주 우호 (적정~양호)"
    elif y < 4:
        return "• 중립 구간 (성장주 부담 시작)"
    elif y < 5:
        return "• 고금리 구간 (성장주 밸류 압박)"
    else:
        return "• 매우 높은 금리 (성장주 고위험 구간)"

def describe_vix_level(vix: float) -> str:
    if pd.isna(vix):
        return "• 데이터 없음"
    v = float(vix)
    if v < 14:
        return "• 저변동 / Risk-On 환경"
    elif v < 20:
        return "• 보통 변동성 / 중립"
    elif v < 30:
        return "• 변동성 확대 / 조정·트레이딩 구간"
    else:
        return "• 공포 구간 / 방어·현금 비중 확대 권장"

def describe_risk_level(score: float) -> str:
    if pd.isna(score):
        return "• 데이터 없음"
    s = float(score)
    if s < 25:
        return "• 강한 Risk-On (성장주 비중 공격적으로 가능)"
    elif s < 50:
        return "• 중립 (평균적 시장 리스크)"
    elif s < 70:
        return "• 경계 구간 (성장주 비중 점진 축소 고려)"
    elif s < 85:
        return "• 위험 구간 (고밸류·적자 성장주는 특히 주의)"
    else:
        return "• 공포 구간 (현금·방어자산 비중 확대 권장)"

# ------------------------------------------------------------
# 상단 컨트롤바: 원클릭 수동 갱신
# ------------------------------------------------------------
st.markdown("### 🔧 수동 갱신")

colA, colB, colC = st.columns([1.4, 1.2, 3])

with colA:
    do_full_refresh = st.button(
        "🔄 전체 수동 갱신 (지수+재무 → 스캐너+Risk)",
    )

with colB:
    with st.expander("고급 옵션 (단계별 실행)", expanded=False):
        c1, c2, c3 = st.columns(3)
        with c1:
            do_index_fin = st.button("① 지수+재무만")
        with c2:
            do_calc = st.button("② 스캐너 계산만")
        with c3:
            do_risk = st.button("③ 리스크만")

log_box = st.empty()

def show_logs(title: str, code_txt: str, err_txt: str, rc: int):
    with log_box.container():
        st.caption(title)
        if code_txt.strip():
            st.code(code_txt, language="bash")
        if err_txt.strip():
            st.error("stderr:")
            st.code(err_txt, language="bash")
        if rc == 0:
            st.success("완료")
        else:
            st.warning(f"비정상 종료 (returncode={rc})")

ran_something = False

# ① 전체 수동 갱신: 지수+재무 → 스캐너 → 리스크
if do_full_refresh:
    ran_something = True

    with st.status("지수 티커+재무 수집 중 (build_us_index_global_rank.py)…", expanded=False):
        rc1, out1, err1 = run_py("build_us_index_global_rank.py", Path("."))
    show_logs("build_us_index_global_rank.py 로그", out1, err1, rc1)

    if rc1 == 0:
        with st.status("스캐너 계산 중 (auto_scheduler.py)…", expanded=False):
            rc2, out2, err2 = run_py("auto_scheduler.py", Path("."))
        show_logs("auto_scheduler.py 로그", out2, err2, rc2)
    else:
        st.error("지수/재무 수집 실패 → 스캐너 계산은 건너뜁니다.")
        rc2 = 1

    with st.status("시장 리스크 계산 중 (risk_engine.py)…", expanded=False):
        rc3, out3, err3 = run_py("risk_engine.py", Path("."))
    show_logs("risk_engine.py 로그", out3, err3, rc3)

# ② 지수+재무만
if (not do_full_refresh) and "do_index_fin" in locals() and do_index_fin:
    ran_something = True
    with st.status("지수 티커+재무 수집 중 (build_us_index_global_rank.py)…", expanded=False):
        rc1, out1, err1 = run_py("build_us_index_global_rank.py", Path("."))
    show_logs("build_us_index_global_rank.py 로그", out1, err1, rc1)

# ③ 스캐너 계산만
if (not do_full_refresh) and "do_calc" in locals() and do_calc:
    ran_something = True
    with st.status("스캐너 계산 중 (auto_scheduler.py)…", expanded=False):
        rc2, out2, err2 = run_py("auto_scheduler.py", Path("."))
    show_logs("auto_scheduler.py 로그", out2, err2, rc2)

# ④ 리스크만
if (not do_full_refresh) and "do_risk" in locals() and do_risk:
    ran_something = True
    with st.status("시장 리스크 계산 중 (risk_engine.py)…", expanded=False):
        rc3, out3, err3 = run_py("risk_engine.py", Path("."))
    show_logs("risk_engine.py 로그", out3, err3, rc3)

# 갱신 후 캐시 무효화
if ran_something:
    load_csv.clear()
    st.toast("데이터 캐시 초기화 완료. 최신 CSV를 다시 불러옵니다.", icon="✅")

# ------------------------------------------------------------
# 데이터 로드
# ------------------------------------------------------------
dfs = load_all()

# ------------------------------------------------------------
# 탭 구성
# ------------------------------------------------------------
tab1, tab2, tab3, tab4, tab5 = st.tabs([
    "🌍 Global Ranking",
    "📈 EPS Growth Tracker",
    "💰 Fear & Dividend Plays",
    "🔥 Rule of 40 Scanner",
    "⚠️ Market Risk (Macro+금리+VIX)",
])

# ------------------------------------------------------------
# 공통: 인덱스 필터용 유틸
# ------------------------------------------------------------
def filter_by_index_choice(df_global: pd.DataFrame,
                           index_map: pd.DataFrame | None,
                           russell_raw: pd.DataFrame | None,
                           choice: str) -> pd.DataFrame:
    """
    지수 필터: 전체 / S&P500 / NASDAQ100 / Dow30 / Russell2000
    - 기본은 us_index_tickers.csv 의 Index 컬럼 기준
    - Russell2000은 없을 경우 russell2000_tickers.csv를 보조적으로 사용
    """
    if df_global is None or len(df_global) == 0:
        return df_global

    df = df_global.copy()
    if "Ticker" not in df.columns:
        return df.head(0)

    df["Ticker"] = df["Ticker"].astype(str).str.upper().str.strip()

    if choice == "전체":
        return df

    tickers = []

    # 1) us_index_tickers.csv 기반 필터
    if index_map is not None and "Ticker" in index_map.columns and "Index" in index_map.columns:
        tmp = index_map.copy()
        tmp["Ticker"] = tmp["Ticker"].astype(str).str.upper().str.strip()
        tmp["Index"] = tmp["Index"].astype(str).str.upper().str.strip()

        if choice == "S&P 500":
            tickers = tmp[tmp["Index"] == "SP500"]["Ticker"].unique().tolist()
        elif choice == "NASDAQ 100":
            tickers = tmp[tmp["Index"] == "NDX100"]["Ticker"].unique().tolist()
        elif choice == "Russell 2000":
            tickers = tmp[tmp["Index"] == "RUSSELL2000"]["Ticker"].unique().tolist()

    # 2) Dow 30은 하드코딩 리스트
    if choice == "Dow 30":
        tickers = [t.upper() for t in DOW30_TICKERS]

    # 3) Russell 2000 보조: us_index_tickers에 정보가 없을 때 CSV 직접 사용
    if choice == "Russell 2000" and (not tickers) and russell_raw is not None and "Ticker" in russell_raw.columns:
        tmp_r = russell_raw.copy()
        tmp_r["Ticker"] = tmp_r["Ticker"].astype(str).str.upper().str.strip()
        tickers = tmp_r["Ticker"].unique().tolist()
        st.info("us_index_tickers.csv에 RUSSELL2000 정보가 없어 russell2000_tickers.csv 기준으로 필터합니다.")

    if not tickers:
        st.warning(f"{choice} 티커 정보를 찾을 수 없습니다. (us_index_tickers.csv / russell2000_tickers.csv 확인 필요)")
        return df.head(0)

    out = df[df["Ticker"].isin(tickers)].copy()

    if len(out) == 0 and choice == "Russell 2000":
        st.warning("Russell2000 티커와 global_rank.csv가 매칭되는 종목이 없습니다. (데이터 수집 상태를 확인하세요.)")

    return out

# ------------------------------------------------------------
# 1) 글로벌 랭킹 (C안: 인덱스 필터)
# ------------------------------------------------------------
with tab1:
    st.subheader("🌍 글로벌 종합 랭킹 (MoneyChung Score 기준)")

    df_global = dfs["global"]
    index_map = dfs["index_map"]
    russell_raw = dfs["russell_raw"]

    if df_global is not None and len(df_global) > 0:
        # 인덱스 필터 선택
        col_f1, col_f2 = st.columns([2, 1])
        with col_f1:
            index_choice = st.selectbox(
                "지수 필터",
                ["전체", "S&P 500", "NASDAQ 100", "Dow 30", "Russell 2000"],
                index=0,
            )
        with col_f2:
            top_n = st.number_input("표시 개수 (상위 N개)", min_value=20, max_value=500, value=100, step=10)

        df_f = filter_by_index_choice(df_global, index_map, russell_raw, index_choice)

        if df_f is None or len(df_f) == 0:
            st.warning("표시할 종목이 없습니다. (CSV / 인덱스 매핑 상태를 확인하세요.)")
        else:
            df = df_f.copy()

            # 컬럼 이름 통일
            # 성장률 후보
            growth_col = None
            for c in ["Revenue_Growth(%)", "Revenue_Growth", "Sales_Growth(%)", "sales_growth", "revenue_growth"]:
                if c in df.columns:
                    growth_col = c
                    break
            # ROE 후보
            roe_col = None
            for c in ["ROE(%)", "ROE", "roe"]:
                if c in df.columns:
                    roe_col = c
                    break

            # MoneyChung_Score 정렬용 컬럼
            if "MoneyChung_Score" in df.columns:
                df["__MC_SCORE__"] = df["MoneyChung_Score"].fillna(-1e9)
            else:
                df["__MC_SCORE__"] = 0.0

            if growth_col is not None:
                df["__GROWTH__"] = df[growth_col].fillna(-1e9)
            else:
                df["__GROWTH__"] = 0.0

            if roe_col is not None:
                df["__ROE__"] = df[roe_col].fillna(-1e9)
            else:
                df["__ROE__"] = 0.0

            df_sorted = df.sort_values(
                ["__MC_SCORE__", "__GROWTH__", "__ROE__"],
                ascending=[False, False, False],
            ).drop(columns=["__MC_SCORE__", "__GROWTH__", "__ROE__"])

            df_top = df_sorted.head(int(top_n))

            st.dataframe(df_top, height=600)
            st.caption(
                "※ 정렬 우선순위: MoneyChung_Score → 매출성장률(%) → ROE(%)  "
                "(해당 컬럼이 없으면 0으로 간주)"
            )
    else:
        st.warning("⏳ 아직 global_rank.csv 데이터가 없습니다. 상단 수동 갱신을 먼저 실행하세요.")

# ------------------------------------------------------------
# 2) EPS 성장률 추적
# ------------------------------------------------------------
with tab2:
    st.subheader("📈 EPS 성장률 추적")
    df_eps = dfs["eps"]
    if df_eps is not None and len(df_eps) > 0:
        st.dataframe(df_eps, height=420)
        try:
            tickers = sorted(df_eps["Ticker"].dropna().unique().tolist())
            sel = st.selectbox("🔍 티커 선택", tickers)
            st.dataframe(df_eps[df_eps["Ticker"] == sel], height=300)
        except Exception:
            pass
    else:
        st.info("eps_history.csv가 없습니다. 상단의 수동 갱신으로 생성하세요.")

# ------------------------------------------------------------
# 3) 공포 / 배당 (배당률 표시 포함)
# ------------------------------------------------------------
with tab3:
    st.subheader("💰 Fear & Dividend 스캐닝")

    c1, c2 = st.columns(2)

    # 공포 스캔
    with c1:
        st.write("📉 공포 매수 스캔 (Fear Scan)")
        df_fear = dfs["fear"]
        if df_fear is not None and len(df_fear) > 0:
            st.dataframe(df_fear, height=380)
        else:
            st.info("fear_scan.csv가 없습니다. 상단의 수동 갱신으로 생성하세요.")

    # 배당 스캔
    with c2:
        st.write("💸 고배당 + 저평가 스캔 (Dividend Scan)")
        df_div = dfs["div"]
        if df_div is not None and len(df_div) > 0:
            df_d = df_div.copy()

            # 배당률 컬럼 탐색
            div_candidates = [
                "DividendYield",
                "Dividend_Yield",
                "DividendYield(%)",
                "Dividend_Yield(%)",
                "ForwardDividendYield",
                "DividendYield_TTM",
            ]
            div_col = None
            for c in div_candidates:
                if c in df_d.columns:
                    div_col = c
                    break

            if div_col is not None:
                try:
                    y = pd.to_numeric(df_d[div_col], errors="coerce")
                    max_v = y.max()
                    if pd.isna(max_v):
                        df_d["배당수익률(%)"] = None
                    else:
                        # 값이 0~0.5 사이면 0.xx로 들어온 걸로 보고 ×100
                        if max_v <= 0.5:
                            df_d["배당수익률(%)"] = (y * 100).round(2)
                        else:
                            df_d["배당수익률(%)"] = y.round(2)

                        # 배당수익률 컬럼 앞으로 당기기
                        cols = list(df_d.columns)
                        if "배당수익률(%)" in cols:
                            cols.remove("배당수익률(%)")
                            df_d = df_d[["배당수익률(%)"] + cols]
                except Exception:
                    pass
            else:
                st.warning("배당률 컬럼(DividendYield / Dividend_Yield 등)을 찾을 수 없습니다. dividend_scan.csv 컬럼명을 확인하세요.")

            st.dataframe(df_d, height=380)
            st.caption("※ 배당수익률(%) = 배당률 컬럼을 자동 인식하여 %, 단위로 환산해 표시합니다.")
        else:
            st.info("dividend_scan.csv가 없습니다. 상단의 수동 갱신으로 생성하세요.")

# ------------------------------------------------------------
# 4) Rule of 40 스캐너
# ------------------------------------------------------------
with tab4:
    st.subheader("🔥 Rule of 40 스캐너")
    df_r40 = dfs["rule40"]
    if df_r40 is not None and len(df_r40) > 0:
        st.dataframe(df_r40, height=520)
        st.caption("※ RuleOf40 = Revenue_Growth + 마진(FCF_Margin / OPM / Profit_Margin 중 존재하는 컬럼)")
    else:
        st.warning("rule40_scan.csv가 없습니다. 상단의 수동 갱신으로 데이터를 먼저 생성하세요.")

# ------------------------------------------------------------
# 5) Market Risk + Macro 지표
# ------------------------------------------------------------
with tab5:
    st.subheader("⚠️ MoneyChung Market Risk Engine (금리 + VIX + Macro)")

    df_risk = dfs["risk"]
    if df_risk is None or len(df_risk) == 0:
        st.warning("market_risk.csv가 없습니다. 상단에서 ③ 리스크만 또는 전체 수동 갱신을 실행하세요.")
    else:
        df_r = df_risk.copy()
        # 날짜 파싱 시도
        if "date" in df_r.columns:
            try:
                df_r["date"] = pd.to_datetime(df_r["date"])
            except Exception:
                pass

        latest = df_r.iloc[-1]

        # 주요 3지표: 10년 금리, VIX, Market Risk Score
        c1, c2, c3 = st.columns(3)
        with c1:
            if "ten_year_yield" in latest:
                st.metric(
                    "미국 10년물 금리 (최근)",
                    f"{float(latest['ten_year_yield']):.2f} %",
                )
                st.caption(describe_rate_level(latest["ten_year_yield"]))
            else:
                st.metric("미국 10년물 금리 (최근)", "N/A")

        with c2:
            if "VIX" in latest:
                st.metric(
                    "VIX (최근)",
                    f"{float(latest['VIX']):.2f}",
                )
                st.caption(describe_vix_level(latest["VIX"]))
            else:
                st.metric("VIX (최근)", "N/A")

        with c3:
            if "market_risk_score" in latest:
                st.metric(
                    "MoneyChung Market Risk Score",
                    f"{float(latest['market_risk_score']):.1f} / 100",
                )
                st.caption(describe_risk_level(latest["market_risk_score"]))
            else:
                st.metric("MoneyChung Market Risk Score", "N/A")

        st.divider()

        # 추가 Macro 지표 (옵션) — risk_engine.py가 생성한 컬럼이 있을 때만 표시
        macro_cols = {
            "cpi_yoy": "미국 CPI YoY (%)",
            "core_cpi_yoy": "Core CPI YoY (%)",
            "pce_yoy": "PCE YoY (%)",
            "fed_funds": "연준 기준금리 (%)",
            "unemployment_rate": "실업률 (%)",
            "ism_mfg": "ISM 제조업 PMI",
            "ism_services": "ISM 서비스 PMI",
            "high_yield_spread": "하이일드 스프레드 (bp)",
        }

        available_macros = [k for k in macro_cols.keys() if k in df_r.columns]

        if len(available_macros) > 0:
            st.markdown("#### 📊 추가 거시지표 (있을 경우 자동 표시)")
            cols_macro = st.columns(min(4, len(available_macros)))
            for i, key in enumerate(available_macros):
                val = latest[key]
                label = macro_cols[key]
                with cols_macro[i % len(cols_macro)]:
                    try:
                        num = float(val)
                        st.metric(label, f"{num:.2f}")
                    except Exception:
                        st.metric(label, str(val))
        else:
            st.info("현재 market_risk.csv에 추가 Macro 컬럼이 없습니다. risk_engine.py에서 CPI·실업률 등의 컬럼을 추가하면 자동으로 여기 표시됩니다.")

        st.divider()
        st.caption("※ 해석 기준은 MoneyChung 커스텀 룰(경험 기반 스코어링)입니다.")

        # 차트: 날짜 인덱스로 리스크·금리·VIX 및 일부 Macro 표시
        try:
            plot_cols = []
            for c in ["market_risk_score", "ten_year_yield", "VIX"]:
                if c in df_r.columns:
                    plot_cols.append(c)
            # Macro 중 일부를 함께 보고 싶다면 아래에서 선택
            for c in ["cpi_yoy", "fed_funds", "unemployment_rate"]:
                if c in df_r.columns:
                    plot_cols.append(c)

            if "date" in df_r.columns and len(plot_cols) > 0:
                df_plot = df_r.set_index("date")[plot_cols]
                st.line_chart(df_plot, height=320)
            else:
                st.dataframe(df_r, height=320)
        except Exception:
            st.dataframe(df_r, height=320)
