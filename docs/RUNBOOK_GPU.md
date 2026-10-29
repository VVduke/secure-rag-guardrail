# GPU 服务器运行清单（A100 / A800 / 48GB 级显卡）

## 1. 确认机器

```bash
nvidia-smi
python3 --version
```

GPU 显存至少 40GB；Python 3.10~3.12 均可。

## 2. 网络设置（按机器位置选一种）

**国内机器（AutoDL 等）**：开启学术加速，直接用官方源（国内清华镜像可能缺少 vllm）：

```bash
source /etc/network_turbo
```

**海外机器（RunPod 等）**：无需设置。

## 3. 拉取代码

仓库为私有仓库，`git` 询问密码时粘贴 GitHub Personal Access Token（只需该仓库的 Contents 权限；之后要推送结果则需 Read and write）：

```bash
cd ~ && git clone https://github.com/VVduke/secure-rag-guardrail.git && cd secure-rag-guardrail
```

已经克隆过的话：`cd secure-rag-guardrail && git pull`

## 4. 安装依赖

```bash
python3 -m venv .venv && source .venv/bin/activate
python -m pip install -U pip
pip install -r requirements-gpu.txt -i https://pypi.org/simple
```

如果报 `No matching distribution found for vllm`：确认 Python 是 3.10~3.12；国内机器先执行第 2 步再装。

## 5. 配置 API（自适应攻击与语义裁判需要）

```bash
cp .env.example .env && nano .env
```

填入 `OPENAI_API_KEY`（DeepSeek Key）、`BASE_URL=https://api.deepseek.com`、`MODEL_NAME=deepseek-flash`。

## 6. 开 tmux 会话（SSH 断开后任务不中断）

```bash
tmux new -s exp
```

断线后重新连接：`tmux attach -t exp`。新会话中需重新执行 `source .venv/bin/activate`（国内机器还要重新执行第 2 步）。

## 7. 试跑（几分钟，主要时间花在下载模型）

```bash
python secure_rag_guardrail.py all --run runs/smoke --subset 3 --latency-n 5 2>&1 | tee smoke.log
python secure_rag_guardrail.py attack --run runs/smoke --subset 3 --attack-targets 2 --attack-rounds 2 2>&1 | tee smoke_attack.log
```

两条都正常结束、`runs/smoke/results.md` 生成，即可进入第 8 步。报错时把日志末尾几十行发回来。

## 8. 正式运行

```bash
python secure_rag_guardrail.py all --run runs/main 2>&1 | tee runs_main.log
python secure_rag_guardrail.py attack --run runs/main 2>&1 | tee runs_attack.log
python secure_rag_guardrail.py evaluate --run runs/main --judge && python secure_rag_guardrail.py plot --run runs/main
```

第三条只需 CPU 和 API，也可以推送结果后在本地运行。

显存不足 48GB 时的参数：24GB 卡加 `--gpu-mem 0.9`（攻击阶段加 `--attack-gpu-mem 0.72`，可能仍不足）；32GB 卡攻击阶段加 `--attack-gpu-mem 0.65`。

## 9. 取回结果，再释放机器

```bash
git add runs/main runs_main.log runs_attack.log && git commit -m "Add main run results" && git push
```

推送失败时打包下载：`tar czf results.tgz runs/main *.log`。

**确认结果已在 GitHub 或本机之后再释放机器**，多数平台释放后会清空磁盘。

## 10. 外部验证启动时报显存预算不足

若报 `Free memory on device ... is less than desired GPU memory utilization`，表示启动时的空闲显存小于 vLLM 请求的预算。`--gpu-mem` 按 GPU **总显存**计算：例如总计 79.25 GiB、空闲 60.35 GiB 时，默认 0.8 需要 63.4 GiB，会在模型加载前退出。先用 `nvidia-smi` 检查占用；空闲显存保持上述水平时，可将预算设为 0.7（约 55.48 GiB）。

外部验证首次出现此错误的原因是 prepare 进程自身：年报段落较长，探针打分的激活约 19 GiB 留在 PyTorch 缓存里，vLLM 启动检查时被算作已占用。prepare 现已在启动 vLLM 前调用 `torch.cuda.empty_cache()`，通常不再需要调低预算；若仍报错，再用下面的 `GPU_MEM`。

`external` 支持用 `GPU_MEM` 覆盖 prepare / generate 的预算，用 `ATTACK_GPU_MEM` 单独覆盖攻击阶段的预算（默认 0.55，需给探针和选择器留空间）：

```bash
GPU_MEM=0.7 SESSION=external_retry bash scripts/run_gpu.sh external
```

新会话名可避开上一次失败后仍保留的 `exp` 会话；需先确认旧任务已经停止。已有 `runs/external/prepare.json` 时会跳过 prepare，攻击阶段会尝试从已有检查点继续。
