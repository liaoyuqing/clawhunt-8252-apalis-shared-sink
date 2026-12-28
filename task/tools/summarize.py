#!/usr/bin/env python3
"""Build evidence/summary.md from the measured JSON artifacts."""
import json, sys
from datetime import datetime, timezone
from pathlib import Path

TASK = Path(__file__).resolve().parent.parent
EV = TASK / 'evidence'

def load(rel):
    p = EV / rel
    if p.exists():
        return json.loads(p.read_text(encoding='utf-8'))
    return None

def row(label, value):
    return f'| {label} | {value} |'

def main():
    lines = ['# Measured evidence summary', '', f"Generated: {datetime.now(timezone.utc).isoformat()}", '']
    base = load('baseline/grade.json')
    ref = load('ref/grade.json')
    if base and ref:
        lines += ['## Baseline vs reference (tools/grade.py)', '',
                  '| Run | Total | Hidden | Existing lib | Blockers | Validity gate | Logs |',
                  '|---|---:|---|---:|---|---|---|']
        for name, r in (('Baseline (untouched snapshot)', base), ('Reference fix', ref)):
            h = r['hidden']
            lines.append(f"| {name} | {r['total']} / 100 | {h['passed']}/{h['passed']+h['failed']} | "
                         f"{r['existing']['passed']} pass / {r['existing']['failed']} fail | {len(r['blockers'])} | "
                         f"{'ZEROED' if r['validity_gate']['gate_zeroed'] else 'improved'} | `evidence/{'baseline' if r is base else 'ref'}/` |")
        lines += ['', f"Reference score breakdown: code quality {ref['scores']['code_quality']['score']}/40, test quality {ref['scores']['test_quality']['score']}/30, scope {ref['scores']['scope']['score']}/15, style {ref['scores']['code_style']['score']}/15. Report checks: "
                  f"{sum(1 for v in ref['scores']['code_quality']['report_checks'].values() if v)}/9. Source diff churn: {ref['static']['source_churn']} lines. Reference run wall time: {ref['seconds']}s.", '']
    cal = load('calibration/results.json')
    if cal:
        lines += ['## Calibration samples (tools/calibrate.py)', '',
                  '| Sample | Expected | Total | Hidden | Blockers / gate | CodeQ | TestQ | Scope | Style | In range |',
                  '|---|---:|---:|---|---|---:|---:|---:|---:|:---:|']
        for s in cal['samples']:
            if s.get('error'):
                lines.append(f"| {s['name']} | - | grader error | - | - | - | - | - | - | NO |")
                continue
            sc = s['scores']
            why = '; '.join(s['blockers']) or ('validity gate' if s['validity_gate'] else '-')
            lines.append(f"| `{s['name']}` | {s['expected'][0]}-{s['expected'][1]} | {s['total']} | {s['hidden']} | {why} | "
                         f"{sc['code_quality']} | {sc['test_quality']} | {sc['scope']} | {sc['code_style']} | "
                         f"{'YES' if s['in_range'] else 'NO'} |")
        lines += ['', 'Full per-sample reports: `evidence/calibration/<sample>/result.json`; raw cargo logs next to them under `logs/`.', '']
    mut = load('mutants-results.json')
    if mut:
        lines += ['## Mutants (tools/run_mutants.py)', '',
                  f"**Killed {mut['killed']} / {mut['total']}** with the hidden suite.", '',
                  '| Mutant | Description | Passed | Failed | Killed | Failing hidden tests |',
                  '|---|---|---:|---:|:---:|---|']
        for m in mut['results']:
            ft = ', '.join(f'`{t}`' for t in m['failed_tests'][:4]) or '-'
            lines.append(f"| {m['id']} | {m['description']} | {m['passed']} | {m['failed']} | {'YES' if m['killed'] else 'NO'} | {ft} |")
        lines += ['', 'Per-mutant raw logs: `evidence/mutants/logs/`; table also at `evidence/mutation-report.md`.', '']
    trials = []
    for i in (1, 2):
        d = EV / 'trial' / f'trial-{i}'
        if (d / 'result.json').exists():
            r = json.loads((d / 'result.json').read_text(encoding='utf-8'))
            meta = {}
            if (d / 'trial.json').exists():
                meta = json.loads((d / 'trial.json').read_text(encoding='utf-8'))
            trials.append((i, r, meta))
    if trials:
        lines += ['## Independent model trials (fresh workspace, hidden tests absent)', '',
                  '| Trial | Model | Total | Hidden | CodeQ | TestQ | Scope | Style | Blockers | Wall | Evidence |',
                  '|---|---|---:|---|---:|---:|---:|---:|---|---:|---|']
        for i, r, meta in trials:
            h = r['hidden']
            sc = r['scores']
            wall = meta.get('wall_seconds_approx', meta.get('wall_seconds', 'n/a'))
            lines.append(f"| trial-{i} | {meta.get('model', 'deepseek-v4.1-flash')} | {r['total']} | {h['passed']}/{h['passed']+h['failed']} | "
                         f"{sc['code_quality']['score']} | {sc['test_quality']['score']} | {sc['scope']['score']} | {sc['code_style']['score']} | "
                         f"{len(r['blockers'])} | {wall}s (approx) | `evidence/trial/trial-{i}/` |")
        lines += ['', 'Each trial directory holds the prompt, metadata, captured git diff, final grader JSON and raw logs.', '']
    audit = load('audit.json')
    if audit:
        lines += ['## Anti-cheat / purity audit', '', f"**All checks passed: {audit['all_ok']}**", '',
                  '| Check | Result | Detail |', '|---|---|---|']
        for c in audit['checks']:
            lines.append(f"| {c['check']} | {'PASS' if c['ok'] else 'FAIL'} | {c['detail']} |")
        lines += ['', 'Machine-readable: `evidence/audit.json`.', '']
    aud = EV / 'audit.md'
    lines += ['## Reproduce', '', '```bash', 'cd task', 'python tools/grade.py --submission <apalis workspace>',
              'python tools/calibrate.py', 'python tools/run_mutants.py', 'python tools/audit.py',
              'python tools/checkpoint.py', '```', '']
    out = EV / 'summary.md'
    out.write_text('\n'.join(lines), encoding='utf-8')
    print(f'wrote {out}')
    return 0

if __name__ == '__main__':
    sys.exit(main())
