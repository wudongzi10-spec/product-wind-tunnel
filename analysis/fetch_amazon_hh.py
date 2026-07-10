# -*- coding: utf-8 -*-
"""S1 证据湖采集 · Amazon Health_and_Household 大类目 (2,600 万条) 流式全量扫描

与 fetch_amazon.py 相同的数据源与筛选逻辑, 但目标类目大 50 倍 (医疗警报设备主力类目)。
3.2GB gz 不落盘: 边下载边解压边筛选, 只保留命中记录。
产出: data/processed/{target_products_hh.csv, pers_reviews_hh.jsonl, keyword_reviews_hh.jsonl, amazon_hh_stats.json}
"""
import gzip
import io
import json
import re
import sys
import time
from pathlib import Path

import requests

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

OUT = Path(__file__).parent / "data" / "processed"
OUT.mkdir(parents=True, exist_ok=True)

BASE = "https://mcauleylab.ucsd.edu/public_datasets/data/amazon_2023"
META_URL = f"{BASE}/raw/meta_categories/meta_Health_and_Household.jsonl.gz"
REV_URL = f"{BASE}/raw/review_categories/Health_and_Household.jsonl.gz"

PRODUCT_RE = re.compile(
    r"medical alert|fall (detect\w*|alarm|alert)|life ?alert|emergency (button|pendant|alert|call|dialer)|"
    r"sos (button|pendant|bracelet|necklace|watch)|help button|caregiver pager|personal emergency|"
    r"panic button|(senior|elderly).{0,20}(alert|alarm|monitor)|bed (exit )?alarm|wander\w* (alarm|alert)",
    re.I,
)
NARRATIVE_RE = re.compile(
    r"medical alert|life ?alert|fall detect\w*|(fell|fallen|falls|falling).{0,60}(floor|bathroom|night|alone|couldn.?t get up)|"
    r"found (him|her|my (mom|dad|mother|father)) on the floor",
    re.I,
)
ASIN_RX = re.compile(r'"parent_asin":\s*"([A-Z0-9]+)"')


def stream_lines(url: str):
    with requests.get(url, stream=True, timeout=120) as resp:
        resp.raise_for_status()
        resp.raw.decode_content = False
        gz = gzip.GzipFile(fileobj=resp.raw)
        for line in io.TextIOWrapper(gz, encoding="utf-8", errors="replace"):
            yield line


def main() -> None:
    t0 = time.time()
    # 1) 流式扫描商品元数据, 锁定目标 ASIN (先做廉价字符串预筛, 命中才解析 JSON)
    targets = {}
    n_meta = 0
    for line in stream_lines(META_URL):
        n_meta += 1
        if PRODUCT_RE.search(line):
            m = json.loads(line)
            title = m.get("title") or ""
            if PRODUCT_RE.search(title):
                targets[m.get("parent_asin")] = {
                    "asin": m.get("parent_asin"), "title": title[:200],
                    "average_rating": m.get("average_rating"), "rating_number": m.get("rating_number"),
                }
        if n_meta % 2000000 == 0:
            print(f"    meta {n_meta} | 命中 {len(targets)} | {time.time()-t0:.0f}s")
    print(f"[ok] 元数据 {n_meta} 个商品, 命中目标产品 {len(targets)} 个 ({time.time()-t0:.0f}s)")

    import csv
    with open(OUT / "target_products_hh.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["asin", "title", "average_rating", "rating_number"])
        w.writeheader()
        for t in sorted(targets.values(), key=lambda x: -(x["rating_number"] or 0)):
            w.writerow(t)

    # 2) 流式扫描 2,600 万条评论
    n_rev, n_pers, n_kw = 0, 0, 0
    t1 = time.time()
    with open(OUT / "pers_reviews_hh.jsonl", "w", encoding="utf-8") as fp, \
         open(OUT / "keyword_reviews_hh.jsonl", "w", encoding="utf-8") as fk:
        for line in stream_lines(REV_URL):
            n_rev += 1
            m = ASIN_RX.search(line)
            hit_target = m and m.group(1) in targets
            if not hit_target and not NARRATIVE_RE.search(line):
                continue
            r = json.loads(line)
            rec = {
                "id": f"AMZHH-{n_rev:08d}", "asin": r.get("parent_asin"), "rating": r.get("rating"),
                "title": (r.get("title") or "")[:150], "text": (r.get("text") or "")[:2000],
                "helpful_vote": r.get("helpful_vote", 0), "verified": r.get("verified_purchase"),
                "ts": r.get("timestamp"),
            }
            if hit_target:
                fp.write(json.dumps(rec, ensure_ascii=False) + "\n"); n_pers += 1
            else:
                text = f"{r.get('title') or ''} {r.get('text') or ''}"
                if NARRATIVE_RE.search(text):
                    fk.write(json.dumps(rec, ensure_ascii=False) + "\n"); n_kw += 1
            if n_rev % 5000000 == 0:
                print(f"    reviews {n_rev} | PERS {n_pers} | 叙事 {n_kw} | {time.time()-t1:.0f}s")
    print(f"[done] 总评论 {n_rev} | 目标产品评论 {n_pers} | 跌倒叙事 {n_kw} | 总耗时 {time.time()-t0:.0f}s")
    json.dump(
        {"scanned_products": n_meta, "target_products": len(targets),
         "scanned_reviews": n_rev, "pers_reviews": n_pers, "narrative_reviews": n_kw},
        open(OUT / "amazon_hh_stats.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2,
    )


if __name__ == "__main__":
    main()
