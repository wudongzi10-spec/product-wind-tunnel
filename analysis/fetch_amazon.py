# -*- coding: utf-8 -*-
"""S1 证据湖采集 · Amazon 评论（UCSD McAuley Lab, Amazon Reviews 2023 学术公开数据集）

数据源: https://amazon-reviews-2023.github.io/  (Health_and_Personal_Care 类目, 46.1 万条评论)
合规性: 使用官方发布的学术数据集, 不做站点爬取。
产出:
  data/raw/               原始下载 (gitignore, 运行本脚本可复现)
  data/processed/target_products.csv   命中的 PERS/跌倒报警类产品清单
  data/processed/pers_reviews.jsonl    目标产品的全部评论
  data/processed/keyword_reviews.jsonl 全类目中命中"跌倒/呼救"叙事的评论
"""
import gzip
import json
import re
import sys
from pathlib import Path

import requests

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

HERE = Path(__file__).parent
RAW = HERE / "data" / "raw"
OUT = HERE / "data" / "processed"
RAW.mkdir(parents=True, exist_ok=True)
OUT.mkdir(parents=True, exist_ok=True)

BASE = "https://mcauleylab.ucsd.edu/public_datasets/data/amazon_2023"
FILES = {
    "meta": f"{BASE}/raw/meta_categories/meta_Health_and_Personal_Care.jsonl.gz",
    "reviews": f"{BASE}/raw/review_categories/Health_and_Personal_Care.jsonl.gz",
}

# 目标产品：个人紧急呼救 (PERS) / 跌倒报警 / 看护寻呼类
PRODUCT_RE = re.compile(
    r"medical alert|fall (detect\w*|alarm|alert)|life ?alert|emergency (button|pendant|alert|call|dialer)|"
    r"sos (button|pendant|bracelet|necklace|watch)|help button|caregiver pager|personal emergency|"
    r"panic button|(senior|elderly).{0,20}(alert|alarm|monitor)|bed (exit )?alarm|wander\w* (alarm|alert)",
    re.I,
)
# 全类目评论文本中的"跌倒叙事"信号（收紧以控噪）
NARRATIVE_RE = re.compile(
    r"medical alert|life ?alert|fall detect\w*|(fell|fallen|falls|falling).{0,60}(floor|bathroom|night|alone|couldn.?t get up)|"
    r"found (him|her|my (mom|dad|mother|father)) on the floor",
    re.I,
)


def download(url: str, dest: Path) -> None:
    if dest.exists() and dest.stat().st_size > 0:
        print(f"[skip] 已存在 {dest.name} ({dest.stat().st_size/1e6:.0f}MB)")
        return
    print(f"[dl] {url}")
    with requests.get(url, stream=True, timeout=60) as r:
        r.raise_for_status()
        total = int(r.headers.get("content-length", 0))
        done = 0
        with open(dest, "wb") as f:
            for chunk in r.iter_content(chunk_size=1 << 20):
                f.write(chunk)
                done += len(chunk)
                if total and done % (20 << 20) < (1 << 20):
                    print(f"    {done/1e6:.0f}/{total/1e6:.0f}MB")
    print(f"[ok] {dest.name}")


def main() -> None:
    meta_gz = RAW / "meta_HPC.jsonl.gz"
    rev_gz = RAW / "reviews_HPC.jsonl.gz"
    download(FILES["meta"], meta_gz)
    download(FILES["reviews"], rev_gz)

    # 1) 扫描商品元数据, 锁定目标 ASIN
    targets = {}
    n_meta = 0
    with gzip.open(meta_gz, "rt", encoding="utf-8") as f:
        for line in f:
            n_meta += 1
            m = json.loads(line)
            title = m.get("title") or ""
            if PRODUCT_RE.search(title):
                targets[m.get("parent_asin")] = {
                    "asin": m.get("parent_asin"),
                    "title": title[:200],
                    "average_rating": m.get("average_rating"),
                    "rating_number": m.get("rating_number"),
                }
    print(f"[ok] 元数据扫描 {n_meta} 个商品, 命中 PERS/跌倒报警类 {len(targets)} 个")
    with open(OUT / "target_products.csv", "w", encoding="utf-8-sig", newline="") as f:
        import csv

        w = csv.DictWriter(f, fieldnames=["asin", "title", "average_rating", "rating_number"])
        w.writeheader()
        for t in sorted(targets.values(), key=lambda x: -(x["rating_number"] or 0)):
            w.writerow(t)

    # 2) 全量扫描 46 万条评论
    n_rev, n_pers, n_kw = 0, 0, 0
    with gzip.open(rev_gz, "rt", encoding="utf-8") as f, \
         open(OUT / "pers_reviews.jsonl", "w", encoding="utf-8") as fp, \
         open(OUT / "keyword_reviews.jsonl", "w", encoding="utf-8") as fk:
        for line in f:
            n_rev += 1
            r = json.loads(line)
            text = f"{r.get('title') or ''} {r.get('text') or ''}"
            rec = {
                "id": f"AMZ-{n_rev:07d}",
                "asin": r.get("parent_asin"),
                "rating": r.get("rating"),
                "title": (r.get("title") or "")[:150],
                "text": (r.get("text") or "")[:2000],
                "helpful_vote": r.get("helpful_vote", 0),
                "verified": r.get("verified_purchase"),
                "ts": r.get("timestamp"),
            }
            if r.get("parent_asin") in targets:
                fp.write(json.dumps(rec, ensure_ascii=False) + "\n")
                n_pers += 1
            elif NARRATIVE_RE.search(text):
                fk.write(json.dumps(rec, ensure_ascii=False) + "\n")
                n_kw += 1
            if n_rev % 100000 == 0:
                print(f"    已扫描 {n_rev} 条 | PERS 产品评论 {n_pers} | 跌倒叙事评论 {n_kw}")
    print(f"[done] 总评论 {n_rev} | 目标产品评论 {n_pers} | 全类目跌倒叙事 {n_kw}")
    json.dump(
        {"scanned_products": n_meta, "target_products": len(targets),
         "scanned_reviews": n_rev, "pers_reviews": n_pers, "narrative_reviews": n_kw},
        open(OUT / "amazon_stats.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2,
    )


if __name__ == "__main__":
    main()
