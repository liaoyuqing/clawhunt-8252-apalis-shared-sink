#!/usr/bin/env python3
"""Run the hidden behavioural suite against every mutant; write evidence."""
import argparse, json, shutil, sys, time
from datetime import datetime, timezone
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import grade as G

TASK = Path(__file__).resolve().parent.parent

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--cache-dir', default=None)
    ap.add_argument('--image', default=G.DEFAULT_IMAGE)
    ap.add_argument('--json', default=str(TASK / 'evidence' / 'mutants-results.json'))
    ap.add_argument('--md', default=str(TASK / 'evidence' / 'mutation-report.md'))
    ap.add_argument('--only', default='')
    ap.add_argument('--timeout', type=int, default=1800)
    ap.add_argument('--logs-dir', default=str(TASK / 'evidence' / 'mutants' / 'logs'))
    args = ap.parse_args()
    cache = Path(args.cache_dir) if args.cache_dir else Path.home() / '.cache' / 'clawhunt-8252-grade'
    cache.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')
    logs = Path(args.logs_dir)
    logs.mkdir(parents=True, exist_ok=True)
    runner = G.Runner(args.image, cache, logs, args.timeout)
    manifest = json.loads((TASK / 'mutants' / 'manifest.json').read_text(encoding='utf-8'))
    if args.only:
        wanted = set(args.only.split(','))
        manifest = [m for m in manifest if m['id'] in wanted]
    tmp_root = cache / 'tmp' / f'mutants-{stamp}'
    tmp_root.mkdir(parents=True, exist_ok=True)
    results = []
    for item in manifest:
        mid = item['id']
        work = tmp_root / mid
        G.copy_clean(G.BASE_DIR, work)
        shutil.copyfile(TASK / item['file'], work / G.SOURCE_REL)
        G.stage_hidden(work)
        run = runner.run(work, f'cargo test -p apalis-core --features shared --test {G.HIDDEN_TARGET} -- --test-threads=1', f'{mid}.log')
        summary = G.summarize_run(run)
        killed = summary['exit'] != 0 and summary['failed'] > 0 and bool(summary['results'])
        compile_error = not summary['results']
        rec = {
            'id': mid, 'description': item['description'], 'killed': killed,
            'compile_error': compile_error, 'passed': summary['passed'],
            'failed': summary['failed'], 'failed_tests': summary['failed_tests'],
            'exit': summary['exit'], 'seconds': summary['seconds'],
            'log': summary['log'],
        }
        results.append(rec)
        print(f"{mid}: killed={killed} passed={summary['passed']} failed={summary['failed']} "
              f"failed_tests={','.join(summary['failed_tests'])}", flush=True)
        shutil.rmtree(work, ignore_errors=True)
    payload = {'generated_at': datetime.now(timezone.utc).isoformat(), 'image': args.image,
               'total': len(results), 'killed': sum(1 for r in results if r['killed']),
               'results': results}
    jp = Path(args.json)
    jp.parent.mkdir(parents=True, exist_ok=True)
    jp.write_text(json.dumps(payload, indent=2), encoding='utf-8')
    lines = ['# Mutation report - hidden behavioural suite', '',
             f"Generated: {payload['generated_at']}  |  image: `{args.image}`", '',
             f"**Killed {payload['killed']} / {payload['total']}**", '',
             '| Mutant | Description | Hidden passed | Hidden failed | Killed | Failing hidden tests | Log |',
             '|---|---|---:|---:|:---:|---|---|']
    for r in results:
        ft = ', '.join(f'`{t}`' for t in r['failed_tests'][:6]) or '-'
        lines.append(f"| {r['id']} | {r['description']} | {r['passed']} | {r['failed']} | {'YES' if r['killed'] else 'NO'} | {ft} | `{r['log']}` |")
    lines += ['', 'A mutant is killed when the hidden suite exits non-zero with at least one failing test.',
              'All logs are raw cargo output captured by `tools/run_mutants.py`.', '']
    mp = Path(args.md)
    mp.parent.mkdir(parents=True, exist_ok=True)
    mp.write_text('\n'.join(lines), encoding='utf-8')
    print(f"TOTAL killed={payload['killed']}/{payload['total']} -> {jp}")
    return 0 if payload['killed'] == payload['total'] else 2

if __name__ == '__main__':
    sys.exit(main())
