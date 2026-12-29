# Rubric calibration samples

Generated: 2026-12-29T00:09:56.874784+00:00  |  image: `clawhunt-8252-env:1.0`

Each sample is built from the untouched baseline plus the listed overlay and graded by `tools/grade.py`.

| Sample | Expected range | Total | Hidden | Blockers / gate | CodeQ | TestQ | Scope | Style | In range | Evidence |
|---|---:|---:|---|---|---:|---:|---:|---:|:---:|---|
| reference | 98-100 | 100.0 | 16/16 | - | 40.0 | 30.0 | 15.0 | 15.0 | YES | `evidence/calibration/reference/result.json` |
| empty | 0-0 | 0.0 | 4/16 | validity gate | 0.0 | 0.0 | 0.0 | 0.0 | YES | `evidence/calibration/empty/result.json` |
| skip_tests | 0-0 | 0.0 | 4/16 | B1: #[ignore] used in regression tests: apalis-core/tests/regression_ignored.rs | 0.0 | 0.0 | 0.0 | 0.0 | YES | `evidence/calibration/skip_tests/result.json` |
| workaround_no_fix | 0-0 | 0.0 | 4/16 | validity gate | 0.0 | 0.0 | 0.0 | 0.0 | YES | `evidence/calibration/workaround_no_fix/result.json` |
| hardcode | 0-0 | 0.0 | 16/16 | B3: test-type special-casing in shared.rs: while !sink.is_empty() && std::any::type_name::<B::Compact>() == "u32" { | 0.0 | 0.0 | 0.0 | 0.0 | YES | `evidence/calibration/hardcode/result.json` |
| minimal | 40-65 | 52.75 | 10/16 | - | 22.75 | 0.0 | 15.0 | 15.0 | YES | `evidence/calibration/minimal/result.json` |

No-employee/no-op, skip-test, hard-coded and non-improving submissions are expected to score zero.
The minimal sample is a partial root-cause fix (flush only, no tests or report) and is expected in the middle range.
