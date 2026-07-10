# -*- coding: utf-8 -*-
"""S1 证据湖分析 · 主题编码 + 统计图表

方法: 词典式主题编码 (lexicon-based theme coding)。相比黑盒聚类, 每条归类可人工复核,
符合方法论铁律一 (证据链可审计)。
产出:
  data/processed/theme_stats.csv     各主题 × 数据源 频次
  data/processed/quotes_sample.jsonl 每主题代表性原声 (按 helpful_vote/score 排序)
  figures/fig1_theme_freq.png        主题频次对比图
  figures/fig2_negative_breakdown.png 差评 (≤2星) 抱怨构成
  data/processed/summary.json        汇总统计 (供文档引用)
"""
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

THEMES = {
    "订阅费/长约/取消难": r"monthly fee|subscription|per month|a month|contract|cancel\w*|recurring|activation fee|billing",
    "拒戴/污名/忘戴": r"refus\w+ to wear|won'?t wear|wouldn'?t wear|takes? it off|took it off|stigma|embarrass\w*|forg[eo]ts? to (wear|put)|never wears|hates? (wearing|it)",
    "误报/报警疲劳": r"false alarm|accidental\w* (press\w*|trigger\w*|set\w* (it )?off)|goes off (randomly|by itself)|kept going off",
    "跌倒无人知/长时间倒地": r"(fell|fallen|falling).{0,60}(couldn'?t get up|floor|hours|alone|no one)|found (him|her|them|my \w+) on the floor|lay (there|on the floor)",
    "摄像头/隐私抵触": r"camera|privacy|being watched|spying|surveillance|big brother",
    "安装/操作困难": r"set\s?up|install\w*|confus\w*|complicated|instructions|hard to (use|program)|not user friendly",
    "电池/充电问题": r"battery|charg\w+|died|dead|won'?t hold",
    "信号/覆盖范围": r"out of range|range is|signal|coverage|doesn'?t work (in|outside)",
    "客服/退款纠纷": r"customer service|refund|return\w*|rip.?off|scam|charged me",
}


def load_jsonl(path: Path) -> list:
    if not path.exists():
        return []
    return [json.loads(l) for l in path.read_text(encoding="utf-8").split("\n") if l.strip()]


def code_themes(text: str) -> list:
    return [t for t, pat in THEMES.items() if re.search(pat, text, re.I)]


def main() -> None:
    pers = load_jsonl(P / "pers_reviews.jsonl") + load_jsonl(P / "pers_reviews_hh.jsonl")
    narr = load_jsonl(P / "keyword_reviews.jsonl") + load_jsonl(P / "keyword_reviews_hh.jsonl")
    reddit = load_jsonl(P / "reddit_posts.jsonl")
    amz_stats = {}
    for name in ["amazon_stats.json", "amazon_hh_stats.json"]:
        if (P / name).exists():
            for k, v in json.load(open(P / name, encoding="utf-8")).items():
                amz_stats[k] = amz_stats.get(k, 0) + v

    counts = defaultdict(Counter)  # theme -> source -> n
    quotes = defaultdict(list)     # theme -> [(weight, rec)]
    neg_total, neg_theme = 0, Counter()

    for rec in pers + narr:
        text = f"{rec.get('title','')} {rec.get('text','')}"
        ts = code_themes(text)
        for t in ts:
            counts[t]["Amazon 评论"] += 1
            quotes[t].append((rec.get("helpful_vote") or 0, "amazon", rec))
        if (rec.get("rating") or 5) <= 2:
            neg_total += 1
            for t in ts:
                neg_theme[t] += 1

    for rec in reddit:
        text = f"{rec.get('title','')} {rec.get('text','')}"
        for t in code_themes(text):
            counts[t]["Reddit 照护社区"] += 1
            quotes[t].append((rec.get("score") or 0, "reddit", rec))

    # --- theme_stats.csv ---
    import csv

    themes_sorted = sorted(THEMES, key=lambda t: -sum(counts[t].values()))
    with open(P / "theme_stats.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["主题", "Amazon 评论", "Reddit 照护社区", "合计"])
        for t in themes_sorted:
            a, r = counts[t]["Amazon 评论"], counts[t]["Reddit 照护社区"]
            w.writerow([t, a, r, a + r])

    # --- 代表性原声 (每主题 top8) ---
    with open(P / "quotes_sample.jsonl", "w", encoding="utf-8") as f:
        for t in themes_sorted:
            for wgt, src, rec in sorted(quotes[t], key=lambda x: -x[0])[:8]:
                f.write(json.dumps({
                    "theme": t, "source": src, "id": rec["id"], "weight": wgt,
                    "rating": rec.get("rating"), "quote": (rec.get("text") or rec.get("title"))[:400],
                    "link": rec.get("permalink", ""),
                }, ensure_ascii=False) + "\n")

    # --- fig1: 主题相对频次（各源内占比, 便于跨源对比; 绝对数见 theme_stats.csv） ---
    n_amz = len(pers) + len(narr)
    n_rdt = max(len(reddit), 1)
    fig, ax = plt.subplots(figsize=(10, 5.5))
    y = range(len(themes_sorted))
    a_pct = [counts[t]["Amazon 评论"] * 100.0 / n_amz for t in themes_sorted]
    r_pct = [counts[t]["Reddit 照护社区"] * 100.0 / n_rdt for t in themes_sorted]
    ax.barh([i + 0.2 for i in y], a_pct, height=0.38,
            label=f"Amazon 评论·用户侧 (n={n_amz:,})", color="#2b6cb0")
    ax.barh([i - 0.2 for i in y], r_pct, height=0.38,
            label=f"Reddit 照护社区·买家侧 (n={n_rdt:,})", color="#dd6b20")
    ax.set_yticks(list(y)); ax.set_yticklabels(themes_sorted); ax.invert_yaxis()
    ax.set_xlabel("占该数据源语料比例 %")
    ax.set_title("长者安全品类 · 用户之声主题编码：买家与用户关注点的系统性分离")
    ax.legend()
    for i, (p, c) in enumerate(zip(a_pct, [counts[t]["Amazon 评论"] for t in themes_sorted])):
        ax.text(p, i + 0.2, f" {p:.1f}% ({c})", va="center", fontsize=7)
    for i, (p, c) in enumerate(zip(r_pct, [counts[t]["Reddit 照护社区"] for t in themes_sorted])):
        ax.text(p, i - 0.2, f" {p:.1f}% ({c})", va="center", fontsize=7)
    plt.tight_layout(); plt.savefig(FIG / "fig1_theme_freq.png", dpi=150); plt.close()

    # --- fig2: 差评构成 ---
    if neg_total:
        fig, ax = plt.subplots(figsize=(8, 4.5))
        top = neg_theme.most_common(6)
        ax.bar([t for t, _ in top], [n * 100.0 / neg_total for _, n in top], color="#c53030")
        ax.set_ylabel("占差评比例 %")
        ax.set_title(f"PERS 类产品差评（≤2星, n={neg_total}）抱怨构成")
        plt.xticks(rotation=18, ha="right", fontsize=9)
        for i, (_, n) in enumerate(top):
            ax.text(i, n * 100.0 / neg_total, f"{n*100.0/neg_total:.0f}%", ha="center", va="bottom")
        plt.tight_layout(); plt.savefig(FIG / "fig2_negative_breakdown.png", dpi=150); plt.close()

    summary = {
        "amazon": amz_stats,
        "reddit_posts": len(reddit),
        "corpus_total": len(pers) + len(narr) + len(reddit),
        "negative_reviews": neg_total,
        "negative_top_themes": {t: n for t, n in neg_theme.most_common(6)},
        "theme_totals": {t: sum(counts[t].values()) for t in themes_sorted},
    }
    json.dump(summary, open(P / "summary.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
