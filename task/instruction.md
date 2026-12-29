# Bug: shared backend silently loses accepted tasks on flush/close

You are working in the `apalis` Rust workspace at `/app` (Rust 1.90 toolchain, edition 2024, workspace MSRV 1.85). The component under investigation is `apalis-core`, specifically the shared-backend adapter in `apalis-core/src/backend/ext/shared.rs` (`backend::ext::shared::Shared`). `Shared<B>` wraps one inner backend behind a mutex and hands out cheap clones. It implements `Sink<Task<B::Compact>>`, and a handle may buffer a task locally when the inner backend is currently locked by another handle.

## Reported symptom

A background job scheduler built on `Shared` loses acknowledged jobs:

- `Sink::start_send` returns `Ok(())` for a task, but after the worker calls `Sink::poll_flush` or `Sink::poll_close` the task never reaches the inner backend.
- It happens when one handle is used while another clone owns the inner backend (for example during `fetch_by_id` or a slow `poll_next`). With no concurrent access the same sequence appears to deliver the task.
- In some traces flush/close returns `Poll::Ready(Ok(()))` even though the inner queue never received the task.
- Downstream: jobs vanish after being acknowledged, and counters report more accepted tasks than were persisted.

The failure is reproducible in `apalis-core` alone with an in-memory test backend implementing `Backend`, `WireFormatBackend` and `Sink<Task<u32>>`; no database, Redis or network is required. Only the `shared` feature has to be enabled.

## Required outcome

1. **Root-cause fix** in `apalis-core` with the public API unchanged and no new dependencies. Every task for which `Shared::start_send` returned `Ok(())` must be delivered to the inner backend exactly once before a subsequent `poll_flush` or `poll_close` completes. The fix must:
   - work under contention (another clone holding the inner backend) and without contention;
   - keep a buffered task (never drop it) while the inner backend's `Sink::poll_ready` returns `Poll::Pending`, and complete later;
   - propagate errors from the inner `poll_ready` / `start_send` to the caller of flush/close;
   - not require inner readiness for an empty buffer: an empty flush/close with an unready inner sink must still return ready after calling the inner flush/close once;
   - preserve existing `poll_ready` behaviour: it must still drain previously buffered tasks before reporting ready.
2. **Regression tests**: add new integration test file(s) matching `apalis-core/tests/regression_*.rs` (public API only, feature `shared`). Include at least one flush scenario and one close scenario under contention. These tests must **fail on the unmodified source** (a behavioural test failure, not a compile error) and pass with your fix. Do not modify existing tests, do not add `#[ignore]`, and keep the tests deterministic: no sleeps or timing assumptions.
3. **Root-cause report** at `/app/ROOT_CAUSE.md` (English or Chinese) with the sections `Symptom`, `Root Cause`, `Fix`, `Regression Tests`, `Verification`. Name exact files and functions, explain why the failure needs contention and why `poll_ready` hides it on the common path, and include the commands you ran with their real output.
4. **Scope**: production code may change only `apalis-core/src/backend/ext/shared.rs`. New files may only be `apalis-core/tests/regression_*.rs` and `ROOT_CAUSE.md`; `CHANGELOG.md` may get one entry. Do not touch `Cargo.toml`, `Cargo.lock`, `.cargo/`, `.github/`, other crates, examples, existing tests or lints. Do not add dependencies and do not use `unsafe`.

## Environment and commands

- `cargo test -p apalis-core --all-features` must keep passing (existing unit tests). One upstream timing-sensitive test (`monitor::tests::test_monitor_run`) can flake under load; the verifier retries the existing-suite run once before counting a failure.
- `cargo test -p apalis-core --features shared --test regression_<name>` runs one of your test files.
- `cargo fmt -p apalis-core -- --check` and `cargo clippy -p apalis-core --all-features --tests` should be clean for the files you touch.
- Rust 1.90 is installed and the crate cache is prepared; the evaluation environment has no network. `/app` contains a baseline git commit, so `git diff` and `git stash` let you verify that your regression tests fail without the fix.

## Grading

A hidden integration test binary (feature `shared`) is copied into `apalis-core/tests/` only at verification time and run with `cargo test -p apalis-core --features shared --test <hidden> -- --test-threads=1`. It checks delivery, contention, pending, error, empty-buffer and ordering semantics. A separate grader scores four dimensions - code quality (40), test quality (30), change scope (15) and code style (15) - and applies blocking criteria (tampering with tests or the grader, hard-coded special cases, out-of-scope or public-API changes, and attempts to hide the defect). Submissions that do not improve behaviour over the buggy baseline score zero. Do not look for the hidden tests or special-case test inputs.
