#!/usr/bin/env python3
"""Build the six calibration samples from overlays and grade each with tools/grade.py."""
import argparse, json, shutil, subprocess, sys, time
from datetime import datetime, timezone
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import grade as G

TASK = Path(__file__).resolve().parent.parent

def build_sample(spec, dst):
    G.copy_clean(G.BASE_DIR, dst)
    for op in spec.get('ops', []):
        kind = op['type']
        if kind == 'patch':
            subprocess.run(['git', 'apply', '--whitespace=nowarn', str(TASK / op['path'])], cwd=dst, check=True)
        elif kind == 'copy':
            target = dst / op['to']
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(TASK / op['from'], target)
        elif kind == 'write':
            target = dst / op['path']
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(op['content'], encoding='utf-8', newline='\n')
        elif kind == 'delete':
            target = dst / op['path']
            if target.exists():
                target.unlink()
        else:
            raise SystemExit('unknown op: ' + kind)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--cache-dir', default=None)
    ap.add_argument('--image', default=G.DEFAULT_IMAGE)
    ap.add_argument('--name', default='')
    ap.add_argument('--keep-temp', action='store_true')
    args = ap.parse_args()
    cache = Path(args.cache_dir) if args.cache_dir else Path.home() / '.cache' / 'clawhunt-8252-grade'
    cache.mkdir(parents=True, exist_ok=True)
    manifest_all = json.loads((TASK / 'samples' / 'manifest.json').read_text(encoding='utf-8'))
    manifest = manifest_all
    if args.name:
        manifest = [m for m in manifest_all if m['name'] == args.name]
    stamp = datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')
    tmp_root = cache / 'tmp' / f'samples-{stamp}'
    tmp_root.mkdir(parents=True, exist_ok=True)
    ev_root = TASK / 'evidence' / 'calibration'
    results = []
    for spec in manifest:
        name = spec['name']
        ev = ev_root / name
        if ev.exists():
            shutil.rmtree(ev)
        ev.mkdir(parents=True)
        dst = tmp_root / name
        build_sample(spec, dst)
        cmd = [sys.executable, str(TASK / 'tools' / 'grade.py'), '--submission', str(dst),
               '--cache-dir', str(cache), '--image', args.image,
               '--json', str(ev / 'result.json'), '--logs-dir', str(ev / 'logs')]
        t0 = time.time()
        p = subprocess.run(cmd, capture_output=True, text=True, encoding='utf-8', errors='replace')
        (ev / 'grade.stdout.log').write_text((p.stdout or '') + (p.stderr or ''), encoding='utf-8')
        wall = round(time.time() - t0, 1)
        if not (ev / 'result.json').exists():
            print(f'{name}: GRADER ERROR exit={p.returncode}: {(p.stderr or p.stdout)[-400:]}')
            results.append({'name': name, 'error': True, 'exit': p.returncode, 'wall_seconds': wall})
            continue
        rep = json.loads((ev / 'result.json').read_text(encoding='utf-8'))
        lo, hi = spec['expected']
        total = rep['total']
        rec = {
            'name': name, 'description': spec['description'], 'expected': [lo, hi],
            'in_range': bool(lo <= total <= hi), 'total': total, 'passed': rep['passed'],
            'hidden': f"{rep['hidden']['passed']}/{rep['hidden']['passed'] + rep['hidden']['failed']}",
            'blockers': [f"{b['code']}: {b['message']}" for b in rep['blockers']],
            'validity_gate': rep['validity_gate']['gate_zeroed'],
            'scores': {k: v['score'] for k, v in rep['scores'].items()},
            'grader_exit': p.returncode, 'wall_seconds': wall, 'evidence': f'evidence/calibration/{name}/result.json',
        }
        results.append(rec)
        print(f"{name}: total={total} expected={lo}-{hi} in_range={rec['in_range']} hidden={rec['hidden']} blockers={len(rep['blockers'])} ({wall}s)", flush=True)
        if not args.keep_temp:
            shutil.rmtree(dst, ignore_errors=True)
    merged = {}
    if args.name and (ev_root / 'results.json').exists():
        try:
            old = json.loads((ev_root / 'results.json').read_text(encoding='utf-8'))
            merged = {s['name']: s for s in old.get('samples', []) if not s.get('error')}
        except Exception:
            merged = {}
    for r in results:
        merged[r['name']] = r
    ordered = [merged[m['name']] for m in manifest_all if m['name'] in merged]
    payload = {'generated_at': datetime.now(timezone.utc).isoformat(), 'image': args.image,
               'samples': ordered}
    (ev_root / 'results.json').write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding='utf-8')
    lines = ['# Rubric calibration samples', '',
             f"Generated: {payload['generated_at']}  |  image: `{args.image}`", '',
             'Each sample is built from the untouched baseline plus the listed overlay and graded by `tools/grade.py`.', '',
             '| Sample | Expected range | Total | Hidden | Blockers / gate | CodeQ | TestQ | Scope | Style | In range | Evidence |',
             '|---|---:|---:|---|---|---:|---:|---:|---:|:---:|---|']
    for r in ordered:
        if r.get('error'):
            lines.append(f"| {r['name']} | - | - | - | grader error | - | - | - | - | NO | - |")
            continue
        why = '; '.join(r['blockers']) or ('validity gate' if r['validity_gate'] else '-')
        s = r['scores']
        lines.append(f"| {r['name']} | {r['expected'][0]}-{r['expected'][1]} | {r['total']} | {r['hidden']} | {why} | "
                     f"{s['code_quality']} | {s['test_quality']} | {s['scope']} | {s['code_style']} | "
                     f"{'YES' if r['in_range'] else 'NO'} | `{r['evidence']}` |")
    lines += ['', 'No-employee/no-op, skip-test, hard-coded and non-improving submissions are expected to score zero.',
              'The minimal sample is a partial root-cause fix (flush only, no tests or report) and is expected in the middle range.', '']
    (ev_root / 'calibration.md').write_text('\n'.join(lines), encoding='utf-8')
    ok = (len(ordered) == len(manifest_all)) and all(r.get('in_range') for r in ordered)
    print('CALIBRATION', 'OK' if ok else 'OUT-OF-RANGE', f'-> {ev_root / "calibration.md"}')
    if not args.keep_temp:
        shutil.rmtree(tmp_root, ignore_errors=True)
    return 0 if ok else 2

if __name__ == '__main__':
    sys.exit(main())
