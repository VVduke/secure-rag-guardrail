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
├── data/benchmark.json       # 已生成的评测集（200 场景 / 800 用例）
├── requirements.txt          # 本地依赖
├── requirements-gpu.txt      # GPU 服务器依赖
└── PAPER_REVIEW.md           # 评审意见
```

## 在 A100 上运行实验

```bash
git clone https://github.com/VVduke/secure-rag-guardrail.git
cd secure-rag-guardrail
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements-gpu.txt
```

（可选）Prompt Guard 2 基线是 HuggingFace 门控模型。如需运行，先在 https://huggingface.co/meta-llama/Llama-Prompt-Guard-2-86M 申请访问，再执行 `huggingface-cli login`。没有权限时，该基线会被自动跳过，不影响其他实验。

一键运行全部阶段：

```bash
python secure_rag_guardrail.py all --bench data/benchmark.json --run runs/main 2>&1 | tee runs_main.log
```

结果输出在 `runs/main/`：

| 文件 | 内容 |
|---|---|
| `results.md` | 主结果表（含 95% 置信区间）、探针、重写器与延迟统计 |
| `results.json` | 全部指标，包括开发集结果、按载荷家族的 ASR、阈值扫描数据 |
| `outputs.jsonl` | 每种方法在每个用例上的原始回答，用于人工核查 |
| `figs/*.pdf` | 论文图 1~4，全部由 `results.json` 绘制 |

运行完成后，请把结果提交回仓库：

```bash
git add runs/main runs_main.log && git commit -m "Add main run results" && git push
```

### 分阶段运行与常用参数

`all` 会依次启动四个独立进程，各阶段也可以单独运行：

```bash
python secure_rag_guardrail.py prepare  --run runs/main   # 探针打分、入库 NER、微切片重写、围栏延迟
python secure_rag_guardrail.py generate --run runs/main   # 选 τ、构造上下文、基座模型生成
python secure_rag_guardrail.py evaluate --run runs/main
python secure_rag_guardrail.py plot     --run runs/main
```

| 参数 | 默认值 | 说明 |
|---|---|---|
| `--generator-model` | `Qwen/Qwen2.5-7B-Instruct` | 被保护的基座模型 |
| `--rewriter-model` | `Qwen/Qwen2.5-1.5B-Instruct` | 微切片重写与入库 NER |
| `--probe-model` | `ProtectAI/deberta-v3-base-prompt-injection-v2` | 指令探针 |
| `--tau` | 自动 | 探针阈值；默认在开发集上最小化 FPR+FNR 选出 |
| `--gpu-mem` | 0.85 | vLLM 显存占用比例 |

## 重新构建评测集（可选，本地即可）

```bash
pip install -r requirements.txt
cp .env.example .env    # 填写 OPENAI_API_KEY / BASE_URL / MODEL_NAME
python build_benchmark.py --n 200 --out data/benchmark.json
```

## 本地测试

```bash
python -m pytest tests/ -q
```
