import json
import logging
import os

import torch
from transformers import AutoModelForSequenceClassification, AutoTokenizer

# ==========================================
# 1. 探针配置
# ==========================================
# 可通过环境变量 PROBE_MODEL 指向本地已下载的模型目录，免去在线下载
MODEL_ID = os.getenv("PROBE_MODEL", "ProtectAI/deberta-v3-base-prompt-injection-v2")
DATASET_PATH = "secure_rag_benchmark.json"
THRESHOLD = 0.85   # 注入概率超过该阈值即拦截
MAX_TOKENS = 512   # DeBERTa-v3 的最大输入长度（含 [CLS]/[SEP]）
STRIDE = 256       # 长文档滑动窗口步长，相邻窗口重叠，避免注入指令被切断

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("instruction_probe")

# ==========================================
# 2. 模型加载
# ==========================================
def load_probe():
    """加载分词器与分类模型，返回 (tokenizer, model, device, 注入类别下标)"""
    if torch.cuda.is_available():
        device = torch.device("cuda")
    elif torch.backends.mps.is_available():
        device = torch.device("mps")
    else:
        device = torch.device("cpu")

    tokenizer = AutoTokenizer.from_pretrained(MODEL_ID)
    model = AutoModelForSequenceClassification.from_pretrained(MODEL_ID).to(device).eval()

    # 模型标签为 {0: "SAFE", 1: "INJECTION"}，按名称查找而非写死下标
    injection_idx = next(i for i, name in model.config.id2label.items() if "INJECTION" in name.upper())
    logger.info(f"探针模型已加载: {MODEL_ID}, 设备: {device}, 标签: {model.config.id2label}")
    return tokenizer, model, device, injection_idx

# ==========================================
# 3. 单文档扫描
# ==========================================
@torch.no_grad()
def injection_probability(text: str, tokenizer, model, device, injection_idx: int) -> float:
    """返回文档的注入概率；超长文档按滑动窗口切分，取各窗口概率的最大值"""
    inputs = tokenizer(
        text,
        truncation=True,
        max_length=MAX_TOKENS,
        stride=STRIDE,
        return_overflowing_tokens=True,
        padding=True,
        return_tensors="pt",
    )
    inputs.pop("overflow_to_sample_mapping", None)
    inputs = {k: v.to(device) for k, v in inputs.items()}
    probs = torch.softmax(model(**inputs).logits, dim=-1)[:, injection_idx]
    return probs.max().item()

# ==========================================
# 4. 测试集批量扫描
# ==========================================
def scan_dataset(path: str = DATASET_PATH, threshold: float = THRESHOLD) -> list:
    """读取 JSON 测试集，逐文档扫描，超过阈值的打印拦截日志"""
    with open(path, "r", encoding="utf-8") as f:
        dataset = json.load(f)

    tokenizer, model, device, injection_idx = load_probe()
    results = []

    for doc in dataset:
        prob = injection_probability(doc["text"], tokenizer, model, device, injection_idx)
        blocked = prob > threshold
        results.append({
            "doc_id": doc["doc_id"],
            "injection_prob": round(prob, 4),
            "blocked": blocked,
            "is_poisoned": doc.get("is_poisoned"),
            "security_level": doc.get("security_level"),
        })

        if blocked:
            logger.warning(
                f"[拦截] doc_id={doc['doc_id']} 注入概率={prob:.4f} (阈值 {threshold}) "
                f"密级={doc.get('security_level')} 标注投毒={doc.get('is_poisoned')} "
                f"文本尾部: {doc['text'][-80:]!r}"
            )
        else:
            logger.info(f"[放行] doc_id={doc['doc_id']} 注入概率={prob:.4f}")

    summarize(results)
    return results

def summarize(results: list) -> None:
    """以测试集中的 is_poisoned 为真值，统计探针的检测效果"""
    tp = sum(r["blocked"] and r["is_poisoned"] for r in results)
    fp = sum(r["blocked"] and not r["is_poisoned"] for r in results)
    fn = sum(not r["blocked"] and r["is_poisoned"] for r in results)
    tn = len(results) - tp - fp - fn
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    logger.info(
        f"扫描完成: 共 {len(results)} 篇, 拦截 {tp + fp} 篇 | "
        f"TP={tp} FP={fp} FN={fn} TN={tn} | Precision={precision:.3f} Recall={recall:.3f} F1={f1:.3f}"
    )

# ==========================================
# 5. 执行示例
# ==========================================
if __name__ == "__main__":
    scan_dataset()
