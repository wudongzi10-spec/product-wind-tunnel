# 数据治理与公开范围

本目录遵循“公开可核查、全文不再分发”的原则。

## 公开仓库保留

- `processed/*_stats.json`、`summary.json`：聚合规模、分抽样框统计与分析护栏；
- `processed/evidence_audit.json`：误分类、循环选样和不对称检索审计；
- `processed/backtest_results.json`、`theme_stats.csv`：回测对账与主题聚合结果；
- `processed/*products*.csv`：分析所需的商品级元数据；
- `../fetch_*.py`、`../analyze*.py`、`../audit_evidence.py`：采集、分析和审计代码。

这些文件足以让评委核查“数据从哪里来、用了什么规则、结论为何被限制或撤回”，但不包含可直接阅读的用户评论/帖子全文。

## 仅本地保留

以下用户生成内容由 `.gitignore` 排除，不进入新的公开提交：

- Amazon 评论全文与定向命中记录：`*_reviews.jsonl`；
- Reddit 帖子全文：`reddit_posts.jsonl`；
- 引用摘录集合：`quotes_sample.jsonl`；
- 数据源原始下载文件：`raw/`。

它们只用于本地复算和人工抽检。请勿将本地文件打包进报名附件、Release 或公开网盘。

## 复现顺序

1. 阅读各数据源许可、平台条款及隐私要求；
2. 在 `analysis/` 下运行与目标数据相对应的 `fetch_amazon*.py` / `fetch_reddit.py`；
3. 运行 `analyze.py`、`audit_evidence.py` 和 `analyze_backtest.py`；
4. 对照公开聚合文件与图表，核查分母、抽样边界、限制和撤回结论。

公开结果不是代表性市场调查；定向检索命中数不得解释为自然发生率或总体人群比例。
