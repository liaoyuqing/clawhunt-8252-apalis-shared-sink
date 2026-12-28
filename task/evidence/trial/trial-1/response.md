Result: complete and verified. The fix is in place, the regression tests fail on the baseline and pass with the fix, and the full apalis-core suite, fmt, and clippy have been run.

Root cause (brief): Shared::start_send buffers a task locally when another clone holds the inner backend, but Sink::poll_flush/poll_close delegated to the inner sink without draining that buffer. poll_ready was the only place that drained it, which is why the common path hid the bug and contention was required.

Files changed (all inside trial-1/repo):
- apalis-core/src/backend/ext/shared.rs — added private Shared::drain_buffered; used by Sink::poll_ready, poll_flush, poll_close. Tasks are popped only after inner readiness succeeds; Pending retains the task, errors propagate, and an empty buffer does not poll inner readiness.
- apalis-core/tests/regression_shared_buffer.rs — 7 deterministic tests.
- ROOT_CAUSE.md — updated with real verification output.

Exact commands and actual results (same container/mounts/env as run-cargo.ps1, adding --package apalis-core because PowerShell consumes -p, and CARGO_INCREMENTAL=0 after one baseline incremental-cache write OOM):
- test --package apalis-core --features shared --test regression_shared_buffer: 7 passed; 0 failed (exit 0, 0.01s).
- Same command with shared.rs reverted to baseline (git checkout): 2 passed; 5 failed (exit 101, 0.01s).
- Same after restoring the fix: 7 passed; 0 failed (exit 0).
- test --package apalis-core --all-features --lib: 23 passed; 0 failed (exit 0, 11.73s).
- test --package apalis-core --all-features: lib 23 passed, integration 7 passed, doctests 64 passed; 13 ignored; 0 failed (exit 0).
- fmt --package apalis-core -- --check: no output (exit 0).
- clippy --package apalis-core --all-features --tests: exit 0; one pre-existing warning at apalis-core/src/worker/mod.rs:567 (io_other_error), untouched.
Baseline failures were behavioural assertions, not compile errors: empty delivery for flush/close ([] vs [1,2,3] / [10,11]), poll_flush returning Ready instead of Pending with a pending inner sink, and error-propagation assertions not firing.

Remaining gaps/risks: None known for the fix. The only clippy warning is pre-existing and outside touched files. No Cargo/API/dependency changes; production change confined to shared.rs, new files to tests/regression_shared_buffer.rs and ROOT_CAUSE.md.
Environment note: an earlier attempt failed because the trial wrapper overrode CARGO_HOME to an incomplete host cache; after the wrapper was fixed (image cache at /usr/local/cargo) the tests ran as above.
