# -*- coding: utf-8 -*-
"""S1 证据候选池分析（审计安全版）。

本脚本只做三种“检索样本内”的描述性编码，不把它们混成同一总体：

1. Amazon 商品标题正则命中的候选商品评论；
2. Amazon 已按跌倒叙事正则富集的候选评论；
3. Reddit 已按 camera / fall / refuses to wear 等查询词富集的照护社区帖子。

三种抽样框不同，比例不能横向解释为市场发生率。旧版曾将 1 与 2 合并，
又把 2 的预筛条件解释为“PERS 差评头号主题”；还把 3 与 Amazon 做频率
比值。两项口径均已由证据审计否决，详见 docs/07_证据审计与口径修订.md。

产出：
  data/processed/theme_stats.csv      三个抽样框的词典命中计数
  data/processed/quotes_sample.jsonl  分抽样框的代表性候选引文
  figures/fig1_theme_freq.png         三个抽样框的独立描述图（禁止横比）
  figures/fig2_negative_breakdown.png 标题候选商品负评的词典命中
  data/processed/summary.json         带审计警告的汇总
"""
import csv
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei"]
plt.rcParams["axes.unicode_minus"] = False

HERE = Path(__file__).parent
P = HERE / "data" / "processed"
FIG = HERE / "figures"
FIG.mkdir(exist_ok=True)

# 词典命中仅用于检索、抽样和生成假设；未经人工编码信度检验，不代表主题真值。
THEMES = {
    "订阅费/长约/取消难": r"monthly fee|subscription|per month|a month|contract|cancel\w*|recurring|activation fee|billing",
    "拒戴/污名/忘戴": r"refus\w+ to wear|won'?t wear|wouldn'?t wear|takes? it off|took it off|stigma|embarrass\w*|forg[eo]ts? to (wear|put)|never wears|hates? (wearing|it)",
    "误报/报警疲劳": r"false alarm|accidental\w* (press\w*|trigger\w*|set\w* (it )?off)|goes off (randomly|by itself)|kept going off",
    "跌倒/倒地叙事": r"(fell|fallen|falling).{0,60}(couldn'?t get up|floor|hours|alone|no one)|found (him|her|them|my \w+) on the floor|lay (there|on the floor)",
    "摄像头/隐私": r"camera|privacy|being watched|spying|surveillance|big brother",
    "安装/操作困难": r"set\s?up|install\w*|confus\w*|complicated|instructions|hard to (use|program)|not user friendly",
    "电池/充电": r"battery|charg\w+|died|dead|won'?t hold",
    "信号/覆盖": r"out of range|range is|signal|coverage|doesn'?t work (in|outside)",
    # return / replace 常是问题结局而非根因，因此名称显式保留“退换结局”。
    "客服/退款/退换结局": r"customer service|customer support|refund|return\w*|replace\w*|rip.?off|scam|charged me",
}

FRAME_LABELS = {
    "amazon_title_candidates": "Amazon 标题正则候选商品评论",
    "amazon_narrative_queries": "Amazon 跌倒叙事定向检索",
    "reddit_query_enriched": "Reddit 照护社区定向检索",
}


def load_jsonl(path: Path) -> list:
    if not path.exists():
        return []
    # 不用 splitlines()，避免正文中的 U+2028 被误切行。
    return [json.loads(line) for line in path.read_text(encoding="utf-8").split("\n") if line.strip()]


def code_themes(text: str) -> list:
    return [theme for theme, pattern in THEMES.items() if re.search(pattern, text, re.I)]


def record_text(record: dict) -> str:
    return f"{record.get('title', '')} {record.get('text', '')}"


def load_scan_stats() -> dict:
    total = Counter()
    for name in ("amazon_stats.json", "amazon_hh_stats.json"):
        path = P / name
        if path.exists():
            total.update(json.loads(path.read_text(encoding="utf-8")))
    return dict(total)


def main() -> None:
    frames = {
        "amazon_title_candidates": load_jsonl(P / "pers_reviews.jsonl")
        + load_jsonl(P / "pers_reviews_hh.jsonl"),
        "amazon_narrative_queries": load_jsonl(P / "keyword_reviews.jsonl")
        + load_jsonl(P / "keyword_reviews_hh.jsonl"),
        "reddit_query_enriched": load_jsonl(P / "reddit_posts.jsonl"),
    }

    counts = defaultdict(Counter)
    quotes = defaultdict(list)
    candidate_negative_total = 0
    candidate_negative_themes = Counter()

    for frame, records in frames.items():
        for record in records:
            themes = code_themes(record_text(record))
            for theme in themes:
                counts[theme][frame] += 1
                weight = record.get("helpful_vote") or record.get("score") or 0
                quotes[(theme, frame)].append((weight, record))
            if frame == "amazon_title_candidates" and (record.get("rating") or 5) <= 2:
                candidate_negative_total += 1
                candidate_negative_themes.update(themes)

    themes_sorted = sorted(THEMES, key=lambda theme: -sum(counts[theme].values()))

    with open(P / "theme_stats.csv", "w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["主题", *FRAME_LABELS.values()])
        for theme in themes_sorted:
            writer.writerow([theme, *[counts[theme][frame] for frame in FRAME_LABELS]])

    with open(P / "quotes_sample.jsonl", "w", encoding="utf-8") as handle:
        for theme in themes_sorted:
            for frame in FRAME_LABELS:
                for weight, record in sorted(quotes[(theme, frame)], key=lambda item: -item[0])[:5]:
                    handle.write(
                        json.dumps(
                            {
                                "theme": theme,
                                "sampling_frame": frame,
                                "id": record["id"],
                                "weight": weight,
                                "rating": record.get("rating"),
                                "query": record.get("query"),
                                "quote": (record.get("text") or record.get("title") or "")[:400],
                                "link": record.get("permalink", ""),
                            },
                            ensure_ascii=False,
                        )
                        + "\n"
                    )

    # 三个独立面板；共享主题顺序，但不共享 x 轴，避免制造可比较总体的错觉。
    fig, axes = plt.subplots(1, 3, figsize=(18, 7), sharey=True)
    colors = ["#2563eb", "#d97706", "#7c3aed"]
    notes = ["商品标题正则命中；商品纯度待抽检", "样本已按跌倒词富集", "查询含 camera 等主题词"]
    for axis, (frame, label), color, note in zip(axes, FRAME_LABELS.items(), colors, notes):
        n = max(len(frames[frame]), 1)
        values = [counts[theme][frame] * 100.0 / n for theme in themes_sorted]
        axis.barh(range(len(themes_sorted)), values, color=color, alpha=0.88)
        axis.set_title(f"{label}\n(n={len(frames[frame]):,})")
        axis.set_xlabel("该检索样本内词典命中率 %")
        axis.grid(axis="x", alpha=0.15)
        axis.text(0.5, -0.12, note, transform=axis.transAxes, ha="center", fontsize=9, color="#9a3412")
        for index, value in enumerate(values):
            if value > 0:
                axis.text(value, index, f" {value:.1f}%", va="center", fontsize=8)
    axes[0].set_yticks(range(len(themes_sorted)))
    axes[0].set_yticklabels(themes_sorted)
    axes[0].invert_yaxis()
    fig.suptitle("候选证据池主题检索（抽样框不同，禁止横向解释为市场频率）", fontsize=16, fontweight="bold")
    fig.text(
        0.5,
        0.015,
        "用途：发现假设与抽取待复核引文；限制：正则多标签编码、未完成人工编码信度检验。",
        ha="center",
        fontsize=10,
        color="#475569",
    )
    plt.tight_layout(rect=[0, 0.05, 1, 0.94])
    plt.savefig(FIG / "fig1_theme_freq.png", dpi=160, bbox_inches="tight")
    plt.close()

    if candidate_negative_total:
        top = candidate_negative_themes.most_common(7)
        fig, axis = plt.subplots(figsize=(10.5, 5.6))
        labels = [theme for theme, _ in top]
        values = [count * 100.0 / candidate_negative_total for _, count in top]
        axis.barh(labels, values, color="#b45309")
        axis.invert_yaxis()
        axis.set_xlabel("标题正则候选商品负评内词典命中率 %")
        axis.set_title(
            f"Amazon 标题正则候选商品负评（n={candidate_negative_total:,}）\n"
            "仅描述候选池；不代表 PERS 行业总体"
        )
        for index, value in enumerate(values):
            axis.text(value, index, f" {value:.1f}%", va="center")
        axis.grid(axis="x", alpha=0.15)
        fig.text(
            0.5,
            0.015,
            "注：候选商品标题存在 Medical ID 首饰等明显噪声；return/replace 被单列为‘退换结局’，不可直接当故障根因。",
            ha="center",
            fontsize=9,
            color="#9a3412",
        )
        plt.tight_layout(rect=[0, 0.05, 1, 1])
        plt.savefig(FIG / "fig2_negative_breakdown.png", dpi=160, bbox_inches="tight")
        plt.close()

    scan_stats = load_scan_stats()
    summary = {
        "amazon_scan": {
            "products_scanned": scan_stats.get("scanned_products", 0),
            "reviews_scanned": scan_stats.get("scanned_reviews", 0),
            "title_regex_product_candidates": scan_stats.get("target_products", 0),
            "title_candidate_reviews": len(frames["amazon_title_candidates"]),
            "narrative_query_hits": len(frames["amazon_narrative_queries"]),
        },
        "sampling_frames": {frame: len(records) for frame, records in frames.items()},
        "candidate_records_total": sum(len(records) for records in frames.values()),
        "negative_title_candidate_reviews": candidate_negative_total,
        "negative_title_candidate_theme_hits": dict(candidate_negative_themes.most_common()),
        "theme_counts_by_frame": {
            theme: {frame: counts[theme][frame] for frame in FRAME_LABELS} for theme in themes_sorted
        },
        "audit_guardrails": [
            "商品标题正则命中的是候选商品，不等同于已验证的 PERS 产品。",
            "Amazon 跌倒叙事样本已按同类词预筛，不得用于估计跌倒主题自然发生率。",
            "Reddit 查询含 camera/refuses to wear 等词，不得与 Amazon 样本计算频率倍数。",
            "正则多标签编码仅用于检索和生成假设，结论需人工抽检与真实用户验证。",
        ],
        "deprecated_claims": [
            "PERS 差评头号主题是关键时刻失灵（27.3%）",
            "摄像头/隐私在照护社区是商品评论区的 78 倍",
        ],
    }
    (P / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
