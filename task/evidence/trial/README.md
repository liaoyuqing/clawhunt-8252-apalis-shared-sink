# Independent model trials

Two independent attempts were run on the task's solver-facing instruction using the only model route exposed by
this environment: **deepseek-v4.1-flash** (provider `opencode2738215720`) through the DSH subagent runtime.
Each trial received a fresh workspace containing only the baseline apalis workspace, `INSTRUCTION.md` and a
`run-cargo.ps1` wrapper around the task image. The hidden suite, reference solution, rubric, grader and evidence were
not placed in the trial workspaces, and the agents were instructed not to read outside their trial directory or to
use the internet.

| Trial | Model | Finished (UTC, approx) | Wall (approx) | Self-reported verification |
|---|---|---|---:|---|
| trial-1 | deepseek-v4.1-flash | 2026-12-28T22:12:30Z | 2525 s | 7 regression tests (5 fail on baseline); all-features 23+7+64 pass; fmt clean; clippy pre-existing only |
| trial-2 | deepseek-v4.1-flash | 2026-12-28T22:07:30Z | 2225 s | 10 regression tests (8 fail on baseline); all-features 23+10+64 pass; fmt clean; clippy pre-existing only |

Wall times include an initial environment problem in the trial wrapper (a host CARGO_HOME override with an incomplete
offline cache) and the pause until the wrapper was fixed; they are therefore upper bounds. Token usage is not exposed
by the subagent runtime (`not_exposed`) and was not estimated. Exact prompts, responses, captured diffs and the
delivery grader's own results are in each `trial-N/` directory: `prompt.md`, `response.md`, `diff.patch`,
`trial.json`, `result.json`, `logs/`.

The delivery grader re-ran the full hidden suite, existing suite, regression-test effectiveness checks, scope and style
checks on the untouched final trial repositories; see each `result.json` for the authoritative score. The trials are
real attempts by a capable but non-flagship model; no flagship vendor model route was available in this environment.
