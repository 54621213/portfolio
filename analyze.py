"""SQL-first customer and order analytics on UCI Online Retail II.

Run from this folder: python analyze.py
Downloads are intentionally kept out of version control; see download_data.py.
"""
from pathlib import Path
import sqlite3
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib import font_manager

ROOT = Path(__file__).resolve().parent
RAW = ROOT / "data" / "raw" / "online_retail_ii.xlsx"
OUT = ROOT / "outputs"
OUT.mkdir(exist_ok=True)
DB = OUT / "retail_analysis.sqlite"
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
    raise FileNotFoundError("Download the source workbook with download_data.py")

book = pd.read_excel(RAW, sheet_name=None, engine="openpyxl")
raw = pd.concat(book.values(), ignore_index=True)
raw.columns = [str(c).strip().lower().replace(" ", "_") for c in raw.columns]
raw = raw.rename(columns={"customer_id": "customer_id", "invoiceno": "invoice"})
required = {"invoice", "stockcode", "description", "quantity", "invoicedate", "price", "customer_id", "country"}
missing = required - set(raw.columns)
if missing:
    raise ValueError(f"Unexpected source schema, missing {sorted(missing)}; saw {list(raw.columns)}")

raw["invoice"] = raw["invoice"].astype("string").str.strip()
raw["stockcode"] = raw["stockcode"].astype("string").str.strip()
raw["description"] = raw["description"].astype("string").str.strip()
raw["country"] = raw["country"].astype("string").str.strip()
raw["invoicedate"] = pd.to_datetime(raw["invoicedate"], errors="coerce")
raw["quantity"] = pd.to_numeric(raw["quantity"], errors="coerce")
raw["price"] = pd.to_numeric(raw["price"], errors="coerce")
raw["customer_id"] = pd.to_numeric(raw["customer_id"], errors="coerce").astype("Int64")

quality = {
    "source_rows": int(len(raw)),
    "duplicate_rows": int(raw.duplicated().sum()),
    "cancelled_invoice_rows": int(raw.invoice.str.upper().str.startswith("C", na=False).sum()),
    "nonpositive_quantity_rows": int(raw.quantity.le(0).sum()),
    "nonpositive_price_rows": int(raw.price.le(0).sum()),
    "missing_customer_id_rows": int(raw.customer_id.isna().sum()),
    "unparseable_dates": int(raw.invoicedate.isna().sum()),
}
data = raw.drop_duplicates().copy()
data = data.loc[
    data["invoice"].notna()
    & ~data["invoice"].str.upper().str.startswith("C", na=False)
    & data["invoicedate"].notna()
    & data["quantity"].gt(0)
    & data["price"].gt(0)
    & data["stockcode"].notna()
    & data["description"].notna()
].copy()
data["line_revenue"] = data["quantity"] * data["price"]
data = data.rename(columns={"stockcode": "stock_code", "invoicedate": "invoice_date"})
data["invoice_date"] = data["invoice_date"].dt.strftime("%Y-%m-%d %H:%M:%S")
data["description"] = data["description"].astype(str)
data["country"] = data["country"].astype(str)

with sqlite3.connect(DB) as con:
    data.to_sql("order_lines", con, if_exists="replace", index=False, chunksize=25_000)
    con.executescript("""
        CREATE INDEX IF NOT EXISTS idx_lines_invoice ON order_lines(invoice);
        CREATE INDEX IF NOT EXISTS idx_lines_customer_date ON order_lines(customer_id, invoice_date);
        CREATE INDEX IF NOT EXISTS idx_lines_product ON order_lines(stock_code);
    """)
    def sql(q):
        return pd.read_sql_query(q, con)
    monthly = sql("""
        SELECT strftime('%Y-%m', invoice_date) AS month,
               ROUND(SUM(line_revenue), 2) AS revenue,
               COUNT(DISTINCT invoice) AS orders,
               COUNT(DISTINCT customer_id) AS buyers,
               ROUND(SUM(line_revenue)/COUNT(DISTINCT invoice),2) AS aov
        FROM order_lines GROUP BY month ORDER BY month
    """)
    products = sql("""
        SELECT stock_code, description, SUM(line_revenue) AS revenue,
               SUM(quantity) AS units, COUNT(DISTINCT invoice) AS orders
        FROM order_lines
        WHERE stock_code NOT IN ('POST','DOT','M','BANK CHARGES','CRUK')
        GROUP BY stock_code, description ORDER BY revenue DESC
    """)
    countries = sql("""
        SELECT country, COUNT(DISTINCT invoice) AS orders,
               COUNT(DISTINCT customer_id) AS buyers,
               SUM(line_revenue) AS revenue,
               SUM(line_revenue)/COUNT(DISTINCT invoice) AS aov
        FROM order_lines GROUP BY country
        HAVING COUNT(DISTINCT invoice)>=100 ORDER BY revenue DESC LIMIT 12
    """)
    customer_sql = """
        SELECT customer_id,
               CAST(julianday((SELECT MAX(date(invoice_date)) FROM order_lines))
                 - julianday(MAX(date(invoice_date))) AS INTEGER) AS recency_days,
               COUNT(DISTINCT invoice) AS frequency,
               ROUND(SUM(line_revenue),2) AS monetary
        FROM order_lines WHERE customer_id IS NOT NULL GROUP BY customer_id
    """
    customers = sql(customer_sql)
    cohort = sql("""
        WITH cm AS (
          SELECT DISTINCT customer_id,date(invoice_date,'start of month') AS month
          FROM order_lines WHERE customer_id IS NOT NULL
        ),
        first_month AS (
          SELECT customer_id,MIN(month) AS cohort_month FROM cm GROUP BY customer_id
        ),
        active AS (
          SELECT f.cohort_month,m.month,
            ((CAST(strftime('%Y',m.month) AS INTEGER)-CAST(strftime('%Y',f.cohort_month) AS INTEGER))*12
             + CAST(strftime('%m',m.month) AS INTEGER)-CAST(strftime('%m',f.cohort_month) AS INTEGER)) AS cohort_index,
            COUNT(DISTINCT m.customer_id) AS customers
          FROM cm m JOIN first_month f USING(customer_id)
          GROUP BY f.cohort_month,m.month
        ),
        sizes AS (SELECT cohort_month,customers AS cohort_size FROM active WHERE cohort_index=0)
        SELECT a.cohort_month,a.cohort_index,a.customers,s.cohort_size,
               1.0*a.customers/s.cohort_size AS retention
        FROM active a JOIN sizes s USING(cohort_month)
        ORDER BY a.cohort_month,a.cohort_index
    """)
    quality["clean_positive_sales_rows"] = int(len(data))
    quality["identified_customers"] = int(data.customer_id.nunique())
    quality["orders"] = int(data.invoice.nunique())
    quality["countries"] = int(data.country.nunique())
    quality["sales_revenue"] = round(float(data.line_revenue.sum()), 2)
    quality["start_date"] = str(pd.to_datetime(data.invoice_date).min().date())
    quality["end_date"] = str(pd.to_datetime(data.invoice_date).max().date())

monthly.to_csv(OUT / "monthly_kpis.csv", index=False, encoding="utf-8-sig")
products.to_csv(OUT / "top_products.csv", index=False, encoding="utf-8-sig")
countries.to_csv(OUT / "country_kpis.csv", index=False, encoding="utf-8-sig")
customers.to_csv(OUT / "customer_rfm.csv", index=False, encoding="utf-8-sig")
cohort.to_csv(OUT / "cohort_retention.csv", index=False, encoding="utf-8-sig")
pd.Series(quality, name="value").to_csv(OUT / "data_quality_and_kpis.csv", encoding="utf-8-sig")

# Stable quartile scoring without dropping duplicate bin edges.
for col in ["recency_days", "frequency", "monetary"]:
    values = -customers[col] if col == "recency_days" else customers[col]
    customers[col + "_q"] = pd.qcut(values.rank(method="first"), 4, labels=False) + 1
customers["segment"] = np.select(
    [
        customers.recency_days_q.ge(4) & customers.frequency_q.ge(3),
        customers.recency_days_q.ge(3) & customers.frequency_q.ge(3),
        customers.recency_days_q.le(2) & customers.frequency_q.ge(3),
        customers.recency_days_q.le(2) & customers.frequency_q.le(2),
    ],
    ["活跃高频", "稳定复购", "近期沉睡", "低频待激活"],
    default="一般客户",
)
customers.to_csv(OUT / "customer_rfm_segments.csv", index=False, encoding="utf-8-sig")
seg = (customers.groupby("segment", observed=True).agg(customers=("customer_id", "count"),
        avg_orders=("frequency", "mean"), avg_revenue=("monetary", "mean"))
       .sort_values("customers", ascending=False).reset_index())
seg.to_csv(OUT / "rfm_segment_summary.csv", index=False, encoding="utf-8-sig")

cohort["cohort_month"] = cohort["cohort_month"].astype(str)
cohort_wide = cohort.pivot(index="cohort_month", columns="cohort_index", values="retention")
month_labels = cohort_wide.columns.to_list()
colors = ["#347C89", "#C68A3A", "#445A72", "#77A191", "#B66B56", "#8D82A6"]

fig, ax1 = plt.subplots(figsize=(12, 5.5))
date = pd.to_datetime(monthly.month)
ax1.plot(date, monthly.revenue, color=colors[0], lw=1.7, label="月销售额")
ax1.set(ylabel="销售额（英镑）", title="月度销售趋势与客单价")
ax2 = ax1.twinx()
ax2.plot(date, monthly.aov, color=colors[1], lw=1.2, label="平均订单金额")
ax2.set_ylabel("平均订单金额（英镑）")
ax1.set_xlabel("月份")
ax1.annotate("末月为不完整月份", xy=(date.iloc[-1], monthly.revenue.iloc[-1]),
             xytext=(-105, 26), textcoords="offset points", fontsize=9,
             arrowprops={"arrowstyle": "->", "color": "#687780"})
ax1.spines["top"].set_visible(False)
ax2.spines["top"].set_visible(False)
fig.tight_layout()
fig.savefig(OUT / "01_monthly_revenue_aov.png")
plt.close(fig)

fig, ax = plt.subplots(figsize=(12, 6))
im = ax.imshow(cohort_wide.values, aspect="auto", vmin=0, vmax=1, cmap="YlGnBu")
ax.set_yticks(range(len(cohort_wide.index)), cohort_wide.index)
ax.set_xticks(range(len(month_labels)), [f"M{v}" for v in month_labels])
ax.set(title="首次购买月份 cohort 的客户留存", xlabel="首次购买后的月份", ylabel="首购月份")
fig.colorbar(im, ax=ax, label="留存率")
fig.tight_layout()
fig.savefig(OUT / "02_cohort_retention.png")
plt.close(fig)

top = products.head(12).sort_values("revenue")
fig, ax = plt.subplots(figsize=(10, 6.6))
ax.barh(top.description.str.slice(0, 36), top.revenue, color=colors[0])
ax.set(title="商品销售额 Top 12", xlabel="销售额（原始货币单位）", ylabel="商品")
fig.tight_layout()
fig.savefig(OUT / "03_top_products.png")
plt.close(fig)

seg_plot = seg.sort_values("customers", ascending=True)
fig, ax = plt.subplots(figsize=(9.5, 5))
bars = ax.barh(seg_plot.segment, seg_plot.customers, color=colors[:len(seg_plot)])
ax.bar_label(bars, padding=3, fmt="%d")
ax.set(title="RFM 客户分群概览", xlabel="客户数", ylabel="客户分群")
fig.tight_layout()
fig.savefig(OUT / "04_rfm_segments.png")
plt.close(fig)

fig, ax = plt.subplots(figsize=(10, 5.6))
topc = countries.loc[countries.country.ne("United Kingdom")].sort_values("revenue", ascending=True)
ax.barh(topc.country, topc.revenue, color=colors[2])
ax.set(title="英国以外市场销售额（至少 100 笔订单）", xlabel="销售额（英镑）", ylabel="国家/地区")
fig.tight_layout()
fig.savefig(OUT / "05_country_revenue.png")
plt.close(fig)

repeat = int((customers.frequency >= 2).sum())
headline = {
    **quality,
    "repeat_customer_rate": round(repeat / max(len(customers), 1), 4),
    "median_order_value": round(float(data.groupby("invoice").line_revenue.sum().median()), 2),
    "top_10_products_revenue_share": round(float(products.head(10).revenue.sum() / data.line_revenue.sum()), 4),
    "uk_revenue_share": round(float(data.loc[data.country.eq("United Kingdom"), "line_revenue"].sum() / data.line_revenue.sum()), 4),
}
pd.Series(headline, name="value").to_csv(OUT / "headline_metrics.csv", encoding="utf-8-sig")
print(pd.Series(headline).to_string())
print("\nRFM segments:\n", seg.to_string(index=False))
print(f"\nSQL database and charts saved under {OUT}")
