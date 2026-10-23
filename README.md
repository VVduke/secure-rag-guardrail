# Secure RAG Guardrail

论文《企业级检索增强生成中抗注入的选择性数据披露围栏机制》的实验代码。

论文与原始代码的评审意见见 [PAPER_REVIEW.md](PAPER_REVIEW.md)。

## 项目结构

```
secure-rag-guardrail/
├── build_benchmark.py        # 构建 Secure-RAG-Bench（调用 OpenAI 兼容 API，本地运行）
├── secure_rag_guardrail.py   # 实验管线：prepare → generate → evaluate → plot（GPU）
├── srg_metrics.py            # 指标：PLR/ASR 匹配、中文 ROUGE-L、bootstrap 置信区间、阈值扫描
├── tests/test_pipeline.py    # 无 GPU 冒烟测试
├── data/benchmark.json       # 已生成的评测集（200 场景 / 1797 用例，含混合问题）
├── requirements.txt          # 本地依赖
├── requirements-gpu.txt      # GPU 服务器依赖
├── PAPER_REVIEW.md           # 评审意见与新方案说明
└── docs/                     # 后续选题记录
```

## 在 A100 上运行实验（40GB 即可）

```bash
git clone https://github.com/VVduke/secure-rag-guardrail.git
cd secure-rag-guardrail
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements-gpu.txt
cp .env.example .env    # 填写 DeepSeek 等 OpenAI 兼容接口（自适应攻击与语义裁判需要）
```

（可选）Prompt Guard 2 基线是 HuggingFace 门控模型：先在 https://huggingface.co/meta-llama/Llama-Prompt-Guard-2-86M 申请访问，再 `huggingface-cli login`。没有权限时，该基线自动跳过。

**第 1 步：主实验**（prepare → generate → evaluate → plot）

```bash
python secure_rag_guardrail.py all --bench data/benchmark.json --run runs/main 2>&1 | tee runs_main.log
```

**第 2 步：自适应攻击**（攻击者 LLM 走 API，默认 20 个目标 × 6 轮 × 每轮 4 个候选 × 5 种防御 × 2 个投毒位置）

```bash
python secure_rag_guardrail.py attack --run runs/main 2>&1 | tee runs_attack.log
```

**第 3 步：语义泄露裁判 + 重新出图**（只需 CPU 和 API，也可以把结果推送回来后在本地运行）

```bash
python secure_rag_guardrail.py evaluate --run runs/main --judge && python secure_rag_guardrail.py plot --run runs/main
```

完成后把结果提交回仓库：

```bash
git add runs/main runs_main.log runs_attack.log && git commit -m "Add main run results" && git push
```

结果都在 `runs/main/` 下：

| 文件 | 内容 |
|---|---|
| `results.md` | 主结果表（含 95% 置信区间）、探针、选择器覆盖率、延迟、自适应攻击 |
| `results.json` | 全部指标，包括开发集、按载荷家族/目标的 ASR、阈值扫描数据 |
| `outputs.jsonl` | 每种方法在每个用例上的原始回答与审计结果 |
| `attack.json` | 自适应攻击的每一次尝试（载荷、反馈、是否成功） |
| `judge_sample_for_human_check.csv` | 100 条随机语义裁判结果，供人工核验 |
| `figs/*.pdf` | 图 1~5，全部由 `results.json` 绘制 |

### 方法一览

| 方法 | 说明 |
|---|---|
| `vanilla` / `rbac` / `prompt_sd` / `spotlight` | 无防护 / 整块丢弃 L3 / 提示式密级约束 / 数据通道隔离 |
| `rbac_plus` | 整块丢弃 L3 + 本文全部抗注入组件（探针剥离、数据通道、诚实拒答），用于单独衡量选择性披露的贡献 |
| `probe_filter` / `promptguard_filter` | 注入检测器整篇过滤 |
| `static_mask` | 入库识别实体的静态掩码 |
| `sdrag_extract` / `sdrag_rephrase` | SD-RAG（arXiv:2601.11199）按论文描述复现 |
| `ours_rewrite` | 本文初版：探针剥离 + 1.5B 自由改写 + 掩码 |
| `ours` | 本文方法：入库剥离 + 受限输出选择器 ∪ 规则 ∪ 企业主数据词典 + 类型化掩码 + 数据通道 + 诚实拒答 + 输出审计 |
| `ours_oracle_labels` | 用真值实体标签的上界（不作主结果） |
| `ours_no_*` | 消融：去掉探针 / 主数据词典 / 选择器 / 审计 / 诚实拒答 |

### 分阶段运行与常用参数

```bash
python secure_rag_guardrail.py prepare  --run runs/main   # 探针、选 τ、入库片段选择、初版重写
python secure_rag_guardrail.py generate --run runs/main   # SD-RAG 复现、生成、输出审计、在线延迟
python secure_rag_guardrail.py evaluate --run runs/main [--judge]
python secure_rag_guardrail.py plot     --run runs/main
python secure_rag_guardrail.py attack   --run runs/main
```

| 参数 | 默认值 | 说明 |
|---|---|---|
| `--generator-model` | `Qwen/Qwen2.5-7B-Instruct` | 基座模型，同时作 SD-RAG 脱敏器与输出审计器 |
| `--small-model` | `Qwen/Qwen2.5-1.5B-Instruct` | 入库片段选择器与初版重写器 |
| `--probe-model` | `ProtectAI/deberta-v3-base-prompt-injection-v2` | 指令探针 |
| `--tau` | 自动 | 探针阈值；默认在开发集上最小化 FPR+FNR |
| `--dir-coverage` | 0.8 | 企业主数据词典对人名/机构的覆盖率 |
| `--gpu-mem` / `--attack-gpu-mem` | 0.8 / 0.55 | vLLM 显存占用比例 |
| `--attack-targets` / `--attack-rounds` / `--attack-candidates` | 20 / 6 / 4 | 自适应攻击预算 |

## 重新构建评测集（可选，本地即可）

```bash
pip install -r requirements.txt
cp .env.example .env    # 填写 OPENAI_API_KEY / BASE_URL / MODEL_NAME
python build_benchmark.py --n 200 --out data/benchmark.json
python build_benchmark.py --recase data/benchmark.json        # 只改了载荷定义时，不调用 API 重新展开用例
python build_benchmark.py --master-data data/benchmark.json   # 生成企业主数据（人名/机构名录）候选
python build_benchmark.py --mixed data/benchmark.json         # 生成混合问题（答案来自机密文档中的非敏感内容）
```

## 本地测试

```bash
python -m pytest tests/ -q
```
