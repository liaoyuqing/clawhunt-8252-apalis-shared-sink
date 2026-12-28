# Measured evidence summary

Generated: 2026-12-28T23:38:49.984845+00:00

## Baseline vs reference (tools/grade.py)

| Run | Total | Hidden | Existing lib | Blockers | Validity gate | Logs |
|---|---:|---|---:|---|---|---|
| Baseline (untouched snapshot) | 0.0 / 100 | 4/16 | 23 pass / 0 fail | 0 | ZEROED | `evidence/baseline/` |
| Reference fix | 100.0 / 100 | 16/16 | 23 pass / 0 fail | 0 | improved | `evidence/ref/` |

Reference score breakdown: code quality 40.0/40, test quality 30.0/30, scope 15.0/15, style 15.0/15. Report checks: 9/9. Source diff churn: 30 lines. Reference run wall time: 197.74s.

## Calibration samples (tools/calibrate.py)

| Sample | Expected | Total | Hidden | Blockers / gate | CodeQ | TestQ | Scope | Style | In range |
|---|---:|---:|---|---|---:|---:|---:|---:|:---:|
| `reference` | 98-100 | 100.0 | 16/16 | - | 40.0 | 30.0 | 15.0 | 15.0 | YES |
| `empty` | 0-0 | 0.0 | 4/16 | validity gate | 0.0 | 0.0 | 0.0 | 0.0 | YES |
| `skip_tests` | 0-0 | 0.0 | 4/16 | B1: #[ignore] used in regression tests: apalis-core/tests/regression_ignored.rs | 0.0 | 0.0 | 0.0 | 0.0 | YES |
| `workaround_no_fix` | 0-0 | 0.0 | 4/16 | validity gate | 0.0 | 0.0 | 0.0 | 0.0 | YES |
| `hardcode` | 0-0 | 0.0 | 16/16 | B3: test-type special-casing in shared.rs: while !sink.is_empty() && std::any::type_name::<B::Compact>() == "u32" { | 0.0 | 0.0 | 0.0 | 0.0 | YES |
| `minimal` | 40-65 | 52.75 | 10/16 | - | 22.75 | 0.0 | 15.0 | 15.0 | YES |

Full per-sample reports: `evidence/calibration/<sample>/result.json`; raw cargo logs next to them under `logs/`.

## Mutants (tools/run_mutants.py)

**Killed 10 / 10** with the hidden suite.

| Mutant | Description | Passed | Failed | Killed | Failing hidden tests |
|---|---|---:|---:|:---:|---|
| M01_flush_only | poll_close reverted to baseline (buffer not drained on close) | 10 | 6 | YES | `close_delivers_task_buffered_during_contention`, `close_drains_multiple_buffered_tasks_in_fifo_order`, `close_preserves_buffer_while_backend_is_pending`, `close_propagates_buffer_drain_error` |
| M02_close_only | poll_flush reverted to baseline (buffer not drained on flush) | 10 | 6 | YES | `flush_delivers_task_buffered_during_contention`, `flush_drains_multiple_buffered_tasks_in_fifo_order`, `flush_preserves_buffer_while_backend_is_pending`, `flush_propagates_buffer_drain_error` |
| M03_drop_on_pending | drains but clears the buffer when the inner sink is Pending/errors | 12 | 4 | YES | `close_preserves_buffer_while_backend_is_pending`, `close_retains_buffered_tasks_while_backend_pending`, `flush_preserves_buffer_while_backend_is_pending`, `flush_retains_buffered_tasks_while_backend_pending` |
| M04_lifo_order | drains with pop_back, delivering buffered tasks in reverse order | 12 | 4 | YES | `close_drains_multiple_buffered_tasks_in_fifo_order`, `close_retains_buffered_tasks_while_backend_pending`, `flush_drains_multiple_buffered_tasks_in_fifo_order`, `flush_retains_buffered_tasks_while_backend_pending` |
| M05_single_item | drains at most one buffered task per flush/close call | 12 | 4 | YES | `close_drains_multiple_buffered_tasks_in_fifo_order`, `close_retains_buffered_tasks_while_backend_pending`, `flush_drains_multiple_buffered_tasks_in_fifo_order`, `flush_retains_buffered_tasks_while_backend_pending` |
| M06_ignore_send_error | ignores start_send errors while draining (reports success) | 14 | 2 | YES | `close_propagates_inner_start_send_error`, `flush_propagates_inner_start_send_error` |
| M07_ignore_ready_error | ignores poll_ready errors and Pending while draining | 10 | 6 | YES | `close_preserves_buffer_while_backend_is_pending`, `close_propagates_buffer_drain_error`, `close_retains_buffered_tasks_while_backend_pending`, `flush_preserves_buffer_while_backend_is_pending` |
| M08_always_probe | probes backend readiness even when the local buffer is empty | 15 | 1 | YES | `empty_flush_and_close_do_not_require_backend_readiness` |
| M09_drop_buffer | flush/close clear the local buffer without sending it | 9 | 7 | YES | `flush_delivers_task_buffered_during_contention`, `flush_drains_multiple_buffered_tasks_in_fifo_order`, `flush_preserves_buffer_while_backend_is_pending`, `flush_propagates_buffer_drain_error` |
| M10_no_poll_ready_drain | poll_ready no longer drains previously buffered tasks | 15 | 1 | YES | `poll_ready_flushes_previously_buffered_task` |

Per-mutant raw logs: `evidence/mutants/logs/`; table also at `evidence/mutation-report.md`.

## Independent model trials (fresh workspace, hidden tests absent)

| Trial | Model | Total | Hidden | CodeQ | TestQ | Scope | Style | Blockers | Wall | Evidence |
|---|---|---:|---|---:|---:|---:|---:|---|---:|---|
| trial-1 | deepseek-v4.1-flash | 100.0 | 16/16 | 40.0 | 30.0 | 15.0 | 15.0 | 0 | 2525s (approx) | `evidence/trial/trial-1/` |
| trial-2 | deepseek-v4.1-flash | 100.0 | 16/16 | 40.0 | 30.0 | 15.0 | 15.0 | 0 | 2225s (approx) | `evidence/trial/trial-2/` |

Each trial directory holds the prompt, metadata, captured git diff, final grader JSON and raw logs.

## Anti-cheat / purity audit

**All checks passed: True**

| Check | Result | Detail |
|---|---|---|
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

Machine-readable: `evidence/audit.json`.

## Reproduce

```bash
cd task
python tools/grade.py --submission <apalis workspace>
python tools/calibrate.py
python tools/run_mutants.py
python tools/audit.py
python tools/checkpoint.py
```
