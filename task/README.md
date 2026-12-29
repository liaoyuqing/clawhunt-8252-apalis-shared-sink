# apalis Shared-sink data-loss task (Harbor-style, real upstream bug)

A bug-fixing benchmark task built from a **real** defect in the open-source Rust job framework
[apalis](https://github.com/apalis-dev/apalis). It uses the upstream repository at commit
`9179240` (the parent of the fix) and the real fix from commit `885ff13` (PR #798); both are MIT licensed.

## The task

`apalis-core`'s `Shared<B>` backend adapter lets several worker handles share one inner backend behind a mutex.
`Sink::start_send` buffers a task locally when another handle holds the lock. Upstream bug: `poll_flush` and
`poll_close` forward straight to the inner backend and never drain that local buffer, so a task that
`start_send` accepted is silently lost. The solver must locate the root cause, fix it with the public API
unchanged, add integration regression tests that fail on the baseline, and write `ROOT_CAUSE.md`.

Real reference fix (source portion, unmodified): `solution/fix.patch` = `git diff 885ff13~1 885ff13 -- apalis-core/src/backend/ext/shared.rs`.
Reference tests: upstream `apalis-core/tests/shared_sink.rs` renamed to `apalis-core/tests/regression_shared_sink.rs`.

## Layout

| Path | Purpose |
|---|---|
| `task.toml` | Harbor metadata (schema 1.4, Rust 1.90 image, no-network runtime) |
| `instruction.md` | Solver-facing task statement (symptom, required outcome, scope, grading) |
| `environment/Dockerfile` | `rust:1.90-bookworm`, baseline workspace at `/app`, baseline git commit, pre-compiled deps |
| `environment/repo/` | Upstream snapshot at `9179240` including the upstream `LICENSE` |
| `solution/solve.sh` | Applies the real fix, installs regression tests and the reference report |
| `solution/fix.patch` | Unmodified upstream source diff |
| `solution/ROOT_CAUSE.md` | Reference root-cause report |
| `tests/test.sh` | Harbor verifier entry point; writes `/logs/verifier/reward.txt` |
| `tests/hidden_shared_sink.rs` | 9 upstream regression tests + 7 extra hidden tests (16 total) |
| `tools/grade.py` | Four-dimension grader (40/30/15/15) with blocking criteria and validity gate |
| `tools/calibrate.py`, `samples/` | Six calibration samples and their expected score ranges |
| `tools/make_mutants.py`, `tools/run_mutants.py`, `mutants/` | 10 flawed-fix mutants and the mutation run evidence |
| `rubric.md`, `blocking.md` | Scoring rubric and blocking criteria |
| `sources.csv`, `sources-and-licenses.md` | Provenance and license/authorization statement |
| `evidence/` | Real logs: builds, grading, calibration, mutants, model trial, anti-cheat |

## Quick start (host with Docker, Linux containers)

```bash
cd task
docker build -t clawhunt-8252-env:1.0 environment

# Harbor-style verifier run on a disposable copy of the baseline workspace
cp -r environment/repo /tmp/apalis-work
mkdir -p evidence/harbor-ref
docker run --rm --network none \
  -v /tmp/apalis-work:/app \
  -v "$PWD/solution:/solution:ro" -v "$PWD/tests:/tests:ro" -v "$PWD/evidence/harbor-ref:/logs" \
  clawhunt-8252-env:1.0 bash -c 'bash /solution/solve.sh && bash /tests/test.sh'
# expected: hidden 16/16, existing 23/23, /logs/verifier/reward.txt = 1
(Run the same without solve.sh on a fresh copy to see 4/16 and reward 0.)

# four-dimension grader (submission = a full copy of the apalis workspace)
python tools/grade.py --submission /path/to/submission --json evidence/ref/grade.json
python tools/calibrate.py            # six samples, writes evidence/calibration/
python tools/run_mutants.py          # ten mutants, writes evidence/mutants-results.json + mutation-report.md
python tools/audit.py                # anti-cheat / purity audit
python tools/checkpoint.py           # evidence-based milestones M0-M5
```

`grade.py` needs Docker and the `rust:1.90-bookworm` image (pulled on first use); cargo/target caches are kept
in `--cache-dir` (default: system temp dir) so repeated grading is fast. It exits 0 for PASS (score >= 85, no
blockers, improved over baseline), 2 for a scored-but-failing submission, 1 for grader errors.

## Results (real measurements; see `evidence/` and the delivery REVIEW.md)

See `evidence/summary.md` for the measured table (hidden baseline vs reference, existing suite, mutation kill
counts, calibration scores, model trial and anti-cheat checks).

## Harbor deviations (honest notes)

- The task targets Harbor schema 1.4 and provides `tests/test.sh` -> `/logs/verifier/reward.txt`; Harbor CLI was
  not available on the authoring host, so `environment/Dockerfile` + `tests/test.sh` were verified with plain
  Docker instead. `tools/grade.py` is an additional, richer scorer for the four rubric dimensions.
- Reference tests are the upstream tests renamed to match this task's `regression_*.rs` convention; the extra
  5 hidden tests and the reference `ROOT_CAUSE.md` are original work.
- The upstream workspace declares MSRV 1.85, but its lockfile pins `uuid 1.28` (needs 1.89) and
  `hdrhistogram 7.6` (needs 1.88); the image is therefore pinned to `rust:1.90-bookworm`. The lockfile is
  unmodified.
- No real production data, personal data, credentials or paid content are used; the bug and its tests run
  entirely in memory.
- The upstream `--lib` suite has one timing-sensitive test (`monitor::tests::test_monitor_run`) that was observed
  to fail once under heavy parallel load. `tools/grade.py` and `tests/test.sh` retry the existing-suite run once
  before counting a failure.
