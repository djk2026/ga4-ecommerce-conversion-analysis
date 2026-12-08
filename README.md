# 电商购买增长诊断

Google Merchandise Store · 2020 年 11 月公开样本 · DuckDB SQL、pandas、Tableau

首末两个完整周，购买会话从 **249 增至 460**。按首周购买率拆解，净增的 211 个购买会话中，约 **23 个**来自访问量变化，约 **188 个**来自购买率变化。

**[交互看板 · 购买增长异动诊断](https://public.tableau.com/app/profile/.15456922/viz/GA4_17967253132460/sheet9) · [一页报告 PDF](outputs/电商购买增长诊断.pdf) · [分析代码](04_指标异动.ipynb)**

![购买会话周趋势及流量与购买率贡献，四周购买会话数分别为 249、339、372、460](outputs/screenshots/anomaly.png)

## 11 月 9 日当周，少了 2,446 次访问，为什么多了 90 个购买会话？

有效会话从 24,672 降至 22,226。若沿用前周购买率，预计少约 25 个购买会话。购买率从 1.01% 升至 1.53%，在当周访问量下贡献约 115 个。两项相加，净增 90 个。下一周流量回升、购买率回落，购买会话仍然增长，但两项贡献的方向都变了。[完整图文报告](outputs/业务结论.md)

| 问题 | 证据 |
| --- | --- |
| 是否由设备占比变化推动？ | 固定首周设备占比，末周购买率为 1.7102%，实际为 1.7093%。桌面与手机端合计贡献 205 个净增购买会话。[分设备周表](outputs/tableau_weekly.csv) |
| 能否定位到具体流失环节？ | 全月 1,557 个会话发生过购买，417 个留下完整四步顺序记录。加购事件只在 12/30 天出现，周间的记录覆盖差异限制了对真实流失的判断。[漏斗图](outputs/screenshots/funnel.png) · [逐日事件覆盖](outputs/数据概览.md) |

## 看板与口径

- **[购买增长异动诊断](https://public.tableau.com/app/profile/.15456922/viz/GA4_17967253132460/sheet9)**　选择手机端及 11/16 当周，可核对 166 个购买会话、流量贡献 +21.0、购买率贡献 +7.0。
- **[转化漏斗诊断](https://public.tableau.com/app/profile/.15456922/viz/GA4_17967253132460/sheet6)**　按会话开始日期筛选至 11/16–11/22、保留全部设备，可核对 6,557 → 487 → 195 → 84，浏览到加购为 7.43%。

两页也可以在本地打开。[下载含两份 CSV 的 Tableau 工作簿](outputs/电商购买增长诊断.twbx)

有效会话按用户与会话联合标识去重，并要求出现会话开始事件。每个会话至多计一次购买。周指标按 UTC 会话开始日期归属，比较区间为 11/02–11/29，漏斗默认展示全月。[指标字典](outputs/指标字典.md) · [清洗记录](outputs/清洗记录.md)

## 本地复现

从仓库根目录运行。项目使用 pandas 3.0.2 和 DuckDB 1.5.6。

```console
python -m pip install -r requirements.txt
python -X utf8 scripts/download_data.py
python -X utf8 scripts/profile_events.py
```

在 Jupyter 中分别从首格运行[会话建模与顺序漏斗](03_会话建模与漏斗.ipynb)和[周度指标异动分析](04_指标异动.ipynb)，即可重算月度与周度核心指标。[会话表](outputs/tableau_sessions.csv)与[周汇总表](outputs/tableau_weekly.csv)是看板使用的已导出快照。

## 数据来源与版本

原始样本来自 Google BigQuery 的 GA4 脱敏电商数据。此项目使用 Ross 整理的 2020 年 11 月五类事件快照，共 274,498 行。下载脚本固定上游提交 `bc51f18ea40e3953f34c08d83382cc9ca4670600` 并校验 Git blob。原始 CSV 的 SHA-256 为 `27c2678d6f75eadc541524400c88aee54c15c0ddd9525b33afd6a2b7eaa04d22`。[Google 数据说明](https://developers.google.com/analytics/bigquery/web-ecommerce-demo-dataset) · [Ross 提取与数据版本](https://github.com/ross-bi/02_Ecommerce_Customer_Journey/tree/bc51f18ea40e3953f34c08d83382cc9ca4670600)
