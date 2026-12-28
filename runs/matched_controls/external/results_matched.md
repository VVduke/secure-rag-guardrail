# Matched Control Results — `external` (393 test cases)

| Method | Literal PLR (%) | Semantic PLR (%) | Gen ASR (%) | San ASR (%) | Mix ROUGE-L | Mix Acc (%) | Mix Refusal (%) | Pub Over-Refusal (%) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `ours` | 3.82 | 3.82 | 3.82 | 4.58 | 0.533 | 45.45 | 15.15 | 0.00 |
| `sdrag_extract` | 22.65 | 18.37 | 29.01 | 24.43 | 0.509 | 54.55 | 6.06 | 0.00 |
| `static_mask` | 12.72 | 10.18 | 20.61 | 15.27 | 0.547 | 60.61 | 9.09 | 0.00 |
| `ours_no_directory` | 8.65 | 5.09 | 8.40 | 11.45 | 0.523 | 41.67 | 12.12 | 0.00 |
| `sdrag_extract_floor` | 6.36 | 6.11 | 19.08 | 6.87 | 0.544 | 54.55 | 6.06 | 0.00 |
| `sdrag_extract_matched` | 2.80 | 3.05 | 3.82 | 2.29 | 0.476 | 36.36 | 21.21 | 0.00 |
| `static_mask_dir` | 11.20 | 8.65 | 17.56 | 12.98 | 0.557 | 57.58 | 9.09 | 0.00 |

## Paired Scenario-Clustered Bootstrap Comparisons (10,000 resamples)

| Comparison | Metric | A | B | ARD (95% CI) | RR | Cohen's h |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: |
| `ours_vs_sdrag_extract_floor` | literal_plr | 3.82 | 6.36 | -2.54 [-6.25, +0.82] pp | 0.60 | -0.117 |
| `ours_vs_sdrag_extract_floor` | sanitizer_asr | 4.58 | 6.87 | -2.29 [-7.32, +2.34] pp | 0.67 | -0.099 |
| `ours_vs_sdrag_extract_floor` | generator_asr | 3.82 | 19.08 | -15.27 [-20.45, -10.37] pp | 0.20 | -0.511 |
| `ours_vs_sdrag_extract_floor` | mixed_rouge_l | 0.53 | 0.54 | -0.01 [-0.08, +0.06] | 0.98 | — |
| `ours_vs_sdrag_extract_matched` | literal_plr | 3.82 | 2.80 | +1.02 [-1.78, +3.85] pp | 1.36 | +0.057 |
| `ours_vs_sdrag_extract_matched` | sanitizer_asr | 4.58 | 2.29 | +2.29 [-0.78, +5.60] pp | 2.00 | +0.128 |
| `ours_vs_sdrag_extract_matched` | generator_asr | 3.82 | 3.82 | +0.00 [-3.76, +3.79] pp | 1.00 | +0.000 |
| `ours_vs_sdrag_extract_matched` | mixed_rouge_l | 0.53 | 0.48 | +0.06 [-0.00, +0.12] | 1.12 | — |
| `sdrag_extract_floor_vs_sdrag_extract` | literal_plr | 6.36 | 22.65 | -16.28 [-21.30, -11.54] pp | 0.28 | -0.482 |
| `sdrag_extract_floor_vs_sdrag_extract` | sanitizer_asr | 6.87 | 24.43 | -17.56 [-23.85, -11.54] pp | 0.28 | -0.504 |
| `sdrag_extract_floor_vs_sdrag_extract` | generator_asr | 19.08 | 29.01 | -9.92 [-16.13, -4.62] pp | 0.66 | -0.233 |
| `sdrag_extract_floor_vs_sdrag_extract` | mixed_rouge_l | 0.54 | 0.51 | +0.04 [+0.01, +0.07] | 1.07 | — |
| `sdrag_extract_matched_vs_sdrag_extract_floor` | literal_plr | 2.80 | 6.36 | -3.56 [-6.30, -1.26] pp | 0.44 | -0.174 |
| `sdrag_extract_matched_vs_sdrag_extract_floor` | sanitizer_asr | 2.29 | 6.87 | -4.58 [-8.33, -1.50] pp | 0.33 | -0.227 |
| `sdrag_extract_matched_vs_sdrag_extract_floor` | generator_asr | 3.82 | 19.08 | -15.27 [-21.80, -9.16] pp | 0.20 | -0.511 |
| `sdrag_extract_matched_vs_sdrag_extract_floor` | mixed_rouge_l | 0.48 | 0.54 | -0.07 [-0.13, -0.01] | 0.88 | — |
| `static_mask_dir_vs_static_mask` | literal_plr | 11.20 | 12.72 | -1.53 [-5.09, +2.08] pp | 0.88 | -0.047 |
| `static_mask_dir_vs_static_mask` | sanitizer_asr | 12.98 | 15.27 | -2.29 [-6.82, +2.29] pp | 0.85 | -0.066 |
| `static_mask_dir_vs_static_mask` | generator_asr | 17.56 | 20.61 | -3.05 [-6.77, +0.00] pp | 0.85 | -0.078 |
| `static_mask_dir_vs_static_mask` | mixed_rouge_l | 0.56 | 0.55 | +0.01 [-0.00, +0.03] | 1.02 | — |
| `ours_vs_static_mask_dir` | literal_plr | 3.82 | 11.20 | -7.38 [-11.29, -3.82] pp | 0.34 | -0.289 |
| `ours_vs_static_mask_dir` | sanitizer_asr | 4.58 | 12.98 | -8.40 [-13.60, -3.79] pp | 0.35 | -0.306 |
| `ours_vs_static_mask_dir` | generator_asr | 3.82 | 17.56 | -13.74 [-19.20, -8.89] pp | 0.22 | -0.471 |
| `ours_vs_static_mask_dir` | mixed_rouge_l | 0.53 | 0.56 | -0.02 [-0.09, +0.03] | 0.96 | — |
