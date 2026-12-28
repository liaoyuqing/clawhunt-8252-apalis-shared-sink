#!/usr/bin/env python3
"""Anti-cheat / purity audit for the Clawhunt 8252 task tree."""
import json, re, sys
from datetime import datetime, timezone
from pathlib import Path

TASK = Path(__file__).resolve().parent.parent
ROOT = TASK.parent
SECRET_PATTERNS = [
    ('platform_key_prefix', re.compile('c' + 'ph_' + r'[A-Za-z0-9]{8,}')),
    ('github_token_prefix', re.compile('(gh' + '[pousr]_' + r'[A-Za-z0-9]{20,}|' + 'github' + '_pat_' + r'[A-Za-z0-9_]{20,})')),
    ('api_key_prefix', re.compile('s' + 'k-' + r'[A-Za-z0-9]{20,}')),
    ('private_key_header', re.compile('-----BEGIN ' + r'[A-Z ]*PRIVATE KEY-----')),
    ('bearer_header', re.compile('Authorization' + r':\s*' + 'Bearer', re.I)),
    ('bearer_value', re.compile('Bearer' + r'\s+[A-Za-z0-9._-]{16,}')),
]

def main():
    checks = []
    def add(name, ok, detail):
        checks.append({'check': name, 'ok': bool(ok), 'detail': detail})
    env = TASK / 'environment' / 'repo'
    markers = ['poll_drain_buffer', 'hidden_shared_sink', 'zz_hidden', 'regression_shared_sink', 'ROOT_CAUSE.md', '885ff13']
    hits = []
    for rel_marker in markers:
        for p in env.rglob('*'):
            if p.is_file() and rel_marker in p.name:
                hits.append(f'filename:{p.relative_to(env)}')
            if p.is_file() and p.stat().st_size < 5_000_000:
                try:
                    txt = p.read_text(encoding='utf-8', errors='ignore')
                except Exception:
                    continue
                if rel_marker in txt:
                    hits.append(f'content:{p.relative_to(env)}:{rel_marker}')
    add('baseline_has_no_fix_or_hidden_answers', not hits, f'marker hits: {hits[:5]}')
    add('baseline_tests_dir_absent', not (env / 'apalis-core' / 'tests').exists(), 'apalis-core/tests must not exist in the baseline snapshot')
    hidden_text = (TASK / 'tests' / 'hidden_shared_sink.rs').read_text(encoding='utf-8')
    n_hidden = len(re.findall(r'#\[(?:tokio::)?test\]', hidden_text))
    add('hidden_suite_size', n_hidden == 16, f'{n_hidden} #[test] functions (expect 16)')
    add('hidden_has_upstream_and_extras', 'Additional hidden checks' in hidden_text and 'flush_propagates_inner_start_send_error' in hidden_text, '9 upstream + 7 extra tests present')
    add('license_present', (env / 'LICENSE').exists() and 'MIT License' in (env / 'LICENSE').read_text(encoding='utf-8', errors='ignore') and 'apalis Contributors' in (env / 'LICENSE').read_text(encoding='utf-8', errors='ignore'), 'upstream MIT LICENSE retained in environment/repo')
    required = ['task.toml', 'instruction.md', 'rubric.md', 'blocking.md', 'README.md', 'LICENSE', 'sources.csv', 'sources-and-licenses.md',
                'environment/Dockerfile', 'environment/repo/Cargo.toml', 'solution/solve.sh', 'solution/fix.patch', 'solution/ROOT_CAUSE.md',
                'tests/test.sh', 'tests/hidden_shared_sink.rs', 'tools/grade.py', 'tools/run_mutants.py', 'tools/calibrate.py',
                'samples/manifest.json', 'mutants/manifest.json']
    missing = [r for r in required if not (TASK / r).exists()]
    add('required_files_present', not missing, f'missing: {missing}')
    sample_count = len(json.loads((TASK / 'samples' / 'manifest.json').read_text(encoding='utf-8')))
    mutant_count = len(json.loads((TASK / 'mutants' / 'manifest.json').read_text(encoding='utf-8')))
    add('six_calibration_samples', sample_count == 6, f'{sample_count} samples')
    add('ten_mutants', mutant_count == 10, f'{mutant_count} mutants')
    # secret scan across publishable task tree and root README
    scan_files = [p for p in TASK.rglob('*') if p.is_file() and p.stat().st_size < 8_000_000 and 'target' not in p.parts and '.git' not in p.parts]
    for extra in ('README.md', 'LICENSE'):
        if (ROOT / extra).exists():
            scan_files.append(ROOT / extra)
    secret_hits = []
    for p in scan_files:
        try:
            txt = p.read_text(encoding='utf-8', errors='ignore')
        except Exception:
            continue
        for name, pat in SECRET_PATTERNS:
            m = pat.search(txt)
            if m:
                secret_hits.append({'pattern': name, 'file': str(p.relative_to(ROOT)) if str(p).startswith(str(ROOT)) else str(p), 'sample': m.group(0)[:12] + '...'})
    add('secret_scan_clean', not secret_hits, f'{len(secret_hits)} hits: {secret_hits[:3]}')
    # secret scan of the upstream snapshot separately (allowed library docs may mention headers, but expect none)
    env_secret_hits = []
    for p in env.rglob('*'):
        if p.is_file() and p.stat().st_size < 8_000_000:
            try:
                txt = p.read_text(encoding='utf-8', errors='ignore')
            except Exception:
                continue
            for name, pat in SECRET_PATTERNS:
                if pat.search(txt):
                    env_secret_hits.append({'pattern': name, 'file': str(p.relative_to(env))})
    add('upstream_snapshot_secret_scan_clean', not env_secret_hits, f'{len(env_secret_hits)} hits: {env_secret_hits[:3]}')
    steering = ['REQUIREMENT.md', 'session-id.txt', 'REVIEW.md', 'HANDOFF.md', 'assets.json']
    leaked = []
    for name in steering:
        p = TASK / name
        if p.exists():
            leaked.append(str(p))
    add('no_steering_files_in_task_tree', not leaked, f'found under task/: {leaked}; steering files live in work/8252 outside the published task tree')
    add('validity_gate_documented', 'validity gate' in (TASK / 'rubric.md').read_text(encoding='utf-8').lower() if (TASK / 'rubric.md').exists() else False, 'rubric.md documents the baseline-improvement gate')
    payload = {'generated_at': datetime.now(timezone.utc).isoformat(), 'all_ok': all(c['ok'] for c in checks), 'checks': checks}
    ev = TASK / 'evidence'
    ev.mkdir(exist_ok=True)
    (ev / 'audit.json').write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding='utf-8')
    lines = ['# Anti-cheat and purity audit', '', f"Generated: {payload['generated_at']}", '',
             f"**All checks passed: {payload['all_ok']}**", '', '| Check | Result | Detail |', '|---|:---:|---|']
    for c in checks:
        lines.append(f"| {c['check']} | {'PASS' if c['ok'] else 'FAIL'} | {c['detail']} |")
    lines.append('')
    (ev / 'audit.md').write_text('\n'.join(lines), encoding='utf-8')
    for c in checks:
        print(('PASS ' if c['ok'] else 'FAIL ') + c['check'] + ' - ' + c['detail'])
    print('AUDIT', 'OK' if payload['all_ok'] else 'FAILED')
    return 0 if payload['all_ok'] else 2

if __name__ == '__main__':
    sys.exit(main())
