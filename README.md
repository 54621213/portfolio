# 李新宇的作品集

[作品集主页](https://54621213.github.io/portfolio/)　|　[数据分析报告与 9 张图表](https://54621213.github.io/portfolio/reports.html)　|　[听见 · 专辑推荐工具](https://54621213.github.io/portfolio/music.html)

## 电商客户在首购后多久回来？

通过 Python 清洗交易明细，再用 SQL 分析 40,077 笔正向订单。5,878 位可识别客户中，72.4% 在样本期内下过两单或更多。为减少观察时间差异，以首次观察的购买日为基准，只保留能观察完整 90 天的客户，并排除当日拆单。**5,281 人中有 2,350 人在第 1 至 90 天再次购买，占 44.5%。** 两个数字的分母与时间口径不同，无法据此判断复购下降。

[90 天复购 SQL](repurchase_90d.sql) · [留存与贡献度 SQL](analysis.sql) · [清洗和绘图](analyze.py)

![首购月份留存热图](02_cohort_retention.png)

数据来自 [Daqing Chen, Online Retail II, UCI](https://doi.org/10.24432/C5CG6D)，遵循 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)。去重后仅统计正数量、正单价且未取消的有效销售明细。销售额包含匿名订单，客户分析排除匿名订单。建议在首购满 30 天仍未复购的客户中随机测试提醒，用后续 60 天复购率和退订率评估效果。

## 利率突然上升，久期如何影响价格？

[Python 分析脚本](analysis.py) 处理 2000 年初至 2026 年 12 月 17 日的 6,743 个有效观测。63 个交易日内最大上行 150 个基点。按修正久期 7 年进行一阶估算，价格约下跌 10.5%。估算忽略凸性、票息和持仓变化。

![63 个交易日利率变化](03_rate_shocks.png)

数据来自 [美联储理事会，经 FRED 提供的 DGS10](https://fred.stlouisfed.org/series/DGS10)。滚动窗口有重叠，收益率变化不能直接作为债券总回报。

## 听见 · 2026 年度选辑

[打开网页](https://54621213.github.io/portfolio/music.html) 后可选择专辑、切换试听曲、调整排序并导出分享页。初始只推荐 CigarHan 的《流水平静之前》。内置 10 张专辑共 105 首歌，资料来自网易云音乐的公开专辑目录。试听跳转至平台，草稿仅保存在当前浏览器。运行 python server.py 后访问 http://127.0.0.1:8769/ 可搜索更多专辑。可导出 albums.js 更新默认清单。

## 在本机复现

使用 Python 3.10 及以上版本，依次运行以下命令。中文图表需要系统安装中文字体。

    python -m pip install -r requirements.txt
    python download_data.py
    python analyze.py
    python analysis.py

脚本把数据保存在 data/raw，把图表、CSV 和 SQLite 数据库写入 outputs。可在 retail_analysis.sqlite 中运行两个 SQL 文件。图表采用本次运行的快照，公开数据后续修订可能影响复现结果。
