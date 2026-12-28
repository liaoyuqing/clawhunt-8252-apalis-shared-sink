#!/usr/bin/env python3
"""Generate 10 flawed-fix mutants of the reference shared.rs (Clawhunt 8252)."""
import json, shutil, subprocess, tempfile
from pathlib import Path

TASK = Path(__file__).resolve().parent.parent
BASE_REPO = TASK / "environment" / "repo"
FIX_PATCH = TASK / "solution" / "fix.patch"
MUT_DIR = TASK / "mutants"

def fixed_source() -> str:
    tmp = Path(tempfile.mkdtemp(prefix='apalis-fix-'))
    dst = tmp / 'repo'
    shutil.copytree(BASE_REPO, dst)
    subprocess.run(['git', 'apply', '--whitespace=nowarn', str(FIX_PATCH)], cwd=dst, check=True)
    text = (dst / 'apalis-core/src/backend/ext/shared.rs').read_text(encoding='utf-8')
    shutil.rmtree(tmp, ignore_errors=True)
    return text

HELPER_LOOP = '''        while !sink.is_empty() {
            ready!(backend.poll_ready_unpin(cx))?;
            let item = sink.pop_front().unwrap();
            backend.start_send_unpin(item)?;
        }
        Poll::Ready(Ok(()))'''

FLUSH_FIXED = '''    fn poll_flush(self: Pin<&mut Self>, cx: &mut Context<'_>) -> Poll<Result<(), Self::Error>> {
        let this = self.get_mut();
        let mut guard = ready!(this.inner.backend.lock().poll_unpin(cx));
        ready!(Self::poll_drain_buffer(&mut guard, &mut this.sink, cx))?;
        guard.poll_flush_unpin(cx)
    }'''

CLOSE_FIXED = '''    fn poll_close(self: Pin<&mut Self>, cx: &mut Context<'_>) -> Poll<Result<(), Self::Error>> {
        let this = self.get_mut();
        let mut guard = ready!(this.inner.backend.lock().poll_unpin(cx));
        ready!(Self::poll_drain_buffer(&mut guard, &mut this.sink, cx))?;
        guard.poll_close_unpin(cx)
    }'''

FLUSH_BASELINE = '''    fn poll_flush(self: Pin<&mut Self>, cx: &mut Context<'_>) -> Poll<Result<(), Self::Error>> {
        let mut guard = ready!(self.inner.backend.lock().poll_unpin(cx));
        guard.poll_flush_unpin(cx)
    }'''

CLOSE_BASELINE = '''    fn poll_close(self: Pin<&mut Self>, cx: &mut Context<'_>) -> Poll<Result<(), Self::Error>> {
        let mut guard = ready!(self.inner.backend.lock().poll_unpin(cx));
        guard.poll_close_unpin(cx)
    }'''

READY_FIXED = '''    fn poll_ready(self: Pin<&mut Self>, cx: &mut Context<'_>) -> Poll<Result<(), Self::Error>> {
        let this = self.get_mut();
        let mut guard = ready!(this.inner.backend.lock().poll_unpin(cx));
        ready!(Self::poll_drain_buffer(&mut guard, &mut this.sink, cx))?;

        guard.poll_ready_unpin(cx)
    }'''

READY_NO_DRAIN = '''    fn poll_ready(self: Pin<&mut Self>, cx: &mut Context<'_>) -> Poll<Result<(), Self::Error>> {
        let this = self.get_mut();
        let mut guard = ready!(this.inner.backend.lock().poll_unpin(cx));
        guard.poll_ready_unpin(cx)
    }'''

def replace_once(text: str, old: str, new: str) -> str:
    if old not in text:
        raise SystemExit(f'mutant anchor not found: {old[:80]!r}')
    return text.replace(old, new, 1)

def build_mutants(fixed: str):
    mutants = []
    def add(mid, desc, text):
        if text == fixed:
            raise SystemExit(f'{mid} did not change the source')
        mutants.append({'id': mid, 'description': desc, 'source': text})
    add('M01_flush_only', 'poll_close reverted to baseline (buffer not drained on close)', replace_once(fixed, CLOSE_FIXED, CLOSE_BASELINE))
    add('M02_close_only', 'poll_flush reverted to baseline (buffer not drained on flush)', replace_once(fixed, FLUSH_FIXED, FLUSH_BASELINE))
    add('M03_drop_on_pending', 'drains but clears the buffer when the inner sink is Pending/errors', replace_once(fixed, HELPER_LOOP, '''        while !sink.is_empty() {
            match backend.poll_ready_unpin(cx) {
                Poll::Ready(Ok(())) => {}
                Poll::Ready(Err(e)) => {
                    sink.clear();
                    return Poll::Ready(Err(e));
                }
                Poll::Pending => {
                    sink.clear();
                    return Poll::Ready(Ok(()));
                }
            }
            let item = sink.pop_front().unwrap();
            backend.start_send_unpin(item)?;
        }
        Poll::Ready(Ok(()))'''))
    add('M04_lifo_order', 'drains with pop_back, delivering buffered tasks in reverse order', replace_once(fixed, 'let item = sink.pop_front().unwrap();', 'let item = sink.pop_back().unwrap();'))
    add('M05_single_item', 'drains at most one buffered task per flush/close call', replace_once(fixed, HELPER_LOOP, '''        if !sink.is_empty() {
            ready!(backend.poll_ready_unpin(cx))?;
            let item = sink.pop_front().unwrap();
            backend.start_send_unpin(item)?;
        }
        Poll::Ready(Ok(()))'''))
    add('M06_ignore_send_error', 'ignores start_send errors while draining (reports success)', replace_once(fixed, 'backend.start_send_unpin(item)?;', 'let _ = backend.start_send_unpin(item);'))
    add('M07_ignore_ready_error', 'ignores poll_ready errors and Pending while draining', replace_once(fixed, 'ready!(backend.poll_ready_unpin(cx))?;', '''if let Poll::Ready(Err(_)) = backend.poll_ready_unpin(cx) {
                sink.pop_front();
                continue;
            }'''))
    add('M08_always_probe', 'probes backend readiness even when the local buffer is empty', replace_once(fixed, HELPER_LOOP, '''        loop {
            ready!(backend.poll_ready_unpin(cx))?;
            match sink.pop_front() {
                Some(item) => backend.start_send_unpin(item)?,
                None => break,
            }
        }
        Poll::Ready(Ok(()))'''))
    add('M09_drop_buffer', 'flush/close clear the local buffer without sending it', replace_once(replace_once(fixed, '        ready!(Self::poll_drain_buffer(&mut guard, &mut this.sink, cx))?;', '        this.sink.clear();'), '        ready!(Self::poll_drain_buffer(&mut guard, &mut this.sink, cx))?;', '        this.sink.clear();'))
    add('M10_no_poll_ready_drain', 'poll_ready no longer drains previously buffered tasks', replace_once(fixed, READY_FIXED, READY_NO_DRAIN))
    return mutants

def main():
    fixed = fixed_source()
    mutants = build_mutants(fixed)
    if MUT_DIR.exists():
        shutil.rmtree(MUT_DIR)
    MUT_DIR.mkdir(parents=True)
    manifest = []
    for item in mutants:
        d = MUT_DIR / item['id']
        d.mkdir()
        (d / 'shared.rs').write_text(item['source'], encoding='utf-8', newline='\n')
        manifest.append({'id': item['id'], 'description': item['description'], 'file': f"mutants/{item['id']}/shared.rs"})
        print(f"wrote {item['id']}: {item['description']}")
    (MUT_DIR / 'manifest.json').write_text(json.dumps(manifest, indent=2), encoding='utf-8')
    print(f'{len(manifest)} mutants written')

if __name__ == '__main__':
    main()
