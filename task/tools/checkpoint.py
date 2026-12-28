#!/usr/bin/env python3
"""Milestone checkpoints for the Clawhunt 8252 delivery (evidence-based, no Docker)."""
import json, re, sys
from pathlib import Path

TASK = Path(__file__).resolve().parent.parent
EV = TASK / 'evidence'

def load(rel):
    p = EV / rel
    if not p.exists():
        return None
    return json.loads(p.read_text(encoding='utf-8'))

def m0():
    req = ['task.toml', 'instruction.md', 'rubric.md', 'blocking.md', 'environment/Dockerfile', 'environment/repo/Cargo.toml',
           'solution/solve.sh', 'solution/fix.patch', 'solution/ROOT_CAUSE.md', 'tests/test.sh', 'tests/hidden_shared_sink.rs',
           'tools/grade.py', 'samples/manifest.json', 'mutants/manifest.json', 'sources.csv', 'sources-and-licenses.md']
    missing = [r for r in req if not (TASK / r).exists()]
    hidden = (TASK / 'tests' / 'hidden_shared_sink.rs').read_text(encoding='utf-8')
    ntests = len(re.findall(r'#\[(?:tokio::)?test\]', hidden))
    base_shared = (TASK / 'environment/repo/apalis-core/src/backend/ext/shared.rs').read_text(encoding='utf-8')
    ok = (not missing) and ntests == 16 and 'poll_drain_buffer' not in base_shared
    return ok, f'required files missing={missing}, hidden tests={ntests}, baseline has no poll_drain_buffer'

def m1():
    rep = load('baseline/grade.json')
    if not rep:
        return False, 'evidence/baseline/grade.json missing'
    h = rep['hidden']
    ok = rep['total'] == 0 and h['passed'] == 4 and h['failed'] == 12 and rep['existing']['passed'] == 23 and rep['existing']['failed'] == 0
    return ok, f"baseline total={rep['total']}, hidden={h['passed']}/{h['passed']+h['failed']}, existing={rep['existing']['passed']} pass"

def m2():
    rep = load('ref/grade.json')
    if not rep:
        return False, 'evidence/ref/grade.json missing'
    h = rep['hidden']
    ok = (not rep['blockers']) and h['passed'] == 16 and h['failed'] == 0 and rep['total'] >= 98
    return ok, f"reference total={rep['total']}, hidden={h['passed']}/{h['passed']+h['failed']}, blockers={len(rep['blockers'])}"

def m3():
    cal = load('calibration/results.json')
    if not cal:
        return False, 'evidence/calibration/results.json missing'
    samples = cal['samples']
    ok = len(samples) == 6 and all(s.get('in_range') for s in samples)
    return ok, 'samples=' + ', '.join(f"{s['name']}={s.get('total')}" for s in samples)

def m4():
    mut = load('mutants-results.json')
    if not mut:
        return False, 'evidence/mutants-results.json missing'
    ok = mut['total'] == 10 and mut['killed'] == 10
    return ok, f"mutants killed={mut['killed']}/{mut['total']}"

def m5():
    trial_ok = all((EV / 'trial' / f'trial-{i}' / 'result.json').exists() for i in (1, 2))
    audit = load('audit.json')
    ok = trial_ok and audit is not None and audit.get('all_ok') is True
    return ok, f'trial-1/trial-2 results={trial_ok}, audit_ok={None if audit is None else audit.get("all_ok")}'

CHECKS = {'M0': m0, 'M1': m1, 'M2': m2, 'M3': m3, 'M4': m4, 'M5': m5}

def main():
    wanted = sys.argv[1:] or list(CHECKS)
    all_ok = True
    for name in wanted:
        fn = CHECKS.get(name)
        if not fn:
            print(f'{name} UNKNOWN')
            all_ok = False
            continue
        ok, detail = fn()
        print(f"{name} {'PASS' if ok else 'FAIL'}: {detail}")
        all_ok = all_ok and ok
    return 0 if all_ok else 2

if __name__ == '__main__':
    sys.exit(main())
