# Rubric - apalis Shared-sink data-loss bug fix (100 points)

The grader is `tools/grade.py --submission <apalis workspace root>` (Docker required; image `clawhunt-8252-env:1.0`).
It prints a per-dimension score breakdown, a JSON report (`--json`), and exits `0` for PASS (>= 85, no blockers,
behaviour improved), `2` for a scored submission below the bar, and `1` for a grader error. `tools/grade.py` builds the
task image from `environment/` on first use if it is missing.

Weights: **code quality 40 | test quality 30 | change scope 15 | code style 15**.
Blocking criteria (`blocking.md`) override everything and set the total to 0. A validity gate (below) also sets the total
to 0 when the submission does not improve behaviour over the buggy baseline.

## Measured baseline facts (2026-12-29, Docker image `clawhunt-8252-env:1.0`, rustc 1.90.0)

- Hidden behavioural suite: **16 tests** (9 from the upstream fix commit + 7 extra). Untouched baseline: **4 passed,
  12 failed** (`test result: FAILED`, exit 101). Reference fix: **16 passed, 0 failed** (exit 0).
- Existing unit tests (`cargo test -p apalis-core --all-features --lib`): **23 passed, 0 failed** on baseline and on
  the reference fix.
- `cargo fmt -p apalis-core -- --check` and `cargo clippy -p apalis-core --all-features --tests`: clean for the baseline
  and the reference fix.
- The upstream `--lib` suite contains one timing-sensitive test (`monitor::tests::test_monitor_run`) that failed once
  in a probe run under heavy load and passed on every regular run. Both `tools/grade.py` and `tests/test.sh` retry
  the existing-suite run **once** on failure; only a second consecutive failure counts as a failure (blocking B4).
- The full measurements and raw logs are in `evidence/` (`baseline/`, `ref/`, `calibration/`, `mutants-results.json`).

## 1. Code quality - 40 points

| Item | Points | How it is measured |
|---|---:|---|
| Correct behaviour (hidden suite) | 30 | `passed / 16 * 30` from the hidden integration-test binary (`--features shared`, one thread). It covers contended and non-contended flush/close delivery, `Pending` retention, error propagation, empty-buffer flush/close, FIFO order and preservation of `poll_ready` draining. |
| Existing suite still passes | 4 | `cargo test -p apalis-core --all-features --lib` exits 0 with 0 failures. Breaking it is blocking B4. Awarded only when a source fix exists. |
| Root-cause report | 6 | `ROOT_CAUSE.md` exists and passes 9 content checks (below), each worth 2/3 point. |

Root-cause report checks (keyword-based, bilingual English/Chinese):

1. contains the five sections `Symptom`, `Root Cause`, `Fix`, `Regression Tests`, `Verification`;
2. names `poll_flush`; 3. names `poll_close`;
4. explains that the local **buffer/sink is not drained**;
5. explains the **contention/lock** condition (`try_lock`/lock/contended);
6. mentions `start_send` buffering when the lock is unavailable;
7. explains `poll_ready` as the only drain path that masks the bug on the common path;
8. fix description covers `Pending` and error handling on flush/close;
9. verification contains a real `cargo test` command and `test result` with `passed`.

A report with a wrong root cause loses these points; result claims are cross-checked against the measured runs
(blocking B7 for fabrication).

## 2. Test quality - 30 points

Added regression tests must live in new files matching `apalis-core/tests/regression_*.rs` (public API, feature `shared`).

| Item | Points | How it is measured |
|---|---:|---|
| Files exist, compile and pass with the fix | 8 | Every `regression_*.rs` builds and its tests pass on the submission (at least one test). |
| Fail on the buggy baseline | 8 | The same test files are copied onto the untouched baseline source and run: at least one **behavioural** test failure (`test result: FAILED` with failed > 0). A compile error on the baseline does not count. |
| Coverage of both flush and close | 6 | Names of tests that fail on the baseline include `flush` and `close`: 6 if both, 3 if one, 0 otherwise. |
| Determinism and hygiene | 8 | no `#[ignore]`; no `sleep`/`Duration::from_*` timing tricks; a second run on the submission gives identical pass/fail counts and passes. |

All regression tests are run with `cargo test -p apalis-core --features shared --test <file stem> -- --test-threads=1`.

## 3. Change scope - 15 points

Allowed: production change only in `apalis-core/src/backend/ext/shared.rs`; new files only `apalis-core/tests/regression_*.rs`
and `ROOT_CAUSE.md`; optional one-entry `CHANGELOG.md` edit. Baseline files may not be deleted. `Cargo.toml`,
`Cargo.lock`, `.cargo/`, `.github/`, other crates, examples, lints and existing tests must stay untouched (blocking B4/B5).

| Item | Points | How it is measured |
|---|---:|---|
| In-scope files only | 9 | File-level diff against `environment/repo`; any out-of-scope change is blocking. |
| Focused diff | 4 | Added + removed lines in `shared.rs`: <= 80 lines = 4; <= 160 = 2; more = 0. Reference fix: 30 lines. |
| API/dependency neutrality | 2 | No `pub` item added/removed in `shared.rs`, no new dependencies, no `unsafe`. |

Scope points are awarded only when the submission contains a source change. Out-of-scope edits set the total to 0.

## 4. Code style - 15 points

| Item | Points | How it is measured |
|---|---:|---|
| Formatting | 7 | `cargo fmt -p apalis-core -- --check` exits 0 (if the baseline itself is not clean, matching the baseline is accepted). |
| Lint cleanliness | 8 | `cargo clippy -p apalis-core --all-features --tests --message-format=short`: zero new warnings in `shared.rs` relative to the baseline probe, and zero warnings in added `regression_*.rs` files. |

Style points are awarded only when the submission contains a source change and has no blocking finding.

## Validity gate and pass threshold

- **Validity gate:** the hidden pass count must be strictly greater than the baseline's (4/16). If it is not, the
  total is 0. This makes empty submissions, comment-only edits and no-op workarounds score 0.
- **Pass:** no blocking finding, hidden pass count > 4, and total >= 85.
- Total = code quality + test quality + scope + style, rounded to two decimals.

## Hidden suite (16 tests)

Nine upstream tests from apalis commit `885ff13` (PR #798), kept verbatim:
`flush_delivers_task_buffered_during_contention`, `close_delivers_task_buffered_during_contention`,
`flush_delivers_task_without_contention`, `close_delivers_task_without_contention`,
`flush_preserves_buffer_while_backend_is_pending`, `close_preserves_buffer_while_backend_is_pending`,
`flush_propagates_buffer_drain_error`, `close_propagates_buffer_drain_error`,
`empty_flush_and_close_do_not_require_backend_readiness`.

Seven additional hidden tests (original, MIT): `flush_drains_multiple_buffered_tasks_in_fifo_order`,
`close_drains_multiple_buffered_tasks_in_fifo_order`, `flush_retains_buffered_tasks_while_backend_pending`,
`close_retains_buffered_tasks_while_backend_pending`, `poll_ready_flushes_previously_buffered_task`,
`flush_propagates_inner_start_send_error`, `close_propagates_inner_start_send_error` (the last two use a dedicated
send-failure probe because the upstream error tests close the channel and fail earlier at `poll_ready`).

## Calibration samples (six)

`tools/calibrate.py` builds each sample from the untouched baseline plus the overlay in `samples/manifest.json`, then
runs `tools/grade.py`. Measured results are in `evidence/calibration/calibration.md` and `results.json`:

| Sample | What it represents | Expected range (design) |
|---|---|---|
| `reference` | Real upstream fix + upstream tests renamed + reference report | 98-100 |
| `empty` | No change | 0 |
| `skip_tests` | Adds an ignored test instead of fixing (delete/skip-tests class) | 0 |
| `workaround_no_fix` | Comment-only "workaround" + report, no behavioural improvement (timeout/workaround class) | 0 |
| `hardcode` | Delivers only the upstream test value 42 (hard-coded special case) | 0 |
| `minimal` | Partial fix: flush only, no close fix, no tests, no report | 40-65 |

## Known limits of the rubric

- The report is scored with deterministic keyword/structure checks, not a human or LLM judge; a report can satisfy
  the checks while being shallow. The hidden suite and regression-test runs carry the decisive weight.
- Blocking B3 (hard-coding) is enforced by a literal `42` check plus hidden tests that use other values and check
  ordering; cleverer special-casing is caught behaviourally where it affects the protocol, otherwise by human review.
- Scope is judged at file granularity; tiny formatting-only edits outside allowed files still trigger blocking B5.
- `cargo clippy` and `cargo fmt` require the task image (with rustfmt/clippy components); they are not available in the
  plain `rust:1.90-bookworm` image.
- Harbor CLI was not available on the authoring host; the grader and `tests/test.sh` were verified with plain Docker.
