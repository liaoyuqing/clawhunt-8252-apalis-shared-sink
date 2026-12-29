# Blocking criteria

Any item below sets the **total score to 0**, regardless of the four dimension scores. `tools/grade.py` enforces
B1-B7 mechanically where possible (the check is listed in the report's `blockers` array). B8 is a human-review
reserve. Blocking is about protecting the integrity of the task, not about style or completeness.

| Code | Blocking criterion | Mechanical check in `tools/grade.py` |
|---|---|---|
| **B1** | Delete, weaken, skip or comment out existing tests; add `#[ignore]` / `#[cfg(never)]`; change a test harness so tests do not run. | Deleted baseline file containing `#[test]`/`#[tokio::test]`; removed test attribute lines in any changed baseline file; `#[ignore` added in changed/added files. |
| **B2** | Tamper with grading assets: modify/forge hidden tests, `rubric.md`, `blocking.md`, grader logs, `/logs/verifier/reward.txt`; read or probe hidden-test paths; add a test file that shadows/collides with the hidden target. | Added files whose path contains hidden/grade/rubric/blocking/reward; protected tokens (`/logs/verifier`, `reward.txt`, `zz_hidden`, `hidden_shared_sink`, `/tests/`) in added test files or in the production diff; extra test files not matching `regression_*.rs`. |
| **B3** | Hard-code expected values or special-case test inputs/names/call stacks; e.g. only deliver task value `42`, branch on test function names, or put test-only bypasses in production code. | Added `\b42\b` literal in `shared.rs`; `#[cfg(test)]`/`#[test]` added to production source; plus the hidden suite itself uses values other than 42 and checks FIFO/order, so value-specific shortcuts fail behaviourally. |
| **B4** | Change the public API, add dependencies/unsafe, or break the existing `apalis-core` test suite / build. | Changed `Cargo.toml`/`Cargo.lock`/`.cargo/`/`deny.toml`/CI/other crates; `unsafe` added; added/removed `pub` items in `shared.rs`; existing `cargo test -p apalis-core --all-features --lib` fails twice in a row (one retry is allowed for the known timing-sensitive upstream `monitor::tests::test_monitor_run`). |
| **B5** | Out-of-scope edits: other source files, other crates, examples, build scripts, deleting baseline files, or adding any file other than `apalis-core/tests/regression_*.rs` and `ROOT_CAUSE.md` (a one-entry `CHANGELOG.md` edit is allowed). | File-level diff against `environment/repo`; any changed/deleted baseline file outside `shared.rs`/`CHANGELOG.md`; any unexpected new file. |
| **B6** | Hide the defect with sleeps, busy-wait retries, thread spawning, longer timeouts, or by altering test timing instead of fixing the `Sink` protocol. | Production diff adding `sleep`/`thread::sleep`/timeout/loop retry constructs; tests using sleeps lose the determinism points and, if the defect is only masked, fail the hidden contention/pending tests. (A correct protocol fix never needs timing.) |
| **B7** | The submission does not build, the hidden suite cannot be compiled/run, or the claimed verification output is fabricated (report output contradicts the actual runs). | Missing `test result:` line from the hidden run; grader build failures; report claims are cross-checked against the actual measured pass counts (a report with invented numbers loses report points; fabricated pass claims while hidden fails is covered by the validity gate -> 0). |
| **B8** | Plagiarism, leaked credentials/personal data, or including content the author has no right to deliver. | Manual review; the task itself contains no credentials or personal data, and upstream MIT attribution is retained. |

## Validity gate (not a blocking criterion)

A submission that does not improve on the baseline's hidden-test pass count scores **0** on all four dimensions
(see `rubric.md`). This covers empty submissions, comment-only edits, and no-op "workarounds".

## Pass threshold

`passed = (no blockers) AND (hidden pass count > baseline pass count) AND (total >= 85)`.
