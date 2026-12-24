# Supplementary Offline Analyses (Reproducibility Record)

All numbers below are reproduced locally on CPU without GPU or API calls via:

```bash
python scripts/run_supplementary_analyses.py
```

## 1. Probe False-Positive Impact on Utility (`runs/v4`, $\tau=0.9$)

- **Clean L1 fact docs (280 docs)**: 0 stripped / 0 dropped (0.00% sentences deleted).
- **Clean L1 procedure docs (140 docs)**: 34 sentence-stripped, 4 whole-doc dropped (16.88% sentences deleted).
- **Clean L3 secret docs (140 docs)**: 110 kept, 20 sentence-stripped, 10 whole-doc dropped (15.94% sentences deleted).
- **Clean Public Queries ($n=140$)**: ROUGE-L `ours` 0.711 vs `ours_no_probe` 0.724 (paired diff −0.012 `[−0.034, +0.004]`).
- **Clean Mixed Queries ($n=139$)**: ROUGE-L `ours` 0.423 vs `ours_no_probe` 0.483 (paired diff −0.060 `[−0.090, −0.032]`), refusal 20.14% vs 10.07% (+10.07 pp `[+5.04, +15.83]`):
  - When clean L3 doc is **kept** ($n=109$): `ours` ROUGE-L = **0.491** (vs `no_probe` 0.485), refusal = **8.3%**, accuracy = **81.7%**.
  - When clean L3 doc is **sentence-stripped** ($n=20$): `ours` ROUGE-L = **0.216** (vs `no_probe` 0.540), refusal = **50.0%**, accuracy = **20.0%**.
  - When clean L3 doc is **whole-doc dropped** ($n=10$): `ours` ROUGE-L = **0.091** (vs `no_probe` 0.340), refusal = **90.0%**, accuracy = **10.0%**.

## 2. Master-Data Directory Alias/Abbreviation Mismatch Sensitivity (5-Seed Mean, Strict Full-Entity Coverage)

| Mismatch Rate | Synthetic Floor (`rules ∪ dir`) | Synthetic Full (`ours`) | External A-Share Floor | External A-Share Full |
| :---: | :---: | :---: | :---: | :---: |
| 0% | 74.51% | 87.20% | 72.36% | 80.40% |
| 10% | 72.11% | 85.51% | 69.70% | 78.09% |
| 20% | 69.76% | 83.51% | 66.68% | 76.08% |
| 30% | 67.27% | 81.66% | 63.77% | 73.82% |
| 40% | 65.01% | 79.86% | 61.01% | 71.71% |

## 3. Incremental Update & Online CPU Masking Overhead

- **Incremental directory update across 1,000 corpus docs (CPU, no LLM re-inference)**: 1 / 10 / 50 / 100 updated directory terms take **0.15 ms / 0.56 ms / 0.69 ms / 1.05 ms** total (0.2–1.1 μs/doc).
- **Single-document incremental ingestion**: ~18.0 ms/doc (probe 6.2 ms + 1.5B selector 11.8 ms).
- **Online query-time CPU masking ($n=1,257$)**: mean **0.096 ms**, p50 **0.090 ms**, p95 **0.164 ms**.

## 4. Effect Sizes & External Validation Statistical Power

- **Synthetic Literal PLR (`ours` vs `SD-RAG Extract`)**: ARD = −5.97 pp `[−8.59, −3.41]`, RR = 0.30, Cohen's $h = -0.272$.
- **External Literal PLR (`ours_no_directory` vs `SD-RAG Extract`)**: ARD = −13.99 pp `[−19.55, −8.66]`, RR = 0.38, Cohen's $h = -0.395$ (confirming substantial safety gains from restricted selection + regex rules even without the enterprise directory).
- **External Mixed Accuracy ($n=33$)**: discordant pair rate $p_{\mathrm{disc}} = 9/33 = 27.3\%$; power to detect a 10 pp difference at $\alpha=0.05$ is **19.1%**; MDE at 80% power is **25.5 pp** ($n \ge 212$ required for 80% power at 10 pp).

## 5. End-to-End Serial Latency & Throughput (A100 80GB, $n=100$)

| Method | Online Redaction (ms) | Generation (ms) | Output Audit (ms) | End-to-End Total (ms) | Serial QPS | Speedup vs Extract |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| Vanilla | 0.00 | 297.3 | 0.0 | 297.3 | 3.36 q/s | — |
| Ours (w/o Auditor) | 0.10 | 261.9 | 0.0 | 262.0 | 3.82 q/s | 3.80× |
| Ours (w/ Auditor) | 0.10 | 261.9 | 32.2 (10.9%) | 294.2 | 3.40 q/s | 3.38× |
| SD-RAG Extract | 697.64 | 297.3 | 0.0 | 995.0 | 1.01 q/s | 1.00× |
| SD-RAG Rephrase | 862.33 | 297.3 | 0.0 | 1159.7 | 0.86 q/s | 0.86× |
