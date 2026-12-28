# Root Cause Report - Shared backend loses buffered tasks on flush/close

## Symptom

`apalis_core::backend::ext::shared::Shared<B>` implements `Sink<Task<B::Compact>>` for a cloneable handle around one
mutex-protected backend. Workers report that a task for which `Sink::start_send` returned `Ok(())` never reaches the
inner backend when the handle is flushed or closed, while the flush/close call itself reports success. The defective
behaviour is reproducible entirely in memory: with a test backend whose `Sink` writes into an `mpsc` channel, holding
the backend from one clone (for example by polling `fetch_by_id`) and calling `start_send` on another clone followed by
`poll_flush` or `poll_close` leaves the channel empty. Without that contention the task is delivered immediately and
the bug is invisible.

Baseline observations from the task's hidden suite (16 tests, run against the unmodified snapshot):

```
test result: FAILED. 4 passed; 12 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.02s
```

The twelve failures are the contended flush/close delivery checks, the pending and error-propagation checks, the
FIFO checks and the inner start_send error-propagation checks; the non-contended and empty-buffer checks pass. This is consistent with a bug that only manifests when a
task was accepted while the backend lock was held by another handle.

## Root Cause

File: `apalis-core/src/backend/ext/shared.rs`.

`Shared<B>` stores a per-handle send buffer: `sink: VecDeque<Task<B::Compact>>`.

1. `Sink::start_send` first tries `this.inner.backend.try_lock()`.
   - If the lock is available it forwards the item with `guard.start_send_unpin(item)`.
   - If another clone holds the lock it executes `this.sink.push_back(item)` and returns `Ok(())`.
   Thence a task is accepted in two different states: already handed to the inner backend, or sitting in the local
   `VecDeque`.
2. The local buffer was only ever drained in `Sink::poll_ready`, which runs
   `while !this.sink.is_empty() { ready!(guard.poll_ready_unpin(cx))?; let item = this.sink.pop_front().unwrap(); guard.start_send_unpin(item)?; }`.
3. `Sink::poll_flush` and `Sink::poll_close` acquired the inner backend mutex and immediately called
   `guard.poll_flush_unpin(cx)` / `guard.poll_close_unpin(cx)`. Neither touched `this.sink`.

Therefore, once contention forced a task into the local buffer, a flush or close reported `Ready(Ok(()))` while the
buffer was still full. Nothing else drains the buffer on the shutdown path, so when the handle is dropped the `VecDeque`
is dropped too and the acknowledged task is silently lost. Contention is essential: only the failed `try_lock` branch
buffers. The usual `poll_ready` path drains the buffer after the lock is released, which is why many workloads never
see the loss - and why the defect surfaces precisely at flush/close, where a caller reasonably assumes all accepted
items have been sent.

Two further details matter for a complete fix:

- `poll_ready` on the inner sink may return `Poll::Pending`; the buffered item must not be popped until readiness is
  observed, otherwise it is dropped on a busy backend.
- The error returned by the inner `poll_ready` or `start_send` during the drain must propagate to the caller of
  flush/close; swallowing it would again turn an unsent task into an apparent success.

## Fix

Add a private helper `Shared::poll_drain_buffer(&mut B, &mut VecDeque<Task<B::Compact>>, &mut Context<'_>) ->
Poll<Result<(), B::Error>>` (bound `B: Sink<Task<B::Compact>> + Unpin`) that loops while the buffer is non-empty:
waits with `ready!(backend.poll_ready_unpin(cx))?`, pops the **front** item (`pop_front`, FIFO), and sends it with
`backend.start_send_unpin(item)?`. When the buffer is empty it returns `Poll::Ready(Ok(()))` without probing the backend.

Call this helper under the already-held inner backend lock at the start of `poll_ready`, `poll_flush` and
`poll_close`, before delegating to the inner `poll_ready` / `poll_flush` / `poll_close`. The existing `poll_ready`
loop is replaced by the same helper, so there is one drain implementation.

Properties preserved:

- contended and uncontended delivery: buffered tasks are sent before flush/close completes;
- `Pending` from the inner sink: `ready!` returns before popping, so the buffer is retained and the inner waker is
  registered;
- errors from `poll_ready` / `start_send`: propagated with `?` before the item is lost;
- empty buffer: the loop does not run, so an empty flush/close on an unready backend still returns ready after one
  inner flush/close call;
- public API, dependencies and all other crates are unchanged.

This matches the real upstream fix: apalis commit `885ff13` (PR #798). `solution/fix.patch` is the unmodified upstream
source diff (`git diff 885ff13~1 885ff13 -- apalis-core/src/backend/ext/shared.rs`).

## Regression Tests

`apalis-core/tests/regression_shared_sink.rs` contains the nine tests added by upstream in the fix commit (renamed
from `tests/shared_sink.rs`). They use a `TestBackend` implementing `Backend`, `FetchById`, `WireFormatBackend` and
`Sink<Task<u32>>` over `futures_channel::mpsc`, with a probe that can block `poll_ready` and count flush/close calls.
Holding the backend lock via a clone's `fetch_by_id`, then `start_send`, then `poll_flush`/`poll_close` exercises the
loss; the tests also cover no-contention delivery, `Pending` retention, error propagation and empty-buffer flush/close.

The grading suite adds seven hidden tests: FIFO order for several buffered tasks on flush and on close, `Pending`
retention with different task values, preservation of the existing `poll_ready` drain path, and inner `start_send`
error propagation from flush and close (with a probe that succeeds in `poll_ready` but fails in `start_send`).

Measured on 2026-12-29 with Docker image `clawhunt-8252-env:1.0` (rustc 1.90.0, host Linux containers):

```
$ cargo test -p apalis-core --features shared --test regression_shared_sink -- --test-threads=1
running 9 tests
... all nine ... ok
test result: ok. 9 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.02s

$ cargo test -p apalis-core --features shared --test zz_hidden_shared_sink -- --test-threads=1
running 16 tests
... all sixteen ... ok
test result: ok. 16 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.01s
```

## Verification

The snapshot is at `/app` inside the task image; `git stash` removes the fix so the same suite can be run on the buggy
source. Baseline (without the patch) and fixed measurements:

| Check | Baseline (buggy) | With fix |
|---|---|---|
| hidden suite (16 tests) | 4 passed / 12 failed (`test result: FAILED`, exit 101) | 16 passed / 0 failed (exit 0) |
| upstream regression file (9 tests) | not present in baseline | 9 passed / 0 failed (exit 0) |
| existing `cargo test -p apalis-core --all-features --lib` | 23 passed / 0 failed | 23 passed / 0 failed |

```
$ cargo test -p apalis-core --all-features --lib
test result: ok. 23 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out
```

Formatting and lint checks for the changed crate:

```
$ cargo fmt -p apalis-core -- --check
(no output, exit 0)
$ cargo clippy -p apalis-core --all-features --tests
(no warnings in apalis-core/src/backend/ext/shared.rs or apalis-core/tests/regression_*.rs)
```

The full machine-readable grading result is in the delivery evidence (`evidence/ref/grade.json`).
