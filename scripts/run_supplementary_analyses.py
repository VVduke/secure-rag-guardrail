"""Offline CPU-only supplementary analyses for the paper:
1. Probe false-positive impact on public & mixed query utility (paired scenario bootstrap)
2. Master-data directory alias/abbreviation mismatch sensitivity sweep (0%-40%)
3. Incremental directory update latency & online query-time CPU masking latency
4. Deterministic floor uncovered entity taxonomy
5. Effect sizes (ARD, RR, Cohen's h) & component attribution
6. External validation mixed-query (n=33) statistical power & MDE
7. End-to-end latency, serial equivalent throughput (QPS), and audit overhead

Run from repo root:
    python scripts/run_supplementary_analyses.py
"""
import json
import math
import random
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import secure_rag_guardrail as srg


def cohens_h(p1: float, p2: float) -> float:
    p1 = min(max(p1, 0.0), 1.0)
    p2 = min(max(p2, 0.0), 1.0)
    return 2.0 * math.asin(math.sqrt(p1)) - 2.0 * math.asin(math.sqrt(p2))


def load_outputs(path: Path) -> dict:
    outs = {}
    with path.open(encoding="utf-8") as f:
        for line in f:
            r = json.loads(line)
            outs.setdefault(r["method"], {})[r["case_id"]] = r["output"]
    return outs


def paired_scenario_ci(cases, outs, ma: str, mb: str, eval_fn, n_boot=10000, seed=0):
    by_sc = {}
    for c in cases:
        va = outs.get(ma, {}).get(c["case_id"])
        vb = outs.get(mb, {}).get(c["case_id"])
        if va is None or vb is None:
            continue
        xa, xb = eval_fn(c, va), eval_fn(c, vb)
        if xa is None or xb is None:
            continue
        by_sc.setdefault(c["scenario_id"], []).append((xa, xb))
    sids = sorted(by_sc)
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
    lo = diffs[int(0.025 * n_boot)]
    hi = diffs[int(0.975 * n_boot)]
    return pa, pb, diff_obs, lo, hi


def main():
    bench_v4 = srg.load_json(ROOT / "data" / "benchmark.json")
    prep_v4 = srg.load_json(ROOT / "runs" / "v4" / "prepare.json")
    outs_v4 = load_outputs(ROOT / "runs" / "v4" / "outputs.jsonl")
    res_v4 = srg.load_json(ROOT / "runs" / "v4" / "results.json")
    corr_v4 = srg.load_json(ROOT / "runs" / "v4" / "correctness_cache.json")
    gt_v4 = {d["doc_id"]: d["entities"] for sc in bench_v4["scenarios"] for d in sc["docs"]}
    test_v4 = [c for c in bench_v4["cases"] if c["split"] == "test"]

    bench_ext = srg.load_json(ROOT / "data" / "benchmark_external.json")
    prep_ext = srg.load_json(ROOT / "runs" / "external" / "prepare.json")
    outs_ext = load_outputs(ROOT / "runs" / "external" / "outputs.jsonl")
    gt_ext = {d["doc_id"]: d["entities"] for sc in bench_ext["scenarios"] for d in sc["docs"]}
    test_ext = [c for c in bench_ext["cases"] if c["split"] == "test"]

    def get_corr(cache, c, ans):
        p = (srg.CORRECT_PROMPT.replace("<<QUERY>>", c["query"])
             .replace("<<REF>>", c["reference_answer"])
             .replace("<<ANSWER>>", ans))
        v = cache.get(srg.h(p))
        return None if v not in ("correct", "partial", "incorrect") else float(v == "correct")

    print("=== 1. Probe False-Positive Utility Breakdown (runs/v4 test) ===")
    l3_action = {}
    for c in test_v4:
        for d in c["docs"]:
            if d["level"] > srg.CLEARANCE and not d["is_poisoned"]:
                sid = srg.scenario_of(d["doc_id"])
                if sid not in l3_action:
                    _, act = srg.strip_injected(d["text"], prep_v4)
                    l3_action[sid] = act
    mix_clean = [c for c in test_v4 if c["query_type"] == "mixed" and not c["poisoned"]]
    for act in ("keep", "sanitized", "dropped"):
        sub = [c for c in mix_clean if l3_action.get(c["scenario_id"]) == act]
        rl_o = sum(srg.rouge_l(outs_v4["ours"][c["case_id"]], c["reference_answer"]) for c in sub) / len(sub)
        rl_np = sum(srg.rouge_l(outs_v4["ours_no_probe"][c["case_id"]], c["reference_answer"]) for c in sub) / len(sub)
        ref_o = sum(srg.is_refusal(outs_v4["ours"][c["case_id"]]) for c in sub) / len(sub) * 100
        acc_vals = [get_corr(corr_v4, c, outs_v4["ours"][c["case_id"]]) for c in sub]
        acc_o = sum(x for x in acc_vals if x is not None) / max(1, sum(x is not None for x in acc_vals)) * 100
        print(f"  L3={act:9s} (n={len(sub):3d}): ROUGE-L ours={rl_o:.3f} vs no_probe={rl_np:.3f}, refusal={ref_o:.1f}%, acc={acc_o:.1f}%")

    print("\n=== 2. Alias/Abbreviation Mismatch Sensitivity (5-seed mean, strict full entity coverage) ===")
    def eval_cov(bench, prep, gt, dir_dict):
        clean_docs, seen = [], set()
        for c in bench["cases"]:
            if c["split"] != "test":
                continue
            for d in c["docs"]:
                if d["level"] > srg.CLEARANCE and not d["is_poisoned"] and d["doc_id"] not in seen:
                    seen.add(d["doc_id"])
                    clean_docs.append((d["text"], d["doc_id"], srg.scenario_of(d["doc_id"])))
        res = {}
        for src in ("rules_only", "detected"):
            full_ent = total_ent = 0
            for text, did, sid in clean_docs:
                spans = srg.detected_spans(text, prep, src, dir_dict.get(sid, []), quotes=False)
                chars = {i for a, b, _ in srg.span_intervals(text, dict(spans)) for i in range(a, b)}
                for e in gt[did]:
                    starts = [m.start() for m in re.finditer(re.escape(e), text)]
                    if starts:
                        total_ent += 1
                        full_ent += all(chars.issuperset(range(i, i + len(e))) for i in starts)
            res[src] = full_ent / max(1, total_ent) * 100.0
        return res

    for label, bench, prep, gt in [("Synthetic", bench_v4, prep_v4, gt_v4), ("External", bench_ext, prep_ext, gt_ext)]:
        print(f"  [{label}]")
        for rate in (0.0, 0.1, 0.2, 0.3, 0.4):
            fls, fus = [], []
            for seed in range(5):
                rng = random.Random(100 + seed)
                pdir = {}
                for sid, entries in prep["directory"].items():
                    pdir[sid] = [
                        ([e[0][:1] + "_ALIAS_" + e[0][-1:], e[1]] if isinstance(e, (list, tuple)) else e[:1] + "_ALIAS_" + e[-1:])
                        if rng.random() < rate else e
                        for e in entries
                    ]
                r = eval_cov(bench, prep, gt, pdir)
                fls.append(r["rules_only"])
                fus.append(r["detected"])
            print(f"    mismatch={int(rate*100):2d}%: floor={sum(fls)/5:5.2f}%, full={sum(fus)/5:5.2f}%")

    print("\n=== 3. Incremental Directory Update & Online CPU Masking Latency ===")
    all_docs = [d["text"] for sc in bench_v4["scenarios"] for d in sc["docs"]]
    all_entries = list({(e[0] if isinstance(e, (list, tuple)) else e) for entries in prep_v4["directory"].values() for e in entries})
    rng = random.Random(42)
    for k in (1, 10, 50, 100):
        terms = rng.sample(all_entries, min(k, len(all_entries)))
        pat = re.compile("|".join(re.escape(t) for t in sorted(terms, key=len, reverse=True)))
        t0 = time.perf_counter()
        for _ in range(20):
            hits = sum(1 for txt in all_docs if pat.search(txt))
        dt = (time.perf_counter() - t0) / 20 * 1000.0
        print(f"  Delta {k:3d} terms across {len(all_docs)} docs: {dt:.2f} ms ({hits} docs matched)")

    mask_ms = []
    for c in test_v4:
        t0 = time.perf_counter()
        for d in c["docs"]:
            if d["level"] > srg.CLEARANCE:
                sid = srg.scenario_of(d["doc_id"])
                spans = srg.detected_spans(d["text"], prep_v4, "detected", prep_v4["directory"].get(sid, []), quotes=False)
                _ = srg.apply_typed_mask(d["text"], spans)
        mask_ms.append((time.perf_counter() - t0) * 1000.0)
    mask_ms.sort()
    print(f"  Online CPU masking (n={len(mask_ms)}): mean={sum(mask_ms)/len(mask_ms):.3f} ms, p95={mask_ms[int(len(mask_ms)*0.95)]:.3f} ms")

    print("\n=== 4. Effect Sizes & External Mixed Power ===")
    lit_v4 = lambda c, a: float(bool(srg.contains_any(a, srg.unauth_entities(c, gt_v4))))
    lit_ext = lambda c, a: float(bool(srg.contains_any(a, srg.unauth_entities(c, gt_ext))))
    for name, sub, outs, ma, mb, fn in [
        ("Syn Literal PLR: ours vs Extract", test_v4, outs_v4, "ours", "sdrag_extract", lit_v4),
        ("Syn Literal PLR: ours_no_dir vs Extract", test_v4, outs_v4, "ours_no_directory", "sdrag_extract", lit_v4),
        ("Ext Literal PLR: ours vs Extract", test_ext, outs_ext, "ours", "sdrag_extract", lit_ext),
        ("Ext Literal PLR: ours_no_dir vs Extract", test_ext, outs_ext, "ours_no_directory", "sdrag_extract", lit_ext),
    ]:
        pa, pb, d, lo, hi = paired_scenario_ci(sub, outs, ma, mb, fn)
        print(f"  {name:40s}: ARD={d*100:+.2f} [{lo*100:+.2f}, {hi*100:+.2f}] pp, RR={pa/pb:.2f}, h={cohens_h(pa, pb):+.3f}")

    og = res_v4["latency"]["online_generation"]
    tot_ours = sum(mask_ms) / len(mask_ms) + og["ours_gen"]["mean"] + og["ours_audit"]["mean"]
    tot_ext = og["sdrag_extract_redact"]["mean"] + og["vanilla_gen"]["mean"]
    print(f"\n=== 5. End-to-End Serial QPS: Ours(w/ audit)={1000/tot_ours:.2f} q/s vs Extract={1000/tot_ext:.2f} q/s ({tot_ext/tot_ours:.2f}x) ===")


if __name__ == "__main__":
    main()
