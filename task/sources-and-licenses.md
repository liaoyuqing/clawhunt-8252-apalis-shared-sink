# Sources, provenance and authorization

## 1. Real upstream bug (baseline)

- Project: **apalis** - "simple, extensible multithreaded background processing for Rust".
- Upstream repository: <https://github.com/apalis-dev/apalis>
- Baseline (buggy) commit: `9179240cc8daf300bf2652a17e40e98b2bb624f4` (`refactor(core): simplify tracing macros (#796)`, 2026-10-22, one commit after tag `v1.0.0`).
- Fix commit: `885ff132e72e93e72fe1cc435e74e60f72c6b153` (`fix(core): drain shared sink buffers before flush and close (#798)`, 2026-10-26).
- Upstream license: **MIT** (`Copyright (c) 2020-2025 apalis Contributors`), reproduced verbatim at `environment/repo/LICENSE` in this repository.
- Task-specific source files: `apalis-core/src/backend/ext/shared.rs` (the bug), upstream tests added by the fix (`apalis-core/tests/shared_sink.rs`).
- Snapshot method: `git archive 9179240` (no upstream `.git` history is shipped, so the solver cannot read the future fix commit). The only workspace modification is that the root `README.md` upstream symlink is stored as a plain text file (its content, `apalis/README.md`); no source code was changed.
- The defect is **not fabricated**: upstream PR #798 fixed exactly the missing buffer drain in `poll_flush`/`poll_close`; the task's hidden suite starts from the nine tests upstream added in that commit.

## 2. What this task adds (original work)

- Seven extra hidden tests (FIFO order for multiple buffered tasks, Pending retention with varied values, preservation of the `poll_ready` drain path, and propagation of inner `start_send` errors from flush and close) in `tests/hidden_shared_sink.rs`; the upstream nine tests are kept verbatim above them.
- `tools/grade.py` (four-dimension grader), `tools/calibrate.py`, six calibration samples, ten mutants derived from the fix, `tools/run_mutants.py`, `rubric.md`, `blocking.md`, `instruction.md`, `environment/Dockerfile`, `tests/test.sh`, evidence logs and the reference `ROOT_CAUSE.md`.
- All original work is released under MIT (see `LICENSE`).

## 3. Source traceability checks

```
git clone https://github.com/apalis-dev/apalis /tmp/apalis
git -C /tmp/apalis show 9179240:apalis-core/src/backend/ext/shared.rs   # baseline source
git -C /tmp/apalis show 885ff13 --stat                                  # real fix + upstream tests
git -C /tmp/apalis diff 9179240 885ff13 -- apalis-core/src/backend/ext/shared.rs   # = solution/fix.patch
git -C /tmp/apalis show 885ff13:apalis-core/tests/shared_sink.rs        # = first 9 hidden tests
```

## 4. Dependencies and licenses

`environment/repo/` is the complete upstream workspace including its `Cargo.lock` (unmodified). Direct dependencies of
`apalis-core` and their declared licenses (read from the crates' own `Cargo.toml` metadata) are listed in `sources.csv`;
transitive crates are pinned by `Cargo.lock` and retain their own licenses (MIT, Apache-2.0, BSD-3-Clause and similar
OSI-approved terms). Nothing is vendored into this repository: crates are fetched from crates.io at image build time.
The task image is the official `rust:1.90-bookworm` image (digest recorded in `sources.csv`), pulled from Docker Hub;
it is not redistributed here. Rust itself is dual-licensed MIT OR Apache-2.0.

Why Rust 1.90 and not the workspace MSRV 1.85: the upstream `Cargo.lock` resolves `uuid 1.28.0` (requires rustc 1.89)
and `hdrhistogram 7.6.0` (requires 1.88). Rather than modifying the upstream lockfile, the environment pins a toolchain
that satisfies it. The source tree remains byte-identical to upstream at `9179240`.

## 5. Data, privacy and credentials

- No real production data, customer data, personal data or paid third-party content is used.
- The bug reproduces fully in memory (`Shared<B>` with a test `Sink` backed by `futures_channel::mpsc`); no database,
  network service, account or credential is needed, and the task container runs with no network access.
- No API keys, tokens, passwords or authorization headers are present in the task tree or in this repository.
- The repository contains no Clawhunt platform material beyond the task itself; order metadata, session ids and
  review files stay outside the published tree.

## 6. Authorization statement

The upstream apalis code and the fix diff are MIT-licensed. The MIT license grants the right to use, copy, modify,
merge, publish, distribute, sublicense and sell copies of the software, without restriction on fields of endeavor.
On that basis the delivered task (source snapshot, reference fix, tests, grader, rubric, reports and evidence) may be
used for **AI model training, fine-tuning, evaluation and benchmarking**, may be **modified/adapted**, and may be
redistributed, provided the copyright and permission notices are retained. This statement is made by the task author
(Northwind Delivery) for the original contributions and reflects the upstream MIT terms for upstream material.
