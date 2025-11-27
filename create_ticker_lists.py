import pandas as pd

# ===== S&P 500 (Wikipedia → 차단 대비 → GitHub Mirrored CSV 사용) =====
sp500_url = "https://raw.githubusercontent.com/datasets/s-and-p-500-companies/master/data/constituents_symbols.txt"
sp500 = pd.read_csv(sp500_url, header=None)[0].tolist()

# ===== DOW 30 (Static CSV Mirror) =====
dow_url = "https://raw.githubusercontent.com/datasets/dow-jones-industrial-average/master/data/djia.csv"
dow = pd.read_csv(dow_url)
dow_list = dow["Symbol"].dropna().unique().tolist()

# ===== Russell 1000 (IWB ETF Holdings Mirror CSV) =====
rus_url = "https://raw.githubusercontent.com/etfcsv/holdings/master/holdings/IWB.csv"
rus = pd.read_csv(rus_url)
rus_list = rus["Ticker"].dropna().unique().tolist()

# ===== 저장 =====
pd.Series(sp500).to_csv("data/tickers_sp500.csv", index=False, header=False)
pd.Series(dow_list).to_csv("data/tickers_dow30.csv", index=False, header=False)
pd.Series(rus_list).to_csv("data/tickers_russell3000.csv", index=False, header=False)

print("✅ 티커 다운로드 완료")
print(f"S&P500: {len(sp500)} 종목")
print(f"DOW30: {len(dow_list)} 종목")
print(f"Russell1000 기반: {len(rus_list)} 종목")
