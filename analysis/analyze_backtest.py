# -*- coding: utf-8 -*-
"""历史回测 Part A · 对账分析（docs/05 §四）

流程纪律: 本脚本在预测提交(commit ff9929c)之后运行。
目标产品选择规则(预先声明): eufy_products.csv 中标题含 doorbell 且含 battery 的评论数最大者;
若无则取评论数最大的 doorbell。选择只依据元数据, 不看评论内容。
判分: 冻结词典 backtest_lexicons.py; 预测主题 vs 实际差评主题 Top5; Precision@5。
"""
import json
import re
import sys
from collections import Counter
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

from backtest_lexicons import DOORBELL_THEMES, PART_A_PREDICTIONS

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei"]
plt.rcParams["axes.unicode_minus"] = False

HERE = Path(__file__).parent
P = HERE / "data" / "processed"
FIG = HERE / "figures"


def main() -> None:
    # 1) 按预先声明的规则选择目标产品（只看元数据）
    import csv

    rows = list(csv.DictReader(open(P / "eufy_products.csv", encoding="utf-8-sig")))
    for r in rows:
        r["rating_number"] = int(float(r["rating_number"] or 0))
    doorbells = [r for r in rows if re.search(r"doorbell", r["title"], re.I)]
    battery = [r for r in doorbells if re.search(r"battery", r["title"], re.I)]
    pool = battery or doorbells
    target = max(pool, key=lambda r: r["rating_number"])
    print(f"[目标产品] {target['asin']} | {target['title'][:100]} | 评论数 {target['rating_number']}")

    # 2) 加载该产品差评并主题编码
    revs = [json.loads(l) for l in open(P / "eufy_reviews.jsonl", encoding="utf-8").read().split("\n") if l.strip()]
    mine = [r for r in revs if r["asin"] == target["asin"]]
    neg = [r for r in mine if (r.get("rating") or 5) <= 2]
    print(f"[语料] 该产品评论 {len(mine)} 条, 差评(≤2星) {len(neg)} 条")

    cnt = Counter()
    for r in neg:
        text = f"{r.get('title','')} {r.get('text','')}"
        for t, pat in DOORBELL_THEMES.items():
            if re.search(pat, text, re.I):
                cnt[t] += 1

    ranked = cnt.most_common()
    top5 = [t for t, _ in ranked[:5]]
    hits = [t for t in PART_A_PREDICTIONS if t in top5]
    precision = len(hits) / 5.0

    print("\n[实际差评主题排名]")
    for i, (t, n) in enumerate(ranked, 1):
        mark = " ← 预测命中" if t in PART_A_PREDICTIONS and t in top5 else (" (预测未进Top5)" if t in PART_A_PREDICTIONS else "")
        print(f"  {i}. {t}: {n} ({n*100.0/max(len(neg),1):.1f}%){mark}")
    print(f"\n[判分] 预测 {PART_A_PREDICTIONS}\n       实际Top5 {top5}\n       命中 {len(hits)}/5 → Precision@5 = {precision:.0%}")

    # 3) 图表
    fig, ax = plt.subplots(figsize=(9.5, 5))
    labels = [t for t, _ in ranked][:8]
    vals = [n * 100.0 / max(len(neg), 1) for _, n in ranked[:8]]
    colors = ["#2f855a" if t in PART_A_PREDICTIONS else "#a0aec0" for t in labels]
    ax.barh(labels, vals, color=colors)
    ax.invert_yaxis()
    ax.set_xlabel("占差评比例 %")
    ax.set_title(f"回测对账：风洞预测(绿) vs 实际差评主题 | {target['asin']} (差评 n={len(neg)}) | Precision@5={precision:.0%}")
    for i, v in enumerate(vals):
        ax.text(v, i, f" {v:.1f}%", va="center", fontsize=8)
    plt.tight_layout()
    plt.savefig(FIG / "fig3_backtest.png", dpi=150)

    json.dump({
        "target_asin": target["asin"], "target_title": target["title"],
        "reviews": len(mine), "negative": len(neg),
        "actual_ranking": [{"theme": t, "n": n, "pct": round(n * 100.0 / max(len(neg), 1), 1)} for t, n in ranked],
        "predicted": PART_A_PREDICTIONS, "actual_top5": top5,
        "hits": hits, "precision_at_5": precision,
    }, open(P / "backtest_results.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print(f"\n[输出] backtest_results.json + figures/fig3_backtest.png")


if __name__ == "__main__":
    main()
