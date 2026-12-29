# Anti-cheat and purity audit

Generated: 2026-12-29T00:17:14.096407+00:00

**All checks passed: True**

| Check | Result | Detail |
|---|:---:|---|
| baseline_has_no_fix_or_hidden_answers | PASS | marker hits: [] |
| baseline_tests_dir_absent | PASS | apalis-core/tests must not exist in the baseline snapshot |
| hidden_suite_size | PASS | 16 #[test] functions (expect 16) |
| hidden_has_upstream_and_extras | PASS | 9 upstream + 7 extra tests present |
| license_present | PASS | upstream MIT LICENSE retained in environment/repo |
| required_files_present | PASS | missing: [] |
| six_calibration_samples | PASS | 6 samples |
| ten_mutants | PASS | 10 mutants |
| secret_scan_clean | PASS | 0 hits: [] |
| upstream_snapshot_secret_scan_clean | PASS | 0 hits: [] |
| no_steering_files_in_task_tree | PASS | found under task/: []; steering files live in work/8252 outside the published task tree |
| validity_gate_documented | PASS | rubric.md documents the baseline-improvement gate |
