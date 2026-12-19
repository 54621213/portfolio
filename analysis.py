"""Reproducible, Python-first U.S. Treasury yield and duration-risk analysis.

Run from this directory with: python analysis.py
The only raw series is FRED DGS10. All historical transformations are explicit.
"""
from pathlib import Path
import sqlite3
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib import font_manager

ROOT = Path(__file__).resolve().parent
RAW = ROOT / "data" / "raw" / "DGS10.csv"
OUT = ROOT / "outputs"
OUT.mkdir(exist_ok=True)
for candidate in [r"C:\Windows\Fonts\msyh.ttc", r"C:\Windows\Fonts\msyhl.ttc"]:
    if Path(candidate).exists():
        font_manager.fontManager.addfont(candidate)
        plt.rcParams["font.family"] = font_manager.FontProperties(fname=candidate).get_name()
        break
plt.rcParams["axes.unicode_minus"] = False
plt.rcParams["figure.dpi"] = 160
plt.rcParams["savefig.bbox"] = "tight"
plt.rcParams["axes.spines.top"] = False
plt.rcParams["axes.spines.right"] = False

if not RAW.exists():
    raise FileNotFoundError("Fetch the public FRED DGS10 CSV using download_data.py")
raw = pd.read_csv(RAW, na_values=["."])
raw.columns = ["date", "yield_pct"]
raw["date"] = pd.to_datetime(raw["date"], errors="coerce")
raw["yield_pct"] = pd.to_numeric(raw["yield_pct"], errors="coerce")
raw = raw.dropna().drop_duplicates("date").sort_values("date")
df = raw.loc[raw["date"].between("2000-01-01","2026-12-17")].copy().set_index("date")
df["daily_change_pp"] = df["yield_pct"].diff()
df["rolling_20d_vol_pp"] = df["daily_change_pp"].rolling(20, min_periods=15).std()
df["rolling_60d_vol_pp"] = df["daily_change_pp"].rolling(60, min_periods=45).std()
df["yield_3m_change_pp"] = df["yield_pct"].diff(63)
df["regime"] = pd.cut(
    df["yield_pct"], bins=[-np.inf, 2, 4, np.inf],
    labels=["Below 2%", "2%-4%", "4% or higher"], right=False
)
df["illustrative_bond_return_decimal"] = -7.0 * df["daily_change_pp"] / 100.0
df["illustrative_cumulative_index"] = (1 + df["illustrative_bond_return_decimal"].fillna(0)).cumprod()
df.to_csv(OUT / "daily_risk_metrics.csv", float_format="%.6f")
with sqlite3.connect(OUT / "treasury_yield_analysis.sqlite") as con:
    df.reset_index().to_sql("daily_metrics", con, if_exists="replace", index=False)

monthly = df["yield_pct"].resample("ME").last().dropna().to_frame("month_end_yield_pct")
monthly["monthly_change_pp"] = monthly["month_end_yield_pct"].diff()
monthly["monthly_yield_vol_12m_pp"] = monthly["monthly_change_pp"].rolling(12, min_periods=8).std()
monthly["regime"] = pd.cut(
    monthly["month_end_yield_pct"], bins=[-np.inf, 2, 4, np.inf],
    labels=["Below 2%", "2%-4%", "4% or higher"], right=False
)
monthly.to_csv(OUT / "monthly_summary.csv", float_format="%.6f")

palette = ["#347C89", "#C68A3A", "#445A72"]
fig, ax = plt.subplots(figsize=(12, 5.6))
ax.plot(df.index, df.yield_pct, color=palette[0], lw=1.05, label="10Y Treasury yield")
ax.axhline(2, ls="--", color="#8999A2", lw=.8)
ax.axhline(4, ls="--", color="#8999A2", lw=.8)
ax.set(title="U.S. 10-year Treasury yield since 2000", ylabel="Yield (%)", xlabel="Date")
ax.legend(frameon=False)
fig.tight_layout()
fig.savefig(OUT / "01_yield_history.png")
plt.close(fig)

fig, ax = plt.subplots(figsize=(12, 4.8))
ax.plot(df.index, df.rolling_20d_vol_pp * np.sqrt(252), color=palette[1], lw=1, label="20-day annualized yield-change volatility")
ax.plot(df.index, df.rolling_60d_vol_pp * np.sqrt(252), color=palette[2], lw=1, alpha=.85, label="60-day annualized yield-change volatility")
ax.set(title="Rate volatility regimes", ylabel="Annualized volatility (percentage points)", xlabel="Date")
ax.legend(frameon=False, ncol=2)
fig.tight_layout()
fig.savefig(OUT / "02_rate_volatility.png")
plt.close(fig)

fig, ax = plt.subplots(figsize=(12, 4.8))
ax.plot(df.index, df.yield_3m_change_pp, color=palette[0], lw=1)
ax.axhline(1, color=palette[1], ls="--", lw=.9, label="+1 pp over ~3 months")
ax.axhline(-1, color=palette[1], ls=":", lw=.9, label="-1 pp over ~3 months")
ax.fill_between(df.index, df.yield_3m_change_pp, 0, where=df.yield_3m_change_pp.ge(1), color=palette[1], alpha=.18)
ax.fill_between(df.index, df.yield_3m_change_pp, 0, where=df.yield_3m_change_pp.le(-1), color=palette[2], alpha=.15)
ax.set(title="Three-month changes in the 10-year yield", ylabel="Change (percentage points)", xlabel="Date")
ax.legend(frameon=False, ncol=2)
fig.tight_layout()
fig.savefig(OUT / "03_rate_shocks.png")
plt.close(fig)

fig, ax = plt.subplots(figsize=(9, 4.8))
counts = df["regime"].value_counts().reindex(["Below 2%", "2%-4%", "4% or higher"])
bars = ax.bar(counts.index.astype(str), counts.values, color=palette)
ax.bar_label(bars, fmt="%d days", padding=4)
ax.set(title="Observed trading-day distribution by yield regime", ylabel="Trading days", xlabel="Descriptive yield regime")
fig.tight_layout()
fig.savefig(OUT / "04_yield_regimes.png")
plt.close(fig)

recent = df.tail(252)
metrics = {
    "data_start": str(df.index.min().date()),
    "data_end": str(df.index.max().date()),
    "trading_days": int(len(df)),
    "yield_mean_pct": round(float(df.yield_pct.mean()), 3),
    "yield_median_pct": round(float(df.yield_pct.median()), 3),
    "yield_min_pct": round(float(df.yield_pct.min()), 3),
    "yield_max_pct": round(float(df.yield_pct.max()), 3),
    "latest_yield_pct": round(float(df.yield_pct.iloc[-1]), 3),
    "latest_20d_vol_annualized_pp": round(float(df.rolling_20d_vol_pp.iloc[-1] * np.sqrt(252)), 3),
    "largest_3m_increase_pp": round(float(df.yield_3m_change_pp.max()), 3),
    "largest_3m_decrease_pp": round(float(df.yield_3m_change_pp.min()), 3),
    "recent_1pp_shock_days_approx": int(recent.daily_change_pp.abs().ge(1.0).sum()),
    "illustrative_duration_years": 7.0,
}
pd.Series(metrics, name="value").to_csv(OUT / "headline_metrics.csv")
print(pd.Series(metrics).to_string())
print(f"Charts saved under {OUT}")
