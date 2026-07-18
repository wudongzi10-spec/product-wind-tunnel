# -*- coding: utf-8 -*-
"""对证据候选池做可复现的口径审计。

本脚本不试图重新证明产品机会，只回答三个更基础的问题：

1. 标题正则命中的“商品”里有多少明显不是电子呼救设备；
2. 旧版 27.3% 结论主要来自哪一个抽样框；
3. Reddit 隐私主题命中有多少由查询词 camera 直接富集。

运行：python audit_evidence.py
输出：data/processed/evidence_audit.json
"""
import csv
import json
import re
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

HERE = Path(__file__).parent
P = HERE / "data" / "processed"

# 保守规则：只标记标题里明确出现首饰、身份牌、刻字或卡片等字样的明显噪声。
# 它不会把剩余候选自动认定为 PERS，只提供一个“至少有多少噪声”的下界。
OBVIOUS_TITLE_NOISE_RE = re.compile(
    r"bracelet|necklace|jewelry|jewellery|dog tag|id tag|medical id|identification|"
    r"seat ?belt cover|wallet card|medical card|luggage tag|zipper pull|shoe tag|keychain|"
    r"pendant necklace|charms?|wristband|engraving|engraved",
    re.I,
)

# 出现这些明确设备/服务词时，不仅凭 bracelet / wristband 等形态词判噪声，
# 以免误伤真正带电子按钮的腕带式呼救设备。
EXPLICIT_DEVICE_RE = re.compile(
    r"alert systems?|alert devices?|personal emergency|caregiver pager|nurse call|"
    r"call button|help button|fall detect|monitoring|4g|gps|2-way|panic button|"
    r"alarm system|dialer",
    re.I,
)

FALL_NARRATIVE_RE = re.compile(
    r"(fell|fallen|falling).{0,60}(couldn'?t get up|floor|hours|alone|no one)|"
    r"found (him|her|them|my \w+) on the floor|lay (there|on the floor)",
    re.I,
)
PRIVACY_RE = re.compile(r"camera|privacy|being watched|spying|surveillance|big brother", re.I)


def load_jsonl(name: str) -> list:
    path = P / name
    return [json.loads(line) for line in path.read_text(encoding="utf-8").split("\n") if line.strip()]


def text(record: dict) -> str:
    return f"{record.get('title', '')} {record.get('text', '')}"


def main() -> None:
    products = []
    for name in ("target_products.csv", "target_products_hh.csv"):
        with open(P / name, encoding="utf-8-sig", newline="") as handle:
            products.extend(csv.DictReader(handle))

    obvious_noise = [
        row
        for row in products
        if OBVIOUS_TITLE_NOISE_RE.search(row.get("title", ""))
        and not EXPLICIT_DEVICE_RE.search(row.get("title", ""))
    ]
    noise_asins = {row["asin"] for row in obvious_noise}

    product_reviews = load_jsonl("pers_reviews.jsonl") + load_jsonl("pers_reviews_hh.jsonl")
    narrative_reviews = load_jsonl("keyword_reviews.jsonl") + load_jsonl("keyword_reviews_hh.jsonl")
    reddit_posts = load_jsonl("reddit_posts.jsonl")

    noise_reviews = [row for row in product_reviews if row.get("asin") in noise_asins]
    product_negative = [row for row in product_reviews if (row.get("rating") or 5) <= 2]
    narrative_negative = [row for row in narrative_reviews if (row.get("rating") or 5) <= 2]

    product_fall_negative = sum(bool(FALL_NARRATIVE_RE.search(text(row))) for row in product_negative)
    narrative_fall_negative = sum(bool(FALL_NARRATIVE_RE.search(text(row))) for row in narrative_negative)

    privacy_hits = [row for row in reddit_posts if PRIVACY_RE.search(text(row))]
    camera_query_privacy_hits = [row for row in privacy_hits if (row.get("query") or "").lower() == "camera"]

    report = {
        "title_candidate_audit": {
            "candidate_products": len(products),
            "obvious_non_device_title_hits": len(obvious_noise),
            "obvious_non_device_share": round(len(obvious_noise) / max(len(products), 1), 4),
            "candidate_product_reviews": len(product_reviews),
            "reviews_from_obvious_non_device_titles": len(noise_reviews),
            "review_noise_share": round(len(noise_reviews) / max(len(product_reviews), 1), 4),
            "interpretation": "保守标题规则给出的明显噪声下界；剩余候选仍需人工分类，不能自动称为 PERS。",
        },
        "deprecated_27_percent_claim": {
            "title_candidate_negative_reviews": len(product_negative),
            "fall_hits_in_title_candidate_negatives": product_fall_negative,
            "narrative_query_negative_reviews": len(narrative_negative),
            "fall_hits_in_narrative_query_negatives": narrative_fall_negative,
            "combined_negative_reviews": len(product_negative) + len(narrative_negative),
            "combined_fall_hits": product_fall_negative + narrative_fall_negative,
            "interpretation": "旧结论把已按跌倒叙事预筛的样本重新计入分母，形成循环性高频；不得解释为 PERS 行业发生率或设备失灵率。",
        },
        "deprecated_78x_claim": {
            "reddit_query_enriched_posts": len(reddit_posts),
            "privacy_dictionary_hits": len(privacy_hits),
            "privacy_hits_from_camera_query": len(camera_query_privacy_hits),
            "camera_query_share_of_privacy_hits": round(
                len(camera_query_privacy_hits) / max(len(privacy_hits), 1), 4
            ),
            "interpretation": "Reddit 抽样直接含 camera 查询且与 Amazon 抽样框不对称，不能计算总体频率倍数。",
        },
        "decisions": [
            "撤回‘1,204 个呼救器’；改称标题规则命中的候选商品。",
            "撤回‘关键时刻失灵占差评 27.3%’。",
            "撤回‘隐私声音相差 78 倍’。",
            "29,102 仅称待清洗候选记录，不称高纯相关语料。",
        ],
    }

    output = P / "evidence_audit.json"
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
