import pandas as pd

df = pd.read_csv("data/global_rank.csv")

# EPS 성장률 계산
df["EPS_Growth(%)"] = ((df["EPS_Fwd"] / df["EPS_TTM"]) - 1) * 100

# 시총 규모 기준
large = df[df["MarketCap"] >= 2e11]      # Mega / Large Cap
mid   = df[(df["MarketCap"] >= 2e10) & (df["MarketCap"] < 2e11)]
small = df[(df["MarketCap"] < 2e10)]

# 성장주 Top10 (매출 + EPS 성장률)
growth = df[(df["Revenue_Growth(%)"] >= 20) & (df["EPS_Growth(%)"] >= 20)]
growth = growth.sort_values("MoneyChung_Score", ascending=False).head(10)

# 가치주 Top10 (PER 낮음 + PBR 낮음 + ROE 높음)
value = df[(df["PER"] <= 15) & (df["PBR"] <= 2.5) & (df["ROE(%)"] >= 12)]
value = value.sort_values("MoneyChung_Score", ascending=False).head(10)

# 미드캡 Top10
mid = mid.sort_values("MoneyChung_Score", ascending=False).head(10)

# 스몰캡 Top10
small = small.sort_values("MoneyChung_Score", ascending=False).head(10)

# 저장
growth.to_csv("data/rank_growth_top10.csv", index=False)
value.to_csv("data/rank_value_top10.csv", index=False)
mid.to_csv("data/rank_midcap_top10.csv", index=False)
small.to_csv("data/rank_smallcap_top10.csv", index=False)

print("✅ 분류 Top10 랭킹 생성 완료")
