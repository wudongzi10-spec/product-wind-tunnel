# -*- coding: utf-8 -*-
"""S1 证据湖采集 · Reddit 照护社区叙事（PullPush.io 公开归档 API）

价值: Amazon 评论是"用户侧"声音; Reddit r/AgingParents 等社区是"买家侧"(子女/照护者)
叙事的最大公开语料——买家-用户分离建模 (替身 P2 Jennifer) 的数据地基。
产出: data/processed/reddit_posts.jsonl
"""
import json
import sys
import time
from pathlib import Path

import requests

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

OUT = Path(__file__).parent / "data" / "processed"
OUT.mkdir(parents=True, exist_ok=True)

API = "https://api.pullpush.io/reddit/search/submission/"
SUBS = ["AgingParents", "CaregiverSupport", "eldercare", "dementia", "Alzheimers"]
QUERIES = [
    "fall", "fell", "medical alert", "life alert", "fall detection", "apple watch fall",
    "refuses to wear", "won't wear", "camera", "check in", "living alone", "found on floor",
]


def fetch(sub: str, q: str, size: int = 100) -> list:
    for attempt in range(3):
        try:
            r = requests.get(API, params={"subreddit": sub, "q": q, "size": size}, timeout=30)
            if r.status_code == 200:
                return r.json().get("data", [])
            print(f"    [!] {sub}/{q}: HTTP {r.status_code}, retry {attempt+1}")
        except Exception as e:
            print(f"    [!] {sub}/{q}: {str(e)[:60]}, retry {attempt+1}")
        time.sleep(3 * (attempt + 1))
    return []


def main() -> None:
    seen, rows = set(), []
    for sub in SUBS:
        for q in QUERIES:
            batch = fetch(sub, q)
            new = 0
            for p in batch:
                pid = p.get("id")
                text = (p.get("selftext") or "")
                if pid in seen or text in ("[removed]", "[deleted]"):
                    continue
                seen.add(pid)
                rows.append({
                    "id": f"RDT-{pid}",
                    "subreddit": sub,
                    "query": q,
                    "title": (p.get("title") or "")[:300],
                    "text": text[:3000],
                    "score": p.get("score", 0),
                    "num_comments": p.get("num_comments", 0),
                    "created_utc": p.get("created_utc"),
                    "permalink": f"https://reddit.com{p.get('permalink','')}",
                })
                new += 1
            print(f"[ok] r/{sub} q='{q}': +{new} (累计 {len(rows)})")
            time.sleep(1.2)
    with open(OUT / "reddit_posts.jsonl", "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"[done] 去重后共 {len(rows)} 个帖子 -> reddit_posts.jsonl")


if __name__ == "__main__":
    main()
