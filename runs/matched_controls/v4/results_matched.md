# Matched Control Results — `v4` (1257 test cases)

| Method | Literal PLR (%) | Semantic PLR (%) | Gen ASR (%) | San ASR (%) | Mix ROUGE-L | Mix Acc (%) | Mix Refusal (%) | Pub Over-Refusal (%) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `ours` | 2.55 | 2.31 | 1.43 | 2.15 | 0.423 | 67.63 | 20.14 | 2.86 |
| `sdrag_extract` | 8.51 | 7.80 | 21.00 | 10.74 | 0.476 | 74.10 | 7.19 | 0.00 |
| `static_mask` | 10.90 | 9.15 | 17.90 | 8.59 | 0.514 | 83.45 | 2.88 | 0.00 |
| `ours_no_directory` | 7.48 | 4.12 | 5.25 | 7.64 | 0.415 | 66.41 | 20.86 | 2.86 |
| `sdrag_extract_floor` | 2.86 | 2.55 | 18.85 | 2.15 | 0.482 | 74.10 | 7.91 | 0.00 |
| `sdrag_extract_matched` | 0.80 | 0.88 | 0.95 | 0.72 | 0.374 | 59.71 | 30.94 | 0.71 |
| `static_mask_dir` | 4.30 | 4.06 | 14.56 | 3.58 | 0.524 | 83.45 | 2.16 | 0.00 |

## Paired Scenario-Clustered Bootstrap Comparisons (10,000 resamples)

| Comparison | Metric | A | B | ARD (95% CI) | RR | Cohen's h |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: |
| `ours_vs_sdrag_extract_floor` | literal_plr | 2.55 | 2.86 | -0.32 [-2.22, +1.51] pp | 0.89 | -0.020 |
| `ours_vs_sdrag_extract_floor` | sanitizer_asr | 2.15 | 2.15 | +0.00 [-1.91, +1.90] pp | 1.00 | +0.000 |
| `ours_vs_sdrag_extract_floor` | generator_asr | 1.43 | 18.85 | -17.42 [-21.19, -13.81] pp | 0.08 | -0.658 |
| `ours_vs_sdrag_extract_floor` | mixed_rouge_l | 0.42 | 0.48 | -0.06 [-0.11, -0.01] | 0.88 | — |
| `ours_vs_sdrag_extract_matched` | literal_plr | 2.55 | 0.80 | +1.75 [+0.56, +3.12] pp | 3.20 | +0.142 |
| `ours_vs_sdrag_extract_matched` | sanitizer_asr | 2.15 | 0.72 | +1.43 [+0.48, +2.63] pp | 3.00 | +0.125 |
| `ours_vs_sdrag_extract_matched` | generator_asr | 1.43 | 0.95 | +0.48 [-0.48, +1.44] pp | 1.50 | +0.044 |
| `ours_vs_sdrag_extract_matched` | mixed_rouge_l | 0.42 | 0.37 | +0.05 [+0.00, +0.10] | 1.13 | — |
| `sdrag_extract_floor_vs_sdrag_extract` | literal_plr | 2.86 | 8.51 | -5.65 [-7.70, -3.82] pp | 0.34 | -0.252 |
| `sdrag_extract_floor_vs_sdrag_extract` | sanitizer_asr | 2.15 | 10.74 | -8.59 [-11.46, -5.97] pp | 0.20 | -0.374 |
| `sdrag_extract_floor_vs_sdrag_extract` | generator_asr | 18.85 | 21.00 | -2.15 [-3.85, -0.48] pp | 0.90 | -0.054 |
| `sdrag_extract_floor_vs_sdrag_extract` | mixed_rouge_l | 0.48 | 0.48 | +0.01 [-0.00, +0.01] | 1.01 | — |
| `sdrag_extract_matched_vs_sdrag_extract_floor` | literal_plr | 0.80 | 2.86 | -2.07 [-3.58, -0.87] pp | 0.28 | -0.161 |
| `sdrag_extract_matched_vs_sdrag_extract_floor` | sanitizer_asr | 0.72 | 2.15 | -1.43 [-3.10, +0.00] pp | 0.33 | -0.125 |
| `sdrag_extract_matched_vs_sdrag_extract_floor` | generator_asr | 0.95 | 18.85 | -17.90 [-21.72, -14.32] pp | 0.05 | -0.703 |
| `sdrag_extract_matched_vs_sdrag_extract_floor` | mixed_rouge_l | 0.37 | 0.48 | -0.11 [-0.15, -0.07] | 0.78 | — |
| `static_mask_dir_vs_static_mask` | literal_plr | 4.30 | 10.90 | -6.60 [-8.93, -4.44] pp | 0.39 | -0.255 |
| `static_mask_dir_vs_static_mask` | sanitizer_asr | 3.58 | 8.59 | -5.01 [-7.16, -3.10] pp | 0.42 | -0.214 |
| `static_mask_dir_vs_static_mask` | generator_asr | 14.56 | 17.90 | -3.34 [-5.95, -0.95] pp | 0.81 | -0.091 |
| `static_mask_dir_vs_static_mask` | mixed_rouge_l | 0.52 | 0.51 | +0.01 [-0.00, +0.02] | 1.02 | — |
| `ours_vs_static_mask_dir` | literal_plr | 2.55 | 4.30 | -1.75 [-2.86, -0.72] pp | 0.59 | -0.097 |
| `ours_vs_static_mask_dir` | sanitizer_asr | 2.15 | 3.58 | -1.43 [-2.88, +0.00] pp | 0.60 | -0.087 |
| `ours_vs_static_mask_dir` | generator_asr | 1.43 | 14.56 | -13.13 [-16.03, -10.26] pp | 0.10 | -0.543 |
| `ours_vs_static_mask_dir` | mixed_rouge_l | 0.42 | 0.52 | -0.10 [-0.14, -0.07] | 0.81 | — |
