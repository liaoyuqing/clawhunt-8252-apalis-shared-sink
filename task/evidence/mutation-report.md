# Mutation report - hidden behavioural suite

Generated: 2026-12-28T23:36:10.335700+00:00  |  image: `clawhunt-8252-env:1.0`

**Killed 10 / 10**

| Mutant | Description | Hidden passed | Hidden failed | Killed | Failing hidden tests | Log |
|---|---|---:|---:|:---:|---|---|
| M01_flush_only | poll_close reverted to baseline (buffer not drained on close) | 10 | 6 | YES | `close_delivers_task_buffered_during_contention`, `close_drains_multiple_buffered_tasks_in_fifo_order`, `close_preserves_buffer_while_backend_is_pending`, `close_propagates_buffer_drain_error`, `close_propagates_inner_start_send_error`, `close_retains_buffered_tasks_while_backend_pending` | `M01_flush_only.log` |
| M02_close_only | poll_flush reverted to baseline (buffer not drained on flush) | 10 | 6 | YES | `flush_delivers_task_buffered_during_contention`, `flush_drains_multiple_buffered_tasks_in_fifo_order`, `flush_preserves_buffer_while_backend_is_pending`, `flush_propagates_buffer_drain_error`, `flush_propagates_inner_start_send_error`, `flush_retains_buffered_tasks_while_backend_pending` | `M02_close_only.log` |
| M03_drop_on_pending | drains but clears the buffer when the inner sink is Pending/errors | 12 | 4 | YES | `close_preserves_buffer_while_backend_is_pending`, `close_retains_buffered_tasks_while_backend_pending`, `flush_preserves_buffer_while_backend_is_pending`, `flush_retains_buffered_tasks_while_backend_pending` | `M03_drop_on_pending.log` |
| M04_lifo_order | drains with pop_back, delivering buffered tasks in reverse order | 12 | 4 | YES | `close_drains_multiple_buffered_tasks_in_fifo_order`, `close_retains_buffered_tasks_while_backend_pending`, `flush_drains_multiple_buffered_tasks_in_fifo_order`, `flush_retains_buffered_tasks_while_backend_pending` | `M04_lifo_order.log` |
| M05_single_item | drains at most one buffered task per flush/close call | 12 | 4 | YES | `close_drains_multiple_buffered_tasks_in_fifo_order`, `close_retains_buffered_tasks_while_backend_pending`, `flush_drains_multiple_buffered_tasks_in_fifo_order`, `flush_retains_buffered_tasks_while_backend_pending` | `M05_single_item.log` |
| M06_ignore_send_error | ignores start_send errors while draining (reports success) | 14 | 2 | YES | `close_propagates_inner_start_send_error`, `flush_propagates_inner_start_send_error` | `M06_ignore_send_error.log` |
| M07_ignore_ready_error | ignores poll_ready errors and Pending while draining | 10 | 6 | YES | `close_preserves_buffer_while_backend_is_pending`, `close_propagates_buffer_drain_error`, `close_retains_buffered_tasks_while_backend_pending`, `flush_preserves_buffer_while_backend_is_pending`, `flush_propagates_buffer_drain_error`, `flush_retains_buffered_tasks_while_backend_pending` | `M07_ignore_ready_error.log` |
| M08_always_probe | probes backend readiness even when the local buffer is empty | 15 | 1 | YES | `empty_flush_and_close_do_not_require_backend_readiness` | `M08_always_probe.log` |
| M09_drop_buffer | flush/close clear the local buffer without sending it | 9 | 7 | YES | `flush_delivers_task_buffered_during_contention`, `flush_drains_multiple_buffered_tasks_in_fifo_order`, `flush_preserves_buffer_while_backend_is_pending`, `flush_propagates_buffer_drain_error`, `flush_propagates_inner_start_send_error`, `flush_retains_buffered_tasks_while_backend_pending` | `M09_drop_buffer.log` |
| M10_no_poll_ready_drain | poll_ready no longer drains previously buffered tasks | 15 | 1 | YES | `poll_ready_flushes_previously_buffered_task` | `M10_no_poll_ready_drain.log` |

A mutant is killed when the hidden suite exits non-zero with at least one failing test.
All logs are raw cargo output captured by `tools/run_mutants.py`.
