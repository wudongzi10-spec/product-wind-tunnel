# pipeline/ · 产品风洞编排原型

这个目录提供一条可检查的阶段链：读取少量证据卡，按 S1—S4 与审计阶段依次生成 Markdown，并把本次运行的模式、输入条数和产出摘要写入清单。它适合演示流程纪律与人在环交接，**当前不是生产级检索系统或自治多智能体系统**。

## 先看清三种运行方式

| 模式 | 实际发生的事 | 不代表什么 |
|---|---|---|
| `replay` | 从 `../demo/` 复制已有案例到 `outputs/`；不调用模型 | 不是重新执行 AI 流程，也不是一次新的验证 |
| `offline` | `replay` 的兼容别名 | 不是“本地模型推理” |
| `anthropic` / `openai` | 用一个 provider 按配置顺序逐阶段调用模型；可在阶段间加入人工裁定 | 不是相互独立的多智能体对抗，也没有自动事实核验 |

`auto` 会在检测到 API Key 时选择相应在线 provider，否则进入 `replay`。为避免误解，评审演示建议显式写出 provider。

## 安全运行

在 `pipeline/` 目录执行：

```powershell
python -m pip install -r requirements.txt

# 无 Key：只回放仓库内既有案例
python run.py --provider replay

# 只回放一个阶段
python run.py --provider replay --stage s3_tunnel
```

在线原型会产生 API 调用成本，模型输出也必须由人复核。API Key 只放在当前进程的环境变量中，勿写入配置、证据卡、日志或提交记录：

```powershell
$env:ANTHROPIC_API_KEY = "<your-key>"
python run.py --provider anthropic --interactive
Remove-Item Env:ANTHROPIC_API_KEY
```

OpenAI 可对应使用 `OPENAI_API_KEY` 与 `--provider openai`。模型名可通过 `ANTHROPIC_MODEL` / `OPENAI_MODEL` 临时覆盖。运行会改写 `outputs/` 中的同名阶段文件；需要保留旧结果时，请先另存旧目录。

## 当前实现边界

- 在线模式是**单 provider、阶段顺序调用**的编排原型；提示词中的“角色”不等于独立代理进程，也没有自主往返辩论循环。
- 每阶段接收的是 `data/evidence_sample.jsonl` 的 9 条人工整理证据卡；当前未把 29,102 条候选记录接入检索上下文。
- 当前没有向量检索、来源抓取、引用回链检查、自动事实核验或结构化闸门执行器。
- 审计提示词可以要求模型挑错，但审计结果仍是模型输出，必须回到原始来源、抽样框和人工裁定。
- `--interactive` 只负责暂停并把人工意见注入下一阶段，不提供审批身份、版本锁定或权限系统。

因此，这里的可信承诺是“阶段、输入和输出可查看”，不是“生成结论已被证明正确”。

## 运行清单

每次运行结束会生成 `outputs/run_manifest.json`，记录：

- UTC 运行时间、实际 provider 模式与模式说明；
- 在线运行实际模型（回放为 `null`）、证据包及证据卡条数；
- 配置、证据包、提示词与回放源文件的 SHA-256，并标明当前模式是否真正使用；
- 人工注入意见的阶段、字符数与哈希（不重复保存意见正文）；
- 当前已知限制；
- 本次阶段产出文件及其 SHA-256。

清单用于复核“这次运行了什么”和检测事后文件变化；它不是不可篡改存证，也不证明来源或模型输出为真。

## 目录结构

```text
pipeline/
├── run.py                     # 阶段编排、回放、人在环与运行清单
├── config.yaml                # brief、provider、证据文件与阶段定义
├── requirements.txt
├── prompts/
│   ├── s1_scout.md            # 机会侦察
│   ├── s2_personas.md         # 证据锚定替身
│   ├── s2_concepts.md         # 概念发散
│   ├── s3_tunnel.md           # 红队对抗
│   ├── s4_experts.md          # 六类专家压力测试
│   ├── s4_proposal.md         # 提案合成
│   └── auditor.md             # 论断审计
├── data/
│   └── evidence_sample.jsonl  # 9 条可追溯演示证据卡
└── outputs/
    └── run_manifest.json      # 最近一次运行清单
```

## 换品类前要补的工程

修改 `config.yaml` 的 `brief` 与证据文件只能完成演示级迁移。正式迁移还应先建立新的抽样协议与证据 schema，再实现检索、去重、引用校验、结构化门槛和独立评测；专家席位也要按品类重新配置，不能把本案例结论直接平移。
