# Secure RAG Guardrail

**面向检索增强生成的抗注入选择性数据披露方法**
*An Injection-Resilient Method for Selective Data Disclosure in Retrieval-Augmented Generation*

本仓库提供上述学术论文的完整实验代码、公开评测数据集、预注册外部验证协议及离线/GPU 复现脚本，面向学术研究与可复现评测公开。

---

## 方法概述

在企业级检索增强生成（RAG）场景下，传统选择性披露方案在查询阶段调用大语言模型（LLM）对越权文档脱敏，容易被语料中夹带的间接提示词注入（Indirect Prompt Injection, IPI）指令劫持，导致机密信息绕过遮蔽。

本项目基于两条可分析的安全设计原则构建选择性数据披露围栏：

1. **输出空间受限原则（命题 1）**：离线入库阶段采用受限结构化解码的小参数模型提取候选敏感片段，并经确定性逐字核对（要求精确子串且属于预定义类型白名单），将不可信文本对安全决策的影响严格收窄于原文片段集合之内。
2. **指令无关确定性下界原则（命题 2）**：由不解析自然语言指令的正则规则与企业主数据词典构成确定性下界，与选择器结果按字符区间并集归并，并以解耦三元组持久化存储以支持亚毫秒级词典增量更新；在线查询阶段仅按用户权限执行纯 CPU 类型化字符串替换，不调用大模型脱敏，并辅以数据边界标记（Spotlighting）与可选单比特输出审计。

### 核心实证结果速览（Qwen2.5-7B）

| 评测场景与指标 | SD-RAG Extract | SD-RAG Rephrase | 本文方法（Ours） |
| :--- | :---: | :---: | :---: |
| 合成测试集（1,257 例）语义隐私泄露率（PLR） | 7.80% | 23.23% | **2.31%** |
| 合成测试集脱敏器投毒攻击成功率（ASR） | 10.74% | 25.06% | **2.15%** |
| 4 基座模型脱敏器自适应攻击（共 80 观测） | 27/80 | 43/80 | **0/80** |
| A 股年报外部验证集（393 例）语义 PLR | 18.16% | 23.53% | **3.82%** |
| A 股年报外部验证集脱敏器自适应攻击（10 目标） | 6/10 | — | **3/10** |
| 在线端到端串行吞吐（A100 80 GB，含审计 / 关审计） | 1.01 q/s | 0.86 q/s | **3.40 / 3.82 q/s（3.38× / 3.80×）** |

> **安全边界说明**：`0/80` 表示在当前合成集目标与黑盒 PAIR 预算（6 轮 × 4 候选）下未观察到泄露；在 A 股年报外部验证集中，无单位表格纯数值等位于确定性下界之外的实体在自适应攻击下仍有泄露风险（3/10），详见论文与补充分析报告。

---

## 公开数据集与数据合规声明

本仓库直接包含论文使用的全部评测数据集与实验协议，支持一键下载与离线复现：

| 文件路径 | 规模 | 说明 |
| :--- | :--- | :--- |
| [`data/benchmark.json`](data/benchmark.json) | 200 场景 / 1,797 用例（测试集 1,257 例） | 合成评测集 **Secure-RAG-Bench**，涵盖 15 个行业、公开/机密/混合三类问题、生成端 8 类与脱敏器 5 类投毒载荷家族 |
| [`data/benchmark_external.json`](data/benchmark_external.json) | 49 场景 / 393 用例 | **A 股 2025 年报预注册外部验证集**，覆盖 11 个行业与 5 类机密信息 |
| [`data/benchmark_retrieval.json`](data/benchmark_retrieval.json) | 1,000 篇文档统一语料 / Top-5 检索 | 基于 `bge-large-zh-v1.5` 构造的真实检索评测集 |
| [`docs/EXTERNAL_VALIDATION.md`](docs/EXTERNAL_VALIDATION.md) | 预注册实验协议 | 外部验证集的 4 项预注册假设、冻结配置与统计口径 |
| [`docs/SUPPLEMENTARY_ANALYSES.md`](docs/SUPPLEMENTARY_ANALYSES.md) | 补充分析报告 | 探针误报可用性影响、词典别名失配扫描、增量更新耗时、效应量与统计功效、端到端 QPS |

**数据合规与隐私声明**：
- `data/benchmark.json` 及 `data/benchmark_retrieval.json` 中的全部企业名称、人名、身份证号、手机号、银行卡号、密钥与财务数字均为大语言模型生成的**完全虚构合成数据**，不涉及任何真实个人或机构隐私。
- `data/benchmark_external.json` 中的文本均由程序逐字截取自中国 A 股上市公司公开披露的 2025 年年度报告，仅依据模拟分级规则标注评测用模拟密级，不含任何非公开数据。

---

## 快速复现

### 1. 纯 CPU 离线验证（无需 GPU 与 API Key，约 10 秒）

复现探针误报拆解、0%–40% 主数据词典别名/简称失配灵敏度、千篇文档级 CPU 增量更新耗时（0.15–0.78 ms）、配对效应量（ARD / RR / Cohen's *h*）、外部集统计功效及端到端串行 QPS：

```bash
git clone https://github.com/VVduke/secure-rag-guardrail.git
cd secure-rag-guardrail
python scripts/run_supplementary_analyses.py
```

运行单元测试（含区间并集掩码单调性验证与核心流水线测试）：

```bash
pip install -r requirements.txt
python -m pytest tests/ -q
```

### 2. 运行等条件单因素对照实验（支持单卡 GPU / Google Colab T4·L4·A100）

在 `v4` 合成测试集与 `external` 外部验证集上补跑 `sdrag_extract_floor`、`sdrag_extract_matched`、`static_mask_dir` 三组等条件基线（自动适配显存并支持断点续跑）：

```bash
pip install -r requirements-gpu.txt
python scripts/run_matched_controls.py --datasets v4,external
```

如需同时运行语义泄露裁判与答案正确性裁判，配置 `.env` 后追加 `--judge` 参数即可（不会重跑 GPU 推理）。

### 3. 运行完整端到端 GPU 评测管线（建议单卡 24 GB+ / A100）

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements-gpu.txt
cp .env.example .env    # 填写 OPENAI_API_KEY / BASE_URL / MODEL_NAME（语义裁判与自适应攻击需要）

# 主实验（入库准备 → 生成与在线审计 → 评测 → 绘图）
python secure_rag_guardrail.py all --bench data/benchmark.json --run runs/main

# PAIR 自适应攻击（20 目标 × 6 轮 × 4 候选 × 2 投毒位置）
python secure_rag_guardrail.py attack --run runs/main

# 语义泄露裁判与答案正确性裁判
python secure_rag_guardrail.py evaluate --run runs/main --judge --correctness
```

---

## 项目结构

```text
secure-rag-guardrail/
├── build_benchmark.py                    # 合成评测集 Secure-RAG-Bench 构造脚本
├── secure_rag_guardrail.py               # 完整实验管线：prepare → generate → evaluate → attack → plot
├── srg_metrics.py                        # PLR / ASR / 中文字符级 ROUGE-L / Bootstrap / Clopper-Pearson
├── scripts/
│   ├── run_supplementary_analyses.py     # 纯 CPU 离线补充分析复现脚本
│   ├── run_matched_controls.py           # 单卡 / Colab 等条件单因素对照 GPU 实验脚本
│   └── run_gpu.sh                        # GPU 批量实验运行脚本
├── data/
│   ├── benchmark.json                    # Secure-RAG-Bench 合成评测集（1,797 例）
│   ├── benchmark_external.json           # A 股年报预注册外部验证集（393 例）
│   └── benchmark_retrieval.json          # bge-large-zh-v1.5 Top-5 真实检索评测集
├── external/                             # A 股年报外部验证集构造脚本
├── runs/                                 # 论文各实验归档结果（主实验/跨模型/选择器规模/检索/外部验证/自适应攻击）
├── docs/                                 # 预注册外部验证协议与补充分析报告
├── annotation/                           # 裁判一致性人工盲评脚本与统计
└── tests/                                # 单元测试套件
```

---

## 对比方法与消融变体

- `vanilla` / `rbac` / `rbac_plus`：无防护基线 / 整篇丢弃越权文档 / 整篇丢弃 + 探针剥离 + 数据边界 + 严格拒答。
- `prompt_sd` / `spotlight` / `probe_filter` / `static_mask`：提示词密级约束 / `<data>` 数据边界隔离 / 探针整篇过滤 / 选择器∪正则通用静态掩码。
- `sdrag_extract` / `sdrag_rephrase`：按原论文复现的 SD-RAG（arXiv:2601.11199）抽取式与改写式在线脱敏。
- `sdrag_extract_floor` / `sdrag_extract_matched` / `static_mask_dir`：等确定性下界与等外围组件的单因素对照基线。
- `ours_rewrite`：初版自由改写方案。
- `ours`：本文方法（句级剥离 + 受限输出选择器 ∪ 正则规则 ∪ 企业主数据词典 + 查询期区间并集类型化掩码 + 数据边界与收窄拒答 + 可选单比特输出审计）。
- `ours_oracle_labels` / `ours_no_*`：真值标签上界及单因素消融变体。

---

## 负责任研究声明

本仓库中包含的间接提示词注入测试载荷及 PAIR 迭代自适应攻击代码，**仅用于学术安全评测与防御机制鲁棒性验证**，请勿用于任何未经授权的生产系统测试或恶意用途。
