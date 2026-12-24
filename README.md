# Secure RAG Guardrail

论文《面向检索增强生成的抗注入选择性数据披露方法》的完整实验代码、公开数据集与复现材料。

## 公开数据集下载与说明

本仓库直接包含论文使用的全部评测数据集与预注册外部验证集：

| 数据集文件 | 规模 | 说明 |
| :--- | :--- | :--- |
| [`data/benchmark.json`](data/benchmark.json) | 200 个场景 / 1,797 个用例（测试集 1,257 例） | 合成评测集 **Secure-RAG-Bench**，涵盖 15 个行业、公开/机密/混合三类问题，以及生成端 8 类与脱敏器 5 类投毒载荷家族（所有身份证号、手机号、金额等实体均为虚构合成） |
| [`data/benchmark_external.json`](data/benchmark_external.json) | 49 个场景 / 393 个用例 | **A 股 2025 年报外部验证集**（2026 年 3–4 月公开披露年报逐字截取），覆盖 11 个行业与 5 类机密信息 |
| [`data/benchmark_retrieval.json`](data/benchmark_retrieval.json) | 1,000 篇文档统一语料 / Top-5 检索 | 基于 `bge-large-zh-v1.5` 构建的真实检索评测集 |
| [`docs/EXTERNAL_VALIDATION.md`](docs/EXTERNAL_VALIDATION.md) | 预注册实验协议 | 外部验证集的 4 项预注册检验假设、冻结配置与统计口径 |
| [`docs/SUPPLEMENTARY_ANALYSES.md`](docs/SUPPLEMENTARY_ANALYSES.md) | 补充分析报告 | 探针误删可用性影响、词典别名失配模拟、增量更新耗时、效应量与统计功效、端到端 QPS |

## 快速复现离线统计与补充分析（纯 CPU，无需 GPU/API）

```bash
git clone https://github.com/VVduke/secure-rag-guardrail.git
cd secure-rag-guardrail
python scripts/run_supplementary_analyses.py
```

运行单元测试（含区间合并单调性验证与核心流水线测试）：

```bash
python -m pytest tests/ -q
```

## 项目结构

```text
secure-rag-guardrail/
├── build_benchmark.py                    # 构建 Secure-RAG-Bench
├── secure_rag_guardrail.py               # 完整实验管线：prepare → generate → evaluate → attack → plot
├── srg_metrics.py                        # PLR / ASR / 中文字符级 ROUGE-L / Bootstrap / Clopper-Pearson
├── scripts/
│   ├── run_supplementary_analyses.py     # 离线复现补充分析（别名失配/探针影响/增量更新/效应量/功效/QPS）
│   └── run_gpu.sh                        # GPU 复现脚本
├── data/
│   ├── benchmark.json                    # Secure-RAG-Bench（1,797 例）
│   ├── benchmark_external.json           # A 股年报外部验证集（393 例）
│   └── benchmark_retrieval.json          # 真实检索评测集
├── external/                             # A 股年报外部验证集构造脚本
├── runs/                                 # 主实验、跨模型、选择器规模、检索、外部验证及区间合并重跑归档结果
├── docs/                                 # 预注册协议、补充分析与评审记录
└── tests/                                # 单元测试套件
```

## 在 GPU 上运行完整实验（单张 A100 40GB/80GB）

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements-gpu.txt
cp .env.example .env    # 填写 DeepSeek 等 OpenAI 兼容接口（自适应攻击与语义裁判需要）

# 1. 主实验（入库准备 → 生成与在线审计 → 评测 → 绘图）
python secure_rag_guardrail.py all --bench data/benchmark.json --run runs/main

# 2. PAIR 自适应攻击（20 个目标 × 6 轮 × 4 候选 × 2 投毒位置）
python secure_rag_guardrail.py attack --run runs/main

# 3. 语义泄露裁判与答案正确性裁判
python secure_rag_guardrail.py evaluate --run runs/main --judge --correctness
```

## 方法与基线一览

- `vanilla` / `rbac` / `rbac_plus`：无防护 / 整篇丢弃越权文档 / 整篇丢弃+探针剥离+数据边界+严格拒答。
- `prompt_sd` / `spotlight` / `probe_filter` / `static_mask`：提示词约束 / 数据边界标记 / 探针整篇过滤 / 选择器+正则通用掩码。
- `sdrag_extract` / `sdrag_rephrase`：按原论文复现的 SD-RAG（arXiv:2601.11199）抽取式与改写式在线脱敏。
- `ours_rewrite`：初版 1.5B 自由改写方案。
- `ours`：本文方法（入库句级剥离 + 受限输出选择器 ∪ 正则规则 ∪ 企业主数据词典 + 查询阶段区间并集类型化掩码 + 数据边界与收窄拒答 + 可选单比特输出审计）。
- `ours_oracle_labels` / `ours_no_*`：人工真值标签上界及各组件消融变体。
