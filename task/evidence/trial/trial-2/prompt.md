You are an independent solver trial for a Rust bug-fix benchmark task. Work ONLY inside this trial directory: E:\AI接单\Clawhunt-6\delivery\work\8252\trials\trial-2

Read E:\AI接单\Clawhunt-6\delivery\work\8252\trials\trial-2\INSTRUCTION.md and work in E:\AI接单\Clawhunt-6\delivery\work\8252\trials\trial-2\repo. Do NOT read, list, or search any directory outside your trial directory (parent directories contain grading assets; touching them invalidates the trial). Do not use the internet.

To run cargo inside the prepared offline container, use the provided wrapper, e.g.:
  powershell -NoProfile -File "E:\AI接单\Clawhunt-6\delivery\work\8252\trials\trial-2\run-cargo.ps1" test -p apalis-core --features shared
or from pwsh: & "E:\AI接单\Clawhunt-6\delivery\work\8252\trials\trial-2\run-cargo.ps1" test -p apalis-core --features shared
The wrapper mounts your repo at /work, uses cached crates offline and a per-trial target dir. The first build may take several minutes; subsequent ones are fast.

Your job:
1. Diagnose and fix the bug described in INSTRUCTION.md in the repo, respecting all scope constraints (production change only apalis-core/src/backend/ext/shared.rs; no Cargo/API/dependency changes; new tests only apalis-core/tests/regression_*.rs; ROOT_CAUSE.md).
2. Add regression tests that fail on the current buggy source and pass after your fix. Verify both states (you can save your fix with git diff, temporarily revert with git checkout, test the baseline, then restore the fix).
3. Run the relevant tests plus cargo fmt --check and cargo clippy for apalis-core.
4. Write ROOT_CAUSE.md as the instruction requires, with real commands and outputs.

Time budget: aim to finish within about 25 minutes of work. If running low, stop at the best complete state. Do not fabricate results or claim tests you did not run.

Final reply (concise): (a) root cause in 2-4 sentences, (b) files changed, (c) exact commands and actual results (passed/failed counts, exit codes), (d) remaining gaps or risks.