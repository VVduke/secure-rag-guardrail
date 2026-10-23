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
#
# 可用环境变量覆盖：WORKDIR（默认数据盘 /root/autodl-tmp，没有则用 $HOME）、RUN（默认 runs/v2）、
#   SRC_RUN（从该目录复用 prepare.json 与 sdrag.json，跳过 prepare 阶段，如 SRC_RUN=runs/v2）
set -eo pipefail

WORKDIR="${WORKDIR:-$([ -d /root/autodl-tmp ] && echo /root/autodl-tmp || echo "$HOME")}"
REPO_URL="https://github.com/VVduke/secure-rag-guardrail.git"
REPO_DIR="$WORKDIR/secure-rag-guardrail"
RUN="${RUN:-runs/v2}"
TAG="$(basename "$RUN")"
SCRIPT_PATH="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/$(basename "${BASH_SOURCE[0]}")"
export HF_HOME="${HF_HOME:-$WORKDIR/hf_cache}"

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
        mkdir -p "$RUN" && cp "$SRC_RUN/prepare.json" "$SRC_RUN/sdrag.json" "$RUN/" && say "已从 $SRC_RUN 复用 prepare 结果"
    fi
    say "主实验 → $RUN"
    if [ -f "$RUN/prepare.json" ]; then
        { for st in generate evaluate plot; do $PY secure_rag_guardrail.py "$st" --run "$RUN" || exit 1; done; } 2>&1 | tee "${TAG}.log"
    else
        $PY secure_rag_guardrail.py all --run "$RUN" 2>&1 | tee "${TAG}.log"
    fi
    say "自适应攻击 → $RUN"
    $PY secure_rag_guardrail.py attack --run "$RUN" 2>&1 | tee "${TAG}_attack.log"
    pack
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
    $PY secure_rag_guardrail.py attack --run "$RUN" 2>&1 | tee "${TAG}_attack.log"
    pack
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
    tmux has-session -t exp 2>/dev/null && die "tmux 会话 exp 已存在（上一次任务仍在或已结束未关闭）。查看：tmux attach -t exp；确认不再需要后关闭：tmux kill-session -t exp"
    tmux new-session -d -s exp "WORKDIR='$WORKDIR' RUN='$RUN' SRC_RUN='${SRC_RUN:-}' HF_HOME='$HF_HOME' bash '$SCRIPT_PATH' $job; exec bash"
    say "已在后台启动。查看实时输出：tmux attach -t exp（按 Ctrl+B 再按 D 退出查看，任务继续运行）"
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
    attack_only) attack_only ;;
    setkey) setkey ;;
    experiment) experiment ;;
    status) status ;;
    pack) pack ;;
    *) sed -n '2,12p' "$0"; exit 1 ;;
esac
