# -*- coding: utf-8 -*-
"""产品风洞 (Product Wind Tunnel) · AI 原生产品定义工作流 · 编排器

用法:
    python run.py                     # 自动选择可用 provider, 跑全流程
    python run.py --provider offline  # 无 API Key 时回放示范运行 (../demo)
    python run.py --stage s3_tunnel   # 只跑指定阶段
    python run.py --interactive       # 每阶段结束暂停, 人类大法官可注入裁定意见

设计原则: AI 管广度/证据/模拟/挑错, 人管品味/取舍/拍板 —— 因此编排器支持
人在环 (--interactive), 每阶段产出落盘为 Markdown, 供人类终裁后进入下一阶段。
"""
import argparse
import json
import os
import sys
from pathlib import Path

import yaml

# Windows GBK 控制台兼容
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

HERE = Path(__file__).parent
DEMO_DIR = HERE.parent / "demo"

# 离线回放: 阶段 -> 示范运行产出 (评委无 API Key 也能看到完整流程)
OFFLINE_REPLAY = {
    "s1_scout": "01_机会地图.md",
    "s2_personas": "02_用户替身卡与概念候选.md",
    "s2_concepts": "02_用户替身卡与概念候选.md",
    "s3_tunnel": "03_风洞对抗实录.md",
    "s4_experts": "04_专家陪审团裁定.md",
    "s4_proposal": "05_产品提案_eufyCare守护站.md",
    "audit": None,  # 审计阶段无预录产出, 离线模式跳过
}


def pick_provider(requested: str) -> str:
    if requested != "auto":
        return requested
    if os.environ.get("ANTHROPIC_API_KEY"):
        return "anthropic"
    if os.environ.get("OPENAI_API_KEY"):
        return "openai"
    print("[i] 未检测到 ANTHROPIC_API_KEY / OPENAI_API_KEY, 进入离线回放模式")
    return "offline"


def call_llm(provider: str, cfg: dict, system_prompt: str, user_prompt: str) -> str:
    if provider == "anthropic":
        import anthropic

        client = anthropic.Anthropic()
        resp = client.messages.create(
            model=cfg["model"]["anthropic"],
            max_tokens=cfg.get("max_tokens", 4000),
            system=system_prompt,
            messages=[{"role": "user", "content": user_prompt}],
        )
        return "".join(b.text for b in resp.content if b.type == "text")
    if provider == "openai":
        from openai import OpenAI

        client = OpenAI()
        resp = client.chat.completions.create(
            model=cfg["model"]["openai"],
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        )
        return resp.choices[0].message.content
    raise ValueError(f"未知 provider: {provider}")


def load_evidence(cfg: dict) -> str:
    path = HERE / cfg["evidence_file"]
    lines = [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]
    return "\n".join(
        f"[{e['id']}]({e['kind']}/{e['segment']}) {e['fact']} —— 来源: {e['source']}" for e in lines
    )


def run_stage(stage: dict, cfg: dict, provider: str, out_dir: Path, human_notes: str) -> str:
    name = stage["name"]
    if provider == "offline":
        replay = OFFLINE_REPLAY.get(name)
        if replay is None:
            print(f"[-] {name}: 离线模式跳过")
            return ""
        content = (DEMO_DIR / replay).read_text(encoding="utf-8")
        print(f"[OK] {name}: 回放示范运行 demo/{replay}")
    else:
        system_prompt = (HERE / stage["prompt"]).read_text(encoding="utf-8")
        parts = [f"## 品类 Brief\n{cfg['brief']}", f"## 证据湖\n{load_evidence(cfg)}"]
        for inp in stage["inputs"]:
            prev = out_dir / inp
            if prev.exists():
                parts.append(f"## 上游产出: {inp}\n{prev.read_text(encoding='utf-8')}")
        if human_notes:
            parts.append(f"## 人类大法官对上一阶段的裁定意见 (最高优先级)\n{human_notes}")
        content = call_llm(provider, cfg, system_prompt, "\n\n---\n\n".join(parts))
        print(f"[OK] {name}: 生成完成 ({len(content)} 字符)")

    out_path = out_dir / stage["output"]
    out_path.write_text(content, encoding="utf-8")
    return content


def main() -> None:
    ap = argparse.ArgumentParser(description="产品风洞编排器")
    ap.add_argument("--stage", default="all", help="all 或指定阶段名")
    ap.add_argument("--provider", default=None, help="auto|anthropic|openai|offline")
    ap.add_argument("--interactive", action="store_true", help="每阶段暂停, 允许人类注入裁定")
    args = ap.parse_args()

    cfg = yaml.safe_load((HERE / "config.yaml").read_text(encoding="utf-8"))
    provider = pick_provider(args.provider or cfg.get("provider", "auto"))
    out_dir = HERE / cfg["output_dir"]
    out_dir.mkdir(exist_ok=True)

    stages = cfg["stages"]
    if args.stage != "all":
        stages = [s for s in stages if s["name"] == args.stage]
        if not stages:
            sys.exit(f"未找到阶段: {args.stage}")

    print(f"=== 产品风洞启动 | provider={provider} | 阶段数={len(stages)} ===")
    human_notes = ""
    for stage in stages:
        run_stage(stage, cfg, provider, out_dir, human_notes)
        human_notes = ""
        if args.interactive and provider != "offline":
            human_notes = input(f"[人在环] {stage['name']} 已落盘。回车继续, 或输入裁定意见注入下一阶段 > ").strip()
    print(f"=== 完成。产出目录: {out_dir} ===")


if __name__ == "__main__":
    main()
