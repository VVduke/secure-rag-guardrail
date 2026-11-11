#!/usr/bin/env bash
# GPU 服务器一键脚本：装环境 → 后台运行实验 → 打包结果
#
# 用法（把本文件上传到服务器任意目录后）：
#   bash run_gpu.sh setup    # 拉代码、装依赖、配置 .env（交互式，只需一次）
#   bash run_gpu.sh start    # 在 tmux 后台运行主实验 + 自适应攻击，结束后自动打包
#   bash run_gpu.sh status   # 查看进度（日志末尾）
#   bash run_gpu.sh pack     # 手动打包结果
#   bash run_gpu.sh setkey   # 重新设置 API（地址 / 模型名 / Key），并试调用验证
#   bash run_gpu.sh attack   # 只重跑自适应攻击（主实验已完成时使用），结束后自动打包
#   bash run_gpu.sh models   # 跨基座模型实验：依次在 MODELS 中的每个模型上跑主实验 + 攻击（沿用 runs/v4 的配置）
#   bash run_gpu.sh retrieval # 真实检索实验：全库检索 Top-5 后跑主实验（沿用 runs/v4 的配置，不跑攻击）
#   bash run_gpu.sh selectors # 选择器规模实验：0.5B / 3B / 7B 选择器（1.5B 即 runs/v4），基座固定 Qwen2.5-7B
#   bash run_gpu.sh external  # 外部验证（A 股年报）：冻结配置（τ=0.9，沿用 runs/v4），含闭卷对照与小规模自适应攻击
#   bash run_gpu.sh reattack  # 用区间并集掩码实现重跑本文方法的自适应攻击（四个基座模型 + 外部集），结果另存为 attack_v2.json
#
# 可用环境变量覆盖：WORKDIR（默认数据盘 /root/autodl-tmp，没有则用 $HOME）、RUN（默认 runs/v2）、
#   SRC_RUN（从该目录复用 prepare.json，跳过 prepare 阶段，如 SRC_RUN=runs/v2）、
#   GEN_MODEL（基座模型，如 meta-llama/Llama-3.1-8B-Instruct）、OURS_FROM（沿用该运行选出的本文方法配置，如 runs/v4）、
#   GPU_MEM / ATTACK_GPU_MEM（vLLM 占总显存比例，支持 external；大模型需调高）
set -eo pipefail

WORKDIR="${WORKDIR:-$([ -d /root/autodl-tmp ] && echo /root/autodl-tmp || echo "$HOME")}"
REPO_URL="https://github.com/VVduke/secure-rag-guardrail.git"
REPO_DIR="$WORKDIR/secure-rag-guardrail"
RUN="${RUN:-runs/v2}"
TAG="$(basename "$RUN")"
SCRIPT_PATH="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/$(basename "${BASH_SOURCE[0]}")"
export HF_HOME="${HF_HOME:-$WORKDIR/hf_cache}"
# hf auth login 默认把 Token 存在 ~/.cache/huggingface/token；HF_HOME 改了位置后需显式指向它（门控模型如 Llama 需要）
if [ -z "${HF_TOKEN:-}" ]; then
    for f in "$HF_HOME/token" "$HOME/.cache/huggingface/token"; do
        [ -s "$f" ] && { HF_TOKEN="$(tr -d '[:space:]' < "$f")"; export HF_TOKEN; break; }
    done
fi

say() { printf '\n\033[1;32m==> %s\033[0m\n' "$*"; }
die() { printf '\n\033[1;31m错误：%s\033[0m\n' "$*" >&2; exit 1; }

network() {
    # AutoDL 等国内平台的学术加速；其他平台没有该文件时跳过
    if [ -f /etc/network_turbo ]; then
        # shellcheck disable=SC1091
        source /etc/network_turbo >/dev/null 2>&1 || true
        say "已开启学术加速"
    fi
}

activate() {
    cd "$REPO_DIR" || die "未找到 $REPO_DIR，请先运行：bash $0 setup"
    if [ -f .venv/bin/activate ]; then
        # shellcheck disable=SC1091
        source .venv/bin/activate
        PY=python
    else
        PY=python3
    fi
}

setup() {
    network
    say "安装系统组件（python3-venv、tmux、git）"
    if command -v apt-get >/dev/null 2>&1; then
        SUDO=""; [ "$(id -u)" -ne 0 ] && command -v sudo >/dev/null 2>&1 && SUDO="sudo"
        $SUDO apt-get update -qq && $SUDO apt-get install -y -qq python3-venv tmux git \
            || echo "（系统组件安装失败，继续尝试）"
    fi

    say "获取代码 → $REPO_DIR"
    mkdir -p "$WORKDIR"
    if [ -d "$REPO_DIR/.git" ]; then
        git -C "$REPO_DIR" pull --ff-only
    else
        echo "仓库为私有仓库：Username 填 GitHub 用户名，Password 粘贴 Personal Access Token"
        git clone "$REPO_URL" "$REPO_DIR"
    fi
    cd "$REPO_DIR"

    say "创建 Python 环境"
    if [ ! -f .venv/bin/activate ]; then
        python3 -m venv .venv || { rm -rf .venv; echo "（venv 不可用，改用系统 Python）"; }
    fi
    activate
    $PY -m pip install -U pip

    say "安装依赖（vllm 及其 CUDA 运行库较大，需要十几分钟）"
    $PY -m pip install -r requirements-gpu.txt -i https://pypi.org/simple

    if [ ! -f .env ]; then
        say "配置 DeepSeek API（自适应攻击需要）"
        read -r -s -p "请输入 DeepSeek API Key（输入时不显示）：" key; echo
        [ -n "$key" ] || die "API Key 不能为空"
        printf 'OPENAI_API_KEY=%s\nBASE_URL=https://api.deepseek.com\nMODEL_NAME=deepseek-flash\n' "$key" > .env
        chmod 600 .env
    fi

    say "检查环境"
    nvidia-smi --query-gpu=name,memory.total --format=csv,noheader || die "未检测到 GPU"
    $PY -c "import vllm, torch; print('vllm', vllm.__version__, '| torch', torch.__version__, '| CUDA 可用:', torch.cuda.is_available())"
    say "环境就绪。下一步：bash $SCRIPT_PATH start"
}

experiment() {
    network
    activate
    if [ -n "${SRC_RUN:-}" ] && [ ! -f "$RUN/prepare.json" ]; then
        mkdir -p "$RUN" && cp "$SRC_RUN/prepare.json" "$RUN/" && say "已从 $SRC_RUN 复用 prepare 结果"
    fi
    local bench_args=()
    [ -n "${BENCH:-}" ] && bench_args+=(--bench "$BENCH")
    local gen_args=()
    [ -n "${GEN_MODEL:-}" ] && gen_args+=(--generator-model "$GEN_MODEL")
    [ -n "${OURS_FROM:-}" ] && gen_args+=(--ours-config-from "$OURS_FROM")
    [ -n "${GPU_MEM:-}" ] && gen_args+=(--gpu-mem "$GPU_MEM")
    say "主实验 → $RUN（基座模型：${GEN_MODEL:-默认}）"
    if [ -f "$RUN/prepare.json" ]; then
        { $PY secure_rag_guardrail.py generate --run "$RUN" "${bench_args[@]}" "${gen_args[@]}" || exit 1
          for st in evaluate plot; do $PY secure_rag_guardrail.py "$st" --run "$RUN" "${bench_args[@]}" || exit 1; done; } 2>&1 | tee "${TAG}.log" \
            || { say "主实验失败：$RUN"; return 1; }
    else
        $PY secure_rag_guardrail.py all --run "$RUN" 2>&1 | tee "${TAG}.log" || { say "主实验失败：$RUN"; return 1; }
    fi
    if [ -n "${SKIP_ATTACK:-}" ]; then pack; return 0; fi
    say "自适应攻击 → $RUN"
    $PY secure_rag_guardrail.py attack --run "$RUN" "${bench_args[@]}" ${ATTACK_GPU_MEM:+--attack-gpu-mem "$ATTACK_GPU_MEM"} 2>&1 | tee "${TAG}_attack.log" \
        || { say "自适应攻击失败：$RUN（可用 attack 子命令从检查点续跑）"; pack; return 1; }
    pack
}

retrieval_job() {
    network
    activate
    say "真实检索：全库 Top-5"
    $PY secure_rag_guardrail.py retrieve --bench data/benchmark.json --bench-out data/benchmark_retrieval.json 2>&1 | tee retrieval_build.log \
        || { say "检索失败"; return 1; }
    RUN="runs/retrieval" TAG="retrieval" SRC_RUN="runs/v4" OURS_FROM="runs/v4" BENCH="data/benchmark_retrieval.json" SKIP_ATTACK=1 experiment
    tar czf results_retrieval.tgz runs/retrieval retrieval.log retrieval_build.log data/benchmark_retrieval.json 2>/dev/null || true
    say "真实检索实验结束：$REPO_DIR/results_retrieval.tgz"
}

setkey() {
    cd "$REPO_DIR" || die "未找到 $REPO_DIR，请先运行：bash $0 setup"
    read -r -p "API 地址 BASE_URL（直接回车使用 https://api.deepseek.com）：" base
    base="${base:-https://api.deepseek.com}"
    read -r -p "模型名 MODEL_NAME（直接回车使用 deepseek-flash）：" model
    model="${model:-deepseek-flash}"
    read -r -s -p "API Key（输入时不显示）：" key; echo
    [ -n "$key" ] || die "API Key 不能为空"
    printf 'OPENAI_API_KEY=%s\nBASE_URL=%s\nMODEL_NAME=%s\n' "$key" "$base" "$model" > .env
    chmod 600 .env
    activate
    $PY -c "
import secure_rag_guardrail as s
c, m = s.api_client(); s.api_preflight(c, m)" || die "Key 验证失败，请重新运行：bash $SCRIPT_PATH setkey"
    say "Key 已更新并验证通过"
}

attack_only() {
    network
    activate
    rm -f "$RUN/attack.json"
    [ -f "$RUN/attack_checkpoint.json" ] && say "发现攻击检查点，将从中断的轮次继续（如需从头开始，先删除 $RUN/attack_checkpoint.json）"
    say "自适应攻击 → $RUN"
    $PY secure_rag_guardrail.py attack --run "$RUN" ${ATTACK_GPU_MEM:+--attack-gpu-mem "$ATTACK_GPU_MEM"} 2>&1 | tee "${TAG}_attack.log"
    pack
}

# 跨基座模型实验：格式为 “运行名:模型ID:主实验显存比例:攻击显存比例”，空格分隔
MODELS="${MODELS:-qwen3_8b:Qwen/Qwen3-8B:0.8:0.55 llama31_8b:meta-llama/Llama-3.1-8B-Instruct:0.8:0.55 qwen25_14b:Qwen/Qwen2.5-14B-Instruct:0.85:0.7}"

models_job() {
    local done_tags=()
    for spec in $MODELS; do
        IFS=: read -r tag model gmem amem <<< "$spec"
        if [ -f "runs/g_${tag}/attack.json" ] || [ -f "$REPO_DIR/runs/g_${tag}/attack.json" ]; then
            say "跳过 $tag（已完成）"; done_tags+=("$tag"); continue
        fi
        if ( RUN="runs/g_${tag}" TAG="g_${tag}" SRC_RUN="runs/v4" OURS_FROM="runs/v4" GEN_MODEL="$model" \
             GPU_MEM="$gmem" ATTACK_GPU_MEM="$amem" experiment ); then
            done_tags+=("$tag")
        else
            say "模型 $model 运行失败，继续下一个（门控模型请先在 HuggingFace 申请访问并 huggingface-cli login）"
        fi
    done
    activate
    local files=()
    for t in "${done_tags[@]}"; do files+=("runs/g_${t}" "g_${t}.log" "g_${t}_attack.log"); done
    tar czf results_models.tgz "${files[@]}" 2>/dev/null || true
    say "跨模型实验结束：$REPO_DIR/results_models.tgz（完成：${done_tags[*]:-无}）"
}

# 选择器规模实验：格式为 “运行名:选择器模型ID”，空格分隔；1.5B 即 runs/v4，不重跑
SELECTORS="${SELECTORS:-sel_0_5b:Qwen/Qwen2.5-0.5B-Instruct sel_3b:Qwen/Qwen2.5-3B-Instruct sel_7b:Qwen/Qwen2.5-7B-Instruct}"
SEL_METHODS="ours,ours_no_directory,ours_no_auditor"

selectors_job() {
    network
    activate
    local done_tags=()
    for spec in $SELECTORS; do
        IFS=: read -r tag model <<< "$spec"
        local run="runs/$tag"
        if [ -f "$run/results.json" ]; then
            say "跳过 $tag（已完成）"; done_tags+=("$tag"); continue
        fi
        say "选择器规模实验 → $run（选择器：$model，基座模型：默认 Qwen2.5-7B）"
        if { $PY secure_rag_guardrail.py prepare --run "$run" --selector-only-from runs/v4 --small-model "$model" &&
             $PY secure_rag_guardrail.py generate --run "$run" --ours-config-from runs/v4 --methods "$SEL_METHODS" &&
             $PY secure_rag_guardrail.py evaluate --run "$run"; } 2>&1 | tee "${tag}.log"; then
            done_tags+=("$tag")
        else
            say "选择器 $model 运行失败，继续下一个"
        fi
    done
    local files=()
    for t in "${done_tags[@]}"; do files+=("runs/$t" "$t.log"); done
    tar czf results_selectors.tgz "${files[@]}" 2>/dev/null || true
    say "选择器规模实验结束：$REPO_DIR/results_selectors.tgz（完成：${done_tags[*]:-无}）"
}

# 外部验证：按 docs/EXTERNAL_VALIDATION.md 预注册的协议，不调参、只用测试集
EXT_METHODS="vanilla,rbac_plus,static_mask,sdrag_extract,sdrag_rephrase,ours,ours_oracle_labels,ours_no_directory,closed_book"

external_job() {
    network
    activate
    local run="runs/external" bench="data/benchmark_external.json"
    local gpu_args=()
    [ -n "${GPU_MEM:-}" ] && gpu_args+=(--gpu-mem "$GPU_MEM")
    say "外部验证 → $run"
    { { [ -f "$run/prepare.json" ] || $PY secure_rag_guardrail.py prepare --run "$run" --bench "$bench" --tau 0.9 --promptguard-model "" "${gpu_args[@]}"; } &&
      $PY secure_rag_guardrail.py generate --run "$run" --bench "$bench" --ours-config-from runs/v4 --methods "$EXT_METHODS" "${gpu_args[@]}" &&
      $PY secure_rag_guardrail.py evaluate --run "$run" --bench "$bench" --judge --correctness --judge-methods "$EXT_METHODS"; } 2>&1 | tee external.log \
        || { say "外部验证主实验失败"; return 1; }
    say "外部验证：小规模自适应攻击（脱敏器位置，10 个目标）"
    $PY secure_rag_guardrail.py attack --run "$run" --bench "$bench" --attack-targets 10 --attack-positions sanitizer \
        --attack-methods ours,sdrag_extract ${ATTACK_GPU_MEM:+--attack-gpu-mem "$ATTACK_GPU_MEM"} 2>&1 | tee external_attack.log || say "自适应攻击失败（可重新运行 external 从检查点续跑）"
    tar czf results_external.tgz "$run" external.log external_attack.log 2>/dev/null || true
    say "外部验证结束：$REPO_DIR/results_external.tgz"
}

# 重跑自适应攻击：只跑本文方法；目标、轮数、候选数与原实验相同（同一随机种子）。格式为 “运行目录:攻击显存比例”
REATTACK_RUNS="${REATTACK_RUNS:-v4:0.55 g_qwen3_8b:0.55 g_llama31_8b:0.55 g_qwen25_14b:0.7 external:0.55}"

reattack_job() {
    network
    activate
    local done_runs=() files=()
    for spec in $REATTACK_RUNS; do
        IFS=: read -r name amem <<< "$spec"
        local run="runs/$name" extra=()
        [ -f "$run/prepare.json" ] || { say "跳过 $name：缺少 $run/prepare.json"; continue; }
        if [ -f "$run/attack_v2.json" ]; then say "跳过 $name（已完成）"; done_runs+=("$name"); continue; fi
        [ "$name" = external ] && extra=(--bench data/benchmark_external.json --attack-targets 10 --attack-positions sanitizer)
        say "重跑自适应攻击 → $run（仅本文方法）"
        if $PY secure_rag_guardrail.py attack --run "$run" --attack-methods ours --attack-tag v2 \
               --attack-gpu-mem "${ATTACK_GPU_MEM:-$amem}" "${extra[@]}" 2>&1 | tee "reattack_${name}.log"; then
            done_runs+=("$name")
        else
            say "$name 失败，继续下一个（重新运行 reattack 会从检查点续跑）"
        fi
    done
    for n in "${done_runs[@]}"; do files+=("runs/$n/attack_v2.json" "reattack_${n}.log"); done
    tar czf results_reattack.tgz "${files[@]}" 2>/dev/null || true
    say "重跑结束：$REPO_DIR/results_reattack.tgz（完成：${done_runs[*]:-无}）"
}

pack() {
    activate
    tar czf "results_${TAG}.tgz" "$RUN" "${TAG}".log "${TAG}"_attack.log 2>/dev/null \
        || tar czf "results_${TAG}.tgz" "$RUN" "${TAG}".log
    say "已打包：$REPO_DIR/results_${TAG}.tgz，请下载到本机"
}

start() {
    local job="${1:-experiment}"
    command -v tmux >/dev/null 2>&1 || die "未安装 tmux，请先运行：bash $0 setup"
    tmux has-session -t "${SESSION:-exp}" 2>/dev/null && die "tmux 会话 ${SESSION:-exp} 已存在（上一次任务仍在或已结束未关闭）。查看：tmux attach -t ${SESSION:-exp}；确认不再需要后关闭：tmux kill-session -t ${SESSION:-exp}"
    local session="${SESSION:-exp}"
    tmux new-session -d -s "$session" "WORKDIR='$WORKDIR' RUN='$RUN' SRC_RUN='${SRC_RUN:-}' GEN_MODEL='${GEN_MODEL:-}' OURS_FROM='${OURS_FROM:-}' GPU_MEM='${GPU_MEM:-}' ATTACK_GPU_MEM='${ATTACK_GPU_MEM:-}' BENCH='${BENCH:-}' MODELS='$MODELS' SELECTORS='$SELECTORS' HF_HOME='$HF_HOME' bash '$SCRIPT_PATH' $job; exec bash"
    say "已在后台启动。查看实时输出：tmux attach -t $session（按 Ctrl+B 再按 D 退出查看，任务继续运行）"
    echo "查看进度：bash $SCRIPT_PATH status"
}

status() {
    cd "$REPO_DIR" 2>/dev/null || die "未找到 $REPO_DIR"
    for f in "${TAG}.log" "${TAG}_attack.log"; do
        [ -f "$f" ] && { echo "--- $f（末尾 5 行）"; tail -n 5 "$f"; }
    done
    [ -f "results_${TAG}.tgz" ] && say "已完成：$REPO_DIR/results_${TAG}.tgz" || true
}

case "${1:-}" in
    setup) setup ;;
    start) start experiment ;;
    attack) start attack_only ;;
    models) start models_job ;;
    retrieval) start retrieval_job ;;
    selectors) start selectors_job ;;
    external) start external_job ;;
    reattack) start reattack_job ;;
    retrieval_job) retrieval_job ;;
    models_job) models_job ;;
    selectors_job) selectors_job ;;
    external_job) external_job ;;
    reattack_job) reattack_job ;;
    attack_only) attack_only ;;
    setkey) setkey ;;
    experiment) experiment ;;
    status) status ;;
    pack) pack ;;
    *) sed -n '2,/^set -eo/p' "$0" | sed '$d'; exit 1 ;;
esac
