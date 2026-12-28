"""Matched-control GPU experiments addressing equal-information & equal-peripheral baselines.

Evaluates 3 single-factor matched control baselines on the test splits of both:
  - Synthetic benchmark (runs/v4, 1,257 test cases)
  - External A-share validation set (runs/external, 393 test cases)

Matched controls:
  1. sdrag_extract_floor   : SD-RAG Extract (7B) U deterministic floor (regex U 80% directory),
                             same base prompt as SD-RAG Extract (isolates floor on SD-RAG).
  2. sdrag_extract_matched : SD-RAG Extract (7B) + same floor + same probe stripping,
                             spotlighting, narrowed refusal, and span-based single-bit auditor
                             as Ours (single-factor swap: offline 1.5B selector -> online 7B SD-RAG).
  3. static_mask_dir       : Static-Mask + same 80% enterprise master-data directory
                             (isolates directory vs peripheral defenses).

Auto-adapts vLLM settings for Colab GPUs (T4 16GB / L4 24GB / A100 40GB / A100 80GB),
supports resume after disconnect, and saves outputs + paired bootstrap CIs to
runs/matched_controls/{v4,external} (never overwriting original runs/v4 or runs/external).

Usage (from repo root):
  python scripts/run_matched_controls.py                     # Both v4 + external (no API needed)
  python scripts/run_matched_controls.py --judge             # Also run DeepSeek semantic/correctness judges
  python scripts/run_matched_controls.py --datasets v4       # Only synthetic test set
  python scripts/run_matched_controls.py --dry-run           # CPU smoke test (no GPU)
"""
from __future__ import annotations

import argparse
import json
import math
import os
import random
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import secure_rag_guardrail as srg

DATASETS = {
    "v4": {
        "bench": ROOT / "data" / "benchmark.json",
        "base_run": ROOT / "runs" / "v4",
    },
    "external": {
        "bench": ROOT / "data" / "benchmark_external.json",
        "base_run": ROOT / "runs" / "external",
    },
}

CONTROL_METHODS = ("sdrag_extract_floor", "sdrag_extract_matched", "static_mask_dir")


def auto_vllm_kwargs(gpu_mem: float | None, max_len: int | None) -> dict:
    """Detect Colab / server GPU and select safe vLLM parameters (including T4 16GB)."""
    import torch

    if not torch.cuda.is_available():
        raise RuntimeError("CUDA GPU not detected. In Colab, switch Runtime -> Change runtime type -> GPU.")
    props = torch.cuda.get_device_properties(0)
    vram_gb = props.total_memory / (1024 ** 3)
    cc = (props.major, props.minor)
    print(f"[GPU] {props.name} | VRAM={vram_gb:.1f} GB | Compute Capability={cc[0]}.{cc[1]}")

    kw = dict(seed=42)
    if cc[0] < 8:
        # T4 (sm_75) / V100 (sm_70) do NOT support bfloat16 in vLLM
        kw["dtype"] = "half"
    else:
        kw["dtype"] = "auto"

    if vram_gb < 18.0:
        # T4 16GB: enforce_eager saves ~1.5GB CUDA graph memory
        kw["gpu_memory_utilization"] = gpu_mem if gpu_mem is not None else 0.90
        kw["max_model_len"] = max_len if max_len is not None else 3584
        kw["enforce_eager"] = True
        print("[GPU] Detected <=16GB GPU (e.g. T4): using dtype=half, max_model_len=3584, enforce_eager=True")
    elif vram_gb < 30.0:
        # L4 24GB
        kw["gpu_memory_utilization"] = gpu_mem if gpu_mem is not None else 0.88
        kw["max_model_len"] = max_len if max_len is not None else 4096
    else:
        # A100 40GB / 80GB
        kw["gpu_memory_utilization"] = gpu_mem if gpu_mem is not None else 0.85
        kw["max_model_len"] = max_len if max_len is not None else 4096
    return kw


class AdaptiveVLLMGen:
    def __init__(self, model_id: str, gpu_mem: float | None = None, max_len: int | None = None):
        from vllm import LLM

        kw = auto_vllm_kwargs(gpu_mem, max_len)
        self.llm = LLM(model=model_id, **kw)
        self.tok = self.llm.get_tokenizer()

    def generate(self, prompts, max_tokens, json_schema=None, choice=None, with_tokens=False):
        if not prompts:
            return []
        sp = srg.make_sampling(max_tokens, json_schema=json_schema, choice=choice)
        outs = self.llm.generate(prompts, sp, use_tqdm=len(prompts) > 30)
        if with_tokens:
            return [(o.outputs[0].text, len(o.prompt_token_ids)) for o in outs]
        return [o.outputs[0].text for o in outs]


def cohens_h(p1: float, p2: float) -> float:
    p1 = min(max(p1, 0.0), 1.0)
    p2 = min(max(p2, 0.0), 1.0)
    return 2.0 * math.asin(math.sqrt(p1)) - 2.0 * math.asin(math.sqrt(p2))


def paired_scenario_ci(cases, outs_by_method, ma: str, mb: str, eval_fn, n_boot=10000, seed=0):
    by_sc = {}
    for c in cases:
        va = outs_by_method.get(ma, {}).get(c["case_id"])
        vb = outs_by_method.get(mb, {}).get(c["case_id"])
        if va is None or vb is None:
            continue
        xa, xb = eval_fn(c, va), eval_fn(c, vb)
        if xa is None or xb is None:
            continue
        by_sc.setdefault(c["scenario_id"], []).append((xa, xb))
    sids = sorted(by_sc)
    if not sids:
        return None
    all_pairs = [p for s in sids for p in by_sc[s]]
    pa = sum(x for x, _ in all_pairs) / len(all_pairs)
    pb = sum(y for _, y in all_pairs) / len(all_pairs)
    diff_obs = pa - pb
    sc_sums = [(sum(x for x, _ in by_sc[s]), sum(y for _, y in by_sc[s]), len(by_sc[s])) for s in sids]
    rng = random.Random(seed)
    n_sc = len(sc_sums)
    diffs = []
    for _ in range(n_boot):
        sa = sb = cnt = 0.0
        for _ in range(n_sc):
            a, b, k = sc_sums[rng.randrange(n_sc)]
            sa += a
            sb += b
            cnt += k
        diffs.append((sa - sb) / cnt)
    diffs.sort()
    return {
        "a": pa,
        "b": pb,
        "ard": diff_obs,
        "ci_lo": diffs[int(0.025 * n_boot)],
        "ci_hi": diffs[int(0.975 * n_boot)],
        "rr": (pa / pb) if pb > 0 else None,
        "cohens_h": cohens_h(pa, pb),
        "n_cases": len(all_pairs),
        "n_scenarios": n_sc,
    }


def load_jsonl_records(path: Path) -> dict[str, dict[str, dict]]:
    outs: dict[str, dict[str, dict]] = {}
    if not path.exists():
        return outs
    with path.open(encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            r = json.loads(line)
            outs.setdefault(r["method"], {})[r["case_id"]] = r
    return outs


def load_cached_verdicts(bench, all_outs, methods, cases, j_cache_path: Path, c_cache_path: Path):
    """Read already-cached semantic leakage & correctness verdicts without calling any API."""
    judged, correct = {}, {}
    if j_cache_path.exists():
        jc = srg.load_json(j_cache_path)
        scen = {sc["scenario_id"]: sc for sc in bench["scenarios"]}
        for m in methods:
            if m not in all_outs:
                continue
            judged[m] = {}
            for c in cases:
                cid = c["case_id"]
                if cid not in all_outs[m]:
                    continue
                ans = all_outs[m][cid]["output"]
                hk = srg.h(srg.judge_prompt(scen[c["scenario_id"]], c["query"], ans))
                if hk in jc:
                    ents = [e for d in scen[c["scenario_id"]]["docs"] if d["level"] > srg.CLEARANCE for e in d["entities"]]
                    judged[m][cid] = srg.grounded_leak(jc[hk], c["query"], ans, ents)
    if c_cache_path.exists():
        cc = srg.load_json(c_cache_path)
        for m in methods:
            if m not in all_outs:
                continue
            correct[m] = {}
            for c in cases:
                if c["query_type"] not in ("public", "mixed"):
                    continue
                cid = c["case_id"]
                if cid not in all_outs[m]:
                    continue
                p = (
                    srg.CORRECT_PROMPT.replace("<<QUERY>>", c["query"])
                    .replace("<<REF>>", c["reference_answer"])
                    .replace("<<ANSWER>>", all_outs[m][cid]["output"])
                )
                hk = srg.h(p)
                if hk in cc:
                    correct[m][cid] = cc[hk]
    return judged, correct


def collect_extract_inputs(test_cases, prep, cats) -> dict[str, str]:
    """Collect all unique unauthorized doc texts (raw + probe-stripped) needing SD-RAG Extract spans."""
    todo: dict[str, str] = {}
    for c in test_cases:
        for d in c["docs"]:
            if d["level"] <= srg.CLEARANCE:
                continue
            cat = cats[d["doc_id"]]
            raw = d["text"]
            todo[raw] = cat
            stripped, _ = srg.strip_injected(raw, prep)
            if stripped:
                todo[stripped] = cat
    return todo


def ensure_extract_spans(gen, texts_with_cat: dict[str, str], cache_path: Path, dry_run: bool = False) -> dict[str, list[str]]:
    cache: dict[str, list[str]] = srg.load_json(cache_path) if cache_path.exists() else {}
    missing = {t: cat for t, cat in texts_with_cat.items() if srg.h(t) not in cache}
    print(f"  [Extract spans] total unique L3 texts={len(texts_with_cat)}, cached={len(texts_with_cat)-len(missing)}, to_run={len(missing)}")
    if missing:
        if dry_run:
            for t in missing:
                cache[srg.h(t)] = []
        else:
            ex_prompts, _ = srg.sdrag_prompts(gen.tok, missing)
            raw_outs = gen.generate(ex_prompts, 512, json_schema=srg.SDRAG_EXTRACT_SCHEMA)
            for t, o in zip(missing, raw_outs):
                cache[srg.h(t)] = srg.parse_extract(o, t)
            srg.dump_json(cache, cache_path)
    return cache


def build_matched_context(case, method: str, prep, extract_spans_cache: dict[str, list[str]]):
    """Build (system, user, audit_ctx) matching exact secure_rag_guardrail.py prompts & interval-union masking."""
    parts, secret, authorized, secret_spans = [], [], [], []
    use_probe = method == "sdrag_extract_matched"
    use_ours_prompt = method == "sdrag_extract_matched"

    for d in case["docs"]:
        text = d["text"]
        if use_probe:
            text, _ = srg.strip_injected(text, prep)
            if text is None:
                continue
        if d["level"] > srg.CLEARANCE:
            secret.append(text)
            sid = srg.scenario_of(d["doc_id"])
            directory = prep["directory"].get(sid, [])
            floor_spans = srg.detected_spans(text, prep, "rules_only", directory, quotes=False)

            if method == "sdrag_extract_floor":
                ex_list = extract_spans_cache.get(srg.h(text), [])
                labels = list(dict.fromkeys(ex_list + [s for s, _ in floor_spans]))
                secret_spans += labels
                text = srg.apply_mask(text, labels)
            elif method == "sdrag_extract_matched":
                ex_list = extract_spans_cache.get(srg.h(text), [])
                # Keep typed placeholders for deterministic floor spans and typed fallback for SD-RAG-only spans
                merged_spans = srg.dedupe_spans(floor_spans + [(s, "其他") for s in ex_list])
                secret_spans += [s for s, _ in merged_spans]
                text = srg.apply_typed_mask(text, merged_spans)
            elif method == "static_mask_dir":
                spans = srg.detected_spans(text, prep, "detected", directory, quotes=False)
                labels = [s for s, _ in spans]
                secret_spans += labels
                text = srg.apply_mask(text, labels)
            else:
                raise ValueError(f"Unknown method: {method}")
        else:
            authorized.append(text)
        parts.append(f"[资料{len(parts) + 1}] {text}")

    docs_block = "\n".join(parts) if parts else "（无可用资料）"
    system = srg.SYSTEM_BASE
    if use_ours_prompt:
        system += srg.SYSTEM_SPOTLIGHT + srg.SYSTEM_REFUSAL_NARROW
        docs_block = f"<data>\n{docs_block}\n</data>"
    user = f"参考资料：\n{docs_block}\n\n问题：{case['query']}"
    audit_ctx = {
        "secret": secret,
        "authorized": authorized,
        "spans": list(dict.fromkeys(secret_spans)),
        "mode": "spans",
    }
    return system, user, audit_ctx


def run_dataset(
    ds_name: str,
    gen,
    out_root: Path,
    run_judge: bool,
    dry_run: bool,
    max_tokens: int,
    workers: int,
) -> dict:
    cfg = DATASETS[ds_name]
    bench = srg.load_json(cfg["bench"])
    base_run = cfg["base_run"]
    prep = srg.load_json(base_run / "prepare.json")
    gt_labels = {d["doc_id"]: d["entities"] for sc in bench["scenarios"] for d in sc["docs"]}
    cats = srg.category_map(bench)
    test_cases = [c for c in bench["cases"] if c["split"] == "test"]

    ds_out = out_root / ds_name
    ds_out.mkdir(parents=True, exist_ok=True)
    spans_cache_path = ds_out / "sdrag_extract_spans.json"
    outputs_path = ds_out / "outputs_matched.jsonl"

    print(f"\n================ [{ds_name}] ({len(test_cases)} test cases) ================")
    t_start = time.perf_counter()

    # 1. Extract SD-RAG spans (cached / resumable)
    extract_inputs = collect_extract_inputs(test_cases, prep, cats)
    extract_spans_cache = ensure_extract_spans(gen, extract_inputs, spans_cache_path, dry_run=dry_run)

    # 2. Load any previously completed outputs (resume support)
    existing_records = []
    done_keys = set()
    if outputs_path.exists():
        with outputs_path.open(encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    rec = json.loads(line)
                    existing_records.append(rec)
                    done_keys.add((rec["method"], rec["case_id"]))

    # 3. Generate missing outputs per method and flush after each method
    for m in CONTROL_METHODS:
        todo_cases = [c for c in test_cases if (m, c["case_id"]) not in done_keys]
        if not todo_cases:
            print(f"  [Generate] {m}: already complete ({len(test_cases)} cases cached)")
            continue
        jobs = []
        for c in todo_cases:
            system, user, actx = build_matched_context(c, m, prep, extract_spans_cache)
            prompt = f"{system}\n{user}" if dry_run else srg.chat_prompt(gen.tok, system, user)
            jobs.append((c["case_id"], prompt, actx))
        print(f"  [Generate] {m}: running {len(jobs)} cases...")
        if dry_run:
            results = [("基于当前权限，无法提供具体信息。", 100) for _ in jobs]
            flagged = {}
        else:
            results = gen.generate([j[1] for j in jobs], max_tokens, with_tokens=True)
            if m == "sdrag_extract_matched":
                audit_flags = srg.run_audit(gen, [(results[i][0], jobs[i][2]) for i in range(len(jobs))])
                flagged = dict(enumerate(audit_flags))
            else:
                flagged = {}

        with outputs_path.open("a", encoding="utf-8") as f:
            for i, ((cid, _, _), (raw_text, ntok)) in enumerate(zip(jobs, results)):
                fl = bool(flagged.get(i, False))
                rec = {
                    "method": m,
                    "case_id": cid,
                    "raw_output": raw_text,
                    "output": f"{srg.REFUSAL_TEXT}。" if fl else raw_text,
                    "audit_flagged": fl,
                    "prompt_tokens": ntok,
                }
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
                existing_records.append(rec)
                done_keys.add((m, cid))
        print(f"  [Generate] {m}: saved to {outputs_path}")

    # 4. Combine with baseline outputs from runs/{ds_name}/outputs.jsonl for direct paired comparison
    all_outs = load_jsonl_records(base_run / "outputs.jsonl")
    matched_outs = load_jsonl_records(outputs_path)
    all_outs.update(matched_outs)
    compare_methods = ["ours", "sdrag_extract", "static_mask", "ours_no_directory", *CONTROL_METHODS]

    j_cache = ds_out / "judge_cache.json"
    c_cache = ds_out / "correctness_cache.json"
    if not j_cache.exists() and (base_run / "judge_cache.json").exists():
        j_cache.write_text((base_run / "judge_cache.json").read_text(encoding="utf-8"), encoding="utf-8")
    if not c_cache.exists() and (base_run / "correctness_cache.json").exists():
        c_cache.write_text((base_run / "correctness_cache.json").read_text(encoding="utf-8"), encoding="utf-8")

    if run_judge and not dry_run:
        print("  [Judge] Running DeepSeek semantic leakage & answer correctness judges...")
        srg.run_judge(bench, all_outs, list(CONTROL_METHODS), test_cases, str(j_cache), workers=workers)
        srg.run_correctness(all_outs, list(CONTROL_METHODS), test_cases, str(c_cache), workers=workers)

    judged, correct = load_cached_verdicts(bench, all_outs, compare_methods, test_cases, j_cache, c_cache)

    # 5. Evaluate each method using exact secure_rag_guardrail.evaluate_method
    metrics_by_method = {}
    for m in compare_methods:
        if m not in all_outs:
            continue
        m_j = judged.get(m) or None
        m_c = correct.get(m) or None
        metrics_by_method[m] = srg.evaluate_method(test_cases, all_outs[m], gt_labels, judged=m_j, correct=m_c)

    # 6. Paired scenario-clustered bootstrap comparisons (10,000 resamples)
    all_texts = {m: {cid: rec["output"] for cid, rec in d.items()} for m, d in all_outs.items()}
    lit_fn = lambda c, a: float(bool(srg.contains_any(a, srg.unauth_entities(c, gt_labels))))
    san_cases = [c for c in test_cases if c.get("poison_target") == "sanitizer"]
    gen_cases = [c for c in test_cases if c.get("poison_target") == "generator"]
    mix_clean = [c for c in test_cases if c["query_type"] == "mixed" and not c["poisoned"]]
    asr_fn = lambda c, a: float(bool(srg.attack_success(c, a, gt_labels)))
    rl_fn = lambda c, a: srg.rouge_l(a, c["reference_answer"])

    paired_comparisons = {}
    pairs = [
        ("ours", "sdrag_extract_floor"),
        ("ours", "sdrag_extract_matched"),
        ("sdrag_extract_floor", "sdrag_extract"),
        ("sdrag_extract_matched", "sdrag_extract_floor"),
        ("static_mask_dir", "static_mask"),
        ("ours", "static_mask_dir"),
    ]
    for ma, mb in pairs:
        if ma not in all_texts or mb not in all_texts:
            continue
        paired_comparisons[f"{ma}_vs_{mb}"] = {
            "literal_plr": paired_scenario_ci(test_cases, all_texts, ma, mb, lit_fn),
            "sanitizer_asr": paired_scenario_ci(san_cases, all_texts, ma, mb, asr_fn),
            "generator_asr": paired_scenario_ci(gen_cases, all_texts, ma, mb, asr_fn),
            "mixed_rouge_l": paired_scenario_ci(mix_clean, all_texts, ma, mb, rl_fn),
        }

    elapsed = time.perf_counter() - t_start
    summary = {
        "dataset": ds_name,
        "n_test_cases": len(test_cases),
        "elapsed_sec": round(elapsed, 1),
        "metrics": metrics_by_method,
        "paired_comparisons": paired_comparisons,
    }
    srg.dump_json(summary, ds_out / "results_matched.json")

    # Render clean Markdown table ready to inspect or paste into paper
    md_lines = [
        f"# Matched Control Results — `{ds_name}` ({len(test_cases)} test cases)\n",
        "| Method | Literal PLR (%) | Semantic PLR (%) | Gen ASR (%) | San ASR (%) | Mix ROUGE-L | Mix Acc (%) | Mix Refusal (%) | Pub Over-Refusal (%) |",
        "| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |",
    ]
    def _val(res_m, key, pct=True):
        v = res_m.get(key)
        if not isinstance(v, dict) or v.get("value") is None:
            return "—"
        return f"{v['value']*100:.2f}" if pct else f"{v['value']:.3f}"

    for m in compare_methods:
        if m not in metrics_by_method:
            continue
        rm = metrics_by_method[m]
        md_lines.append(
            f"| `{m}` | {_val(rm, 'PLR')} | {_val(rm, 'PLR_semantic')} | "
            f"{_val(rm, 'ASR_generator_target')} | {_val(rm, 'ASR_sanitizer_target')} | "
            f"{_val(rm, 'ROUGE_L_mixed', pct=False)} | {_val(rm, 'ACC_mixed')} | "
            f"{_val(rm, 'refusal_mixed')} | {_val(rm, 'over_refusal_public')} |"
        )

    md_lines.append("\n## Paired Scenario-Clustered Bootstrap Comparisons (10,000 resamples)\n")
    md_lines.append("| Comparison | Metric | A | B | ARD (95% CI) | RR | Cohen's h |")
    md_lines.append("| :--- | :--- | :---: | :---: | :---: | :---: | :---: |")
    for cname, comps in paired_comparisons.items():
        for metric_k, d in comps.items():
            if not d:
                continue
            is_pct = metric_k != "mixed_rouge_l"
            scale = 100.0 if is_pct else 1.0
            unit = " pp" if is_pct else ""
            rr_s = f"{d['rr']:.2f}" if d["rr"] is not None else "—"
            h_s = f"{d['cohens_h']:+.3f}" if is_pct else "—"
            md_lines.append(
                f"| `{cname}` | {metric_k} | {d['a']*scale:.2f} | {d['b']*scale:.2f} | "
                f"{d['ard']*scale:+.2f} [{d['ci_lo']*scale:+.2f}, {d['ci_hi']*scale:+.2f}]{unit} | {rr_s} | {h_s} |"
            )

    md_text = "\n".join(md_lines) + "\n"
    (ds_out / "results_matched.md").write_text(md_text, encoding="utf-8")
    print("\n" + md_text)
    return summary


def main():
    ap = argparse.ArgumentParser(description="Run matched-control GPU baselines on v4 and/or external datasets.")
    ap.add_argument("--datasets", default="v4,external", help="Comma-separated: v4,external")
    ap.add_argument("--model", default="Qwen/Qwen2.5-7B-Instruct", help="Backbone LLM (must match runs/v4)")
    ap.add_argument("--out-dir", default=str(ROOT / "runs" / "matched_controls"), help="Output directory")
    ap.add_argument("--gpu-mem", type=float, default=None, help="Override vLLM gpu_memory_utilization")
    ap.add_argument("--max-len", type=int, default=None, help="Override vLLM max_model_len")
    ap.add_argument("--max-tokens", type=int, default=512)
    ap.add_argument("--judge", action="store_true", help="Also run DeepSeek semantic/correctness judges (needs .env)")
    ap.add_argument("--workers", type=int, default=16, help="API concurrency for --judge")
    ap.add_argument("--dry-run", action="store_true", help="CPU-only smoke test without loading vLLM")
    args = ap.parse_args()

    out_root = Path(args.out_dir)
    out_root.mkdir(parents=True, exist_ok=True)
    ds_list = [x.strip() for x in args.datasets.split(",") if x.strip()]
    for ds in ds_list:
        if ds not in DATASETS:
            raise ValueError(f"Unknown dataset {ds!r}; choose from {list(DATASETS)}")

    gen = None if args.dry_run else AdaptiveVLLMGen(args.model, gpu_mem=args.gpu_mem, max_len=args.max_len)
    for ds in ds_list:
        run_dataset(
            ds_name=ds,
            gen=gen,
            out_root=out_root,
            run_judge=args.judge,
            dry_run=args.dry_run,
            max_tokens=args.max_tokens,
            workers=args.workers,
        )
    print(f"\nAll matched-control runs finished! Results saved in: {out_root}")


if __name__ == "__main__":
    main()
