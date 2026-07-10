# pipeline/ · 产品风洞可运行实现

## 快速开始

```bash
pip install -r requirements.txt

# 方式一：有 API Key（Anthropic 或 OpenAI 任一）
set ANTHROPIC_API_KEY=sk-...      # Windows; macOS/Linux 用 export
python run.py                      # 全流程，产出写入 outputs/

# 方式二：无 Key 离线回放（评委模式）
python run.py --provider offline   # 回放 ../demo 的完整示范运行

# 人在环模式（体现"人管品味与拍板"铁律）
python run.py --interactive        # 每阶段暂停，可注入大法官裁定意见
```

## 结构

```
pipeline/
├── run.py            # 编排器（阶段链、人在环、多 provider、离线回放）
├── config.yaml       # 品类 brief / 证据源 / 阶段定义 —— 换品类只改这里
├── prompts/          # ★ 方法论的核心 IP：七个角色提示词
│   ├── s1_scout.md       侦察：证据湖 + 机会评分（铁律：禁止出现解决方案）
│   ├── s2_personas.md    塑形：数据锚定替身（用户/买家/非用户三类强制）
│   ├── s2_concepts.md    塑形：概念工厂（强制发散 15-20 个，含 3 个荒谬概念）
│   ├── s3_tunnel.md      风洞：概念存活赛（红队 KPI=击杀数，反谄媚机制）
│   ├── s4_experts.md     定型：五席专家 + 虚拟货架测试 + 预失败复盘
│   ├── s4_proposal.md    定型：证据链提案合成
│   └── auditor.md        幻觉审计员（只有否决权，没有修改权）
└── data/
    └── evidence_sample.jsonl   # 证据湖样本（8 条，真实来源可溯；正式赛程替换为万条级）
```

## 证据湖数据

两层数据源，均可复现：

1. **桌面研究证据**（`data/evidence_sample.jsonl`，8 条，来源链接内嵌可逐条核验）——用于快速演示；
2. **大规模真实语料**（[analysis/](../analysis/) 采集产出）——Amazon Reviews 2023 学术数据集两类目全量扫描 + Reddit 照护社区归档，处理后语料在 `analysis/data/processed/`，运行 `analysis/fetch_*.py` 可完整重建。正式运行时将 `config.yaml` 的 `evidence_file` 指向处理后语料即可。

## 迁移到其他品类

改 `config.yaml` 的 `brief` 与 `evidence_file`，按需增删 `s4_experts.md` 的专家席位（如充电品类加"快充协议专家"）。流程、铁律、反谄媚机制均品类无关。
