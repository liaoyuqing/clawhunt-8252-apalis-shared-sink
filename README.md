# Clawhunt 8252 - real upstream apalis bug-fix task (Harbor-style)

A benchmark task for **Bug Fixing**: complex root-cause analysis and a complete fix, built on a **real** defect in
the open-source Rust job framework [apalis](https://github.com/apalis-dev/apalis) (MIT).

- Buggy baseline commit: `9179240` (parent of the upstream fix; one commit after tag `v1.0.0`).
- Real upstream fix: `885ff13` - *fix(core): drain shared sink buffers before flush and close (#798)*.
- Licensed under MIT; the upstream `LICENSE` is retained at `task/environment/repo/LICENSE`.

The task: `Shared<B>`'s `Sink::start_send` buffers a task locally when another clone holds the inner backend, but
`poll_flush`/`poll_close` never drained that buffer, so accepted tasks were silently lost under contention. The solver
must diagnose the bug, fix it without changing the public API, add regression tests that fail on the baseline and pass
with the fix, and write `ROOT_CAUSE.md`.

## Layout

| Path | Contents |
|---|---|
| `task/` | Complete task: `task.toml`, `instruction.md`, `environment/Dockerfile` + `environment/repo/`, `solution/`, `tests/`, `tools/`, `samples/`, `mutants/`, `evidence/`, `rubric.md`, `blocking.md`, `sources.csv`, `sources-and-licenses.md`, `LICENSE` |
| `task/tools/grade.py` | Four-dimension scorer (code quality 40, test quality 30, change scope 15, code style 15) + blocking criteria + validity gate |
| `task/evidence/` | Real logs and JSON: baseline/reference grades, 6 calibration samples, 10-mutant matrix, 2 model trials, anti-cheat audit, Harbor verifier run |
| `task/solution/` | Real upstream fix diff (`fix.patch`), upstream regression tests, reference `ROOT_CAUSE.md`, `solve.sh` |
| `task/tests/hidden_shared_sink.rs` | Hidden suite: 9 upstream tests + 7 original tests = 16 |

## Headline results (all measured; see `task/evidence/summary.md`)

| Check | Result |
|---|---|
| Hidden suite on untouched baseline | 4 / 16 passed, 12 failed (`test result: FAILED`, exit 101) |
| Hidden suite on reference fix | 16 / 16 passed (exit 0) |
| Existing `apalis-core` unit tests | 23 / 23 passed on baseline and reference |
| Reference `tools/grade.py` score | 100 / 100 PASS (no blockers) |
| Calibration samples | reference 100; empty 0; skip_tests 0 (B1); workaround_no_fix 0 (validity gate); hardcode 0 (B3); minimal 52.75 |
| Mutation testing | 10 / 10 mutants killed by the hidden suite |
| Independent model trials | 2 trials with deepseek-v4.1-flash; trial-1 and trial-2 both scored 100 / 100 (hidden 16/16) |
| Anti-cheat audit | all checks pass; 0 secret hits; baseline contains no fix/hidden-test markers |
| Harbor `tests/test.sh` | reference: hidden 16/16, existing 23/23, reward 1; baseline: hidden 4/16, reward 0 |

## Important - evaluation isolation

This repository is the **review/delivery** package and therefore contains the solution, hidden tests, grader, rubric
and evidence. For **formal evaluation, mount/expose only the solver workspace** - build `task/environment/Dockerfile`
(which copies `task/environment/repo` to `/app`) and give the solver only `/app` plus `instruction.md`. Never place
`task/solution/`, `task/tests/`, `task/evidence/`, `task/tools/`, `task/samples/`, `task/mutants/`, `rubric.md` or
`blocking.md` in the solver container.

## Reproduce

```bash
cd task
docker build -t clawhunt-8252-env:1.0 environment

# baseline and reference grade (Docker + Python 3.10+)
python tools/grade.py --submission environment/repo --json evidence/baseline/grade.json
cp -r environment/repo /tmp/apalis-ref
(cd /tmp/apalis-ref && git apply /path/to/task/solution/fix.patch)
cp solution/regression_shared_sink.rs /tmp/apalis-ref/apalis-core/tests/regression_shared_sink.rs
cp solution/ROOT_CAUSE.md /tmp/apalis-ref/ROOT_CAUSE.md
python tools/grade.py --submission /tmp/apalis-ref --json evidence/ref/grade.json

python tools/calibrate.py       # 6 calibration samples
python tools/run_mutants.py     # 10 mutants
python tools/audit.py           # anti-cheat / purity audit
python tools/checkpoint.py      # evidence-based checkpoints M0-M5
```

`task/README.md` has the full command reference and honest Harbor deviations; `task/rubric.md` and `task/blocking.md`
define the scoring; `task/sources.csv` and `task/sources-and-licenses.md` give provenance and the authorization
statement (AI training, evaluation, modification and redistribution permitted under MIT).

## Notes and honest deviations

- The upstream workspace declares MSRV 1.85, but its lockfile pins crates requiring Rust 1.88/1.89, so the task image
  is `rust:1.90-bookworm`; the upstream `Cargo.lock` and source tree are unmodified.
- Harbor CLI was not available on the authoring host; `environment/Dockerfile`, `tests/test.sh` (reward file) and
  `tools/grade.py` were verified with plain Docker (Linux containers).
- The only available model route for trials was `deepseek-v4.1-flash`; both trials solved the task fully, so these
  results do not calibrate difficulty against flagship models.
- The upstream `--lib` suite has one timing-sensitive test (`monitor::tests::test_monitor_run`) that was observed
  to fail once in a probe under heavy load. `tools/grade.py` and `tests/test.sh` retry the existing-suite run once
  before counting a failure; the task snapshot is otherwise unmodified.
- Token usage of the trial agents is not exposed by the runtime and is recorded as `not_exposed`.
- No real production data, personal data, credentials or paid content are used; the defect reproduces in memory.
