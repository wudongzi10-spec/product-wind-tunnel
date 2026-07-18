# -*- coding: utf-8 -*-
"""产品风洞 (Product Wind Tunnel) · AI 原生产品定义工作流 · 编排器

用法:
    python run.py                     # 有 API Key 时在线生成；否则进入案例回放
    python run.py --provider replay   # 回放既有案例，不调用模型
    python run.py --provider offline  # replay 的兼容别名
    python run.py --stage s3_tunnel   # 只跑指定阶段
    python run.py --interactive       # 每阶段结束暂停, 人类大法官可注入裁定意见

设计原则: AI 管广度/证据/模拟/挑错, 人管品味/取舍/拍板 —— 因此编排器支持
人在环 (--interactive), 每阶段产出落盘为 Markdown, 供人类终裁后进入下一阶段。

重要边界：replay/offline 只是复制并展示已经生成的 demo 案例，不等于重新执行
AI 工作流；在线 provider 是阶段编排原型，也不等同于生产级多智能体系统。
"""
import argparse
import hashlib
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

import yaml

# Windows GBK 控制台兼容
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

HERE = Path(__file__).parent
DEMO_DIR = HERE.parent / "demo"

# 案例回放: 阶段 -> 已有示范产出 (评委无 API Key 也能浏览完整案例)
CASE_REPLAY = {
    "s1_scout": "01_机会地图.md",
    "s2_personas": "02_用户替身卡与概念候选.md",
    "s2_concepts": "02_用户替身卡与概念候选.md",
    "s3_tunnel": "03_风洞对抗实录.md",
    "s4_experts": "04_专家陪审团裁定.md",
    "s4_proposal": "05_产品提案_eufyCare守护站.md",
    "audit": "07_审计与纠偏实录.md",
}


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def pick_provider(requested: str) -> str:
    if requested == "offline":
        print("[i] provider=offline 是兼容别名；当前明确标记为案例回放 replay")
        return "replay"
    if requested != "auto":
        return requested
    if os.environ.get("ANTHROPIC_API_KEY"):
        return "anthropic"
    if os.environ.get("OPENAI_API_KEY"):
        return "openai"
    print("[i] 未检测到 API Key，进入案例回放模式；不会调用模型或重新生成内容")
    return "replay"


def call_llm(provider: str, cfg: dict, system_prompt: str, user_prompt: str) -> str:
    if provider == "anthropic":
        import anthropic

        client = anthropic.Anthropic()
        resp = client.messages.create(
            model=os.environ.get("ANTHROPIC_MODEL", cfg["model"]["anthropic"]),
            max_tokens=cfg.get("max_tokens", 4000),
            system=system_prompt,
            messages=[{"role": "user", "content": user_prompt}],
        )
        return "".join(b.text for b in resp.content if b.type == "text")
    if provider == "openai":
        from openai import OpenAI

        client = OpenAI()
        resp = client.chat.completions.create(
            model=os.environ.get("OPENAI_MODEL", cfg["model"]["openai"]),
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        )
        return resp.choices[0].message.content
    raise ValueError(f"未知 provider: {provider}")


def load_evidence(cfg: dict) -> str:
    path = HERE / cfg["evidence_file"]
    lines = [json.loads(l) for l in path.read_text(encoding="utf-8").split("\n") if l.strip()]
    return "\n".join(
        f"[{e['id']}]({e['kind']}/{e['segment']}) {e['fact']} —— 来源: {e['source']}" for e in lines
    )


def run_stage(stage: dict, cfg: dict, provider: str, out_dir: Path, human_notes: str) -> str:
    name = stage["name"]
    if provider == "replay":
        replay = CASE_REPLAY.get(name)
        if replay is None:
            print(f"[-] {name}: 案例回放无对应文件，跳过")
            return ""
        content = (DEMO_DIR / replay).read_text(encoding="utf-8")
        # demo/ 与 pipeline/outputs/ 的相对层级不同，回放时修正证据链接。
        content = content.replace("](../docs/", "](../../docs/")
        content = content.replace("](../analysis/", "](../../analysis/")
        content = content.replace("](../pipeline/", "](../")
        print(f"[REPLAY] {name}: 展示既有案例 demo/{replay}（未调用模型）")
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
    ap.add_argument("--provider", default=None, help="auto|anthropic|openai|replay|offline(兼容别名)")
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

    mode_note = (
        "案例回放：复制既有 demo，不调用模型、不代表重新运行 AI 流程"
        if provider == "replay"
        else "在线阶段编排原型：调用单一 provider 顺序生成，非生产级多智能体系统"
    )
    print(f"=== 产品风洞启动 | provider={provider} | 阶段数={len(stages)} ===")
    print(f"=== 模式说明：{mode_note} ===")
    human_notes = ""
    human_interventions = []
    for stage in stages:
        run_stage(stage, cfg, provider, out_dir, human_notes)
        human_notes = ""
        if args.interactive and provider != "replay":
            human_notes = input(f"[人在环] {stage['name']} 已落盘。回车继续, 或输入裁定意见注入下一阶段 > ").strip()
            if human_notes:
                human_interventions.append(
                    {
                        "after_stage": stage["name"],
                        "character_count": len(human_notes),
                        "sha256": hashlib.sha256(human_notes.encode("utf-8")).hexdigest(),
                    }
                )

    evidence_path = HERE / cfg["evidence_file"]
    evidence_count = len(
        [line for line in evidence_path.read_text(encoding="utf-8").split("\n") if line.strip()]
    )
    output_records = []
    for stage in stages:
        path = out_dir / stage["output"]
        if path.exists():
            output_records.append(
                {
                    "stage": stage["name"],
                    "file": stage["output"],
                    "sha256": sha256_file(path),
                }
            )
    input_records = [
        {"kind": "config", "file": "config.yaml", "sha256": sha256_file(HERE / "config.yaml")},
        {
            "kind": "evidence_pack",
            "file": cfg["evidence_file"],
            "sha256": sha256_file(evidence_path),
        },
    ]
    for stage in stages:
        prompt_path = HERE / stage["prompt"]
        if prompt_path.exists():
            input_records.append(
                {
                    "kind": "configured_prompt",
                    "stage": stage["name"],
                    "file": stage["prompt"],
                    "sha256": sha256_file(prompt_path),
                    "used_in_this_mode": provider != "replay",
                }
            )
        if provider == "replay" and stage["name"] in CASE_REPLAY:
            replay_path = DEMO_DIR / CASE_REPLAY[stage["name"]]
            input_records.append(
                {
                    "kind": "replay_source",
                    "stage": stage["name"],
                    "file": str(replay_path.relative_to(HERE.parent)).replace("\\", "/"),
                    "sha256": sha256_file(replay_path),
                    "used_in_this_mode": True,
                }
            )
    model_name = None
    if provider in {"anthropic", "openai"}:
        model_name = os.environ.get(f"{provider.upper()}_MODEL", cfg["model"][provider])
    manifest = {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "provider_mode": provider,
        "model": model_name,
        "mode_note": mode_note,
        "evidence_pack": cfg["evidence_file"],
        "evidence_record_count": evidence_count,
        "human_interventions": human_interventions,
        "inputs": input_records,
        "limitations": [
            "当前 evidence_file 是人工整理的证据卡样本，不是 29,102 条候选语料的直接接入。",
            "大语料检索、独立对抗循环和自动结构校验尚未实现。",
        ],
        "outputs": output_records,
    }
    (out_dir / "run_manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"=== 完成。产出目录: {out_dir} ===")


if __name__ == "__main__":
    main()
