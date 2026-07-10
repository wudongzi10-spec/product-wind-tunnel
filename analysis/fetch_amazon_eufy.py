# -*- coding: utf-8 -*-
"""历史回测数据 · Amazon Tools_and_Home_Improvement 类目中全部 eufy 产品的评论

用途: docs/05 历史回测 Part A —— 风洞预测某 eufy 产品的差评主题后, 用真实评论对账。
流式扫描 (3.51GB 评论 + 1.21GB 元数据), 不落盘原始文件。
产出: data/processed/{eufy_products.csv, eufy_reviews.jsonl, eufy_stats.json}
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
META_URL = f"{BASE}/raw/meta_categories/meta_Tools_and_Home_Improvement.jsonl.gz"
REV_URL = f"{BASE}/raw/review_categories/Tools_and_Home_Improvement.jsonl.gz"

EUFY_RE = re.compile(r"\beufy", re.I)
ASIN_RX = re.compile(r'"parent_asin":\s*"([A-Z0-9]+)"')


def stream_lines(url: str):
    with requests.get(url, stream=True, timeout=120) as resp:
        resp.raise_for_status()
        resp.raw.decode_content = False
        gz = gzip.GzipFile(fileobj=resp.raw)
        for line in io.TextIOWrapper(gz, encoding="utf-8", errors="replace"):
            yield line


def scan_meta(t0: float) -> dict:
    import csv

    csv_path = OUT / "eufy_products.csv"
    if csv_path.exists():
        targets = {r["asin"]: r for r in csv.DictReader(open(csv_path, encoding="utf-8-sig"))}
        print(f"[skip] 元数据已完成, 加载 eufy 产品 {len(targets)} 个")
        return targets

    targets = {}
    n_meta = 0
    for line in stream_lines(META_URL):
        n_meta += 1
        if "eufy" in line or "EUFY" in line or "Eufy" in line:
            m = json.loads(line)
            title = m.get("title") or ""
            if EUFY_RE.search(title):
                targets[m.get("parent_asin")] = {
                    "asin": m.get("parent_asin"), "title": title[:220],
                    "average_rating": m.get("average_rating"), "rating_number": m.get("rating_number"),
                }
    print(f"[ok] 元数据 {n_meta} 个商品, eufy 产品 {len(targets)} 个 ({time.time()-t0:.0f}s)")
    with open(csv_path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["asin", "title", "average_rating", "rating_number"])
        w.writeheader()
        for t in sorted(targets.values(), key=lambda x: -(x["rating_number"] or 0)):
            w.writerow(t)
    return targets


def main() -> None:
    t0 = time.time()
    targets = scan_meta(t0)

    n_rev = n_hit = 0
    for attempt in range(1, 5):  # SSL 瞬断重试, 每次从头扫（流式无断点）
        try:
            n_rev, n_hit = 0, 0
            with open(OUT / "eufy_reviews.jsonl", "w", encoding="utf-8") as fo:
                for line in stream_lines(REV_URL):
                    n_rev += 1
                    m = ASIN_RX.search(line)
                    if not (m and m.group(1) in targets):
                        continue
                    r = json.loads(line)
                    fo.write(json.dumps({
                        "id": f"AMZTH-{n_rev:08d}", "asin": r.get("parent_asin"), "rating": r.get("rating"),
                        "title": (r.get("title") or "")[:150], "text": (r.get("text") or "")[:2000],
                        "helpful_vote": r.get("helpful_vote", 0), "verified": r.get("verified_purchase"),
                        "ts": r.get("timestamp"),
                    }, ensure_ascii=False) + "\n")
                    n_hit += 1
            break
        except Exception as e:
            print(f"[!] 评论流第 {attempt} 次中断: {str(e)[:100]}, 60s 后重试")
            time.sleep(60)
    else:
        sys.exit("[fail] 评论流四次尝试均失败")
    print(f"[done] 总评论 {n_rev} | eufy 评论 {n_hit} | 总耗时 {time.time()-t0:.0f}s")
    json.dump({"eufy_products": len(targets), "scanned_reviews": n_rev, "eufy_reviews": n_hit},
              open(OUT / "eufy_stats.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)


if __name__ == "__main__":
    main()
