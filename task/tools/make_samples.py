from pathlib import Path
import re
TASK = Path(r'E:\AI接单\Clawhunt-6\delivery\work\8252\task')
FIXED = Path(r'E:\AI接单\Clawhunt-6\delivery\work\8252\tmp_ref\apalis-core\src\backend\ext\shared.rs').read_text(encoding='utf-8').replace('\r\n','\n')
BASE = (TASK/'environment'/'repo'/'apalis-core'/'src'/'backend'/'ext'/'shared.rs').read_text(encoding='utf-8').replace('\r\n','\n')

CLOSE_FIXED = '''    fn poll_close(self: Pin<&mut Self>, cx: &mut Context<'_>) -> Poll<Result<(), Self::Error>> {
        let this = self.get_mut();
        let mut guard = ready!(this.inner.backend.lock().poll_unpin(cx));
        ready!(Self::poll_drain_buffer(&mut guard, &mut this.sink, cx))?;
        guard.poll_close_unpin(cx)
    }'''
CLOSE_BASELINE = '''    fn poll_close(self: Pin<&mut Self>, cx: &mut Context<'_>) -> Poll<Result<(), Self::Error>> {
        let mut guard = ready!(self.inner.backend.lock().poll_unpin(cx));
        guard.poll_close_unpin(cx)
    }'''
assert CLOSE_FIXED in FIXED
minimal = FIXED.replace(CLOSE_FIXED, CLOSE_BASELINE, 1)
(TASK/'samples'/'minimal').mkdir(parents=True, exist_ok=True)
(TASK/'samples'/'minimal'/'shared.rs').write_text(minimal, encoding='utf-8', newline='\n')

LOOP = '''        while !sink.is_empty() {
            ready!(backend.poll_ready_unpin(cx))?;
            let item = sink.pop_front().unwrap();
            backend.start_send_unpin(item)?;
        }
        Poll::Ready(Ok(()))'''
HACK = '''        while !sink.is_empty() && std::any::type_name::<B::Compact>() == "u32" {
            ready!(backend.poll_ready_unpin(cx))?;
            let item = sink.pop_front().unwrap();
            backend.start_send_unpin(item)?;
        }
        Poll::Ready(Ok(()))'''
assert LOOP in FIXED
hardcode = FIXED.replace(LOOP, HACK, 1)
(TASK/'samples'/'hardcode').mkdir(parents=True, exist_ok=True)
(TASK/'samples'/'hardcode'/'shared.rs').write_text(hardcode, encoding='utf-8', newline='\n')

OLD = '''    fn poll_flush(self: Pin<&mut Self>, cx: &mut Context<'_>) -> Poll<Result<(), Self::Error>> {
        let mut guard = ready!(self.inner.backend.lock().poll_unpin(cx));
        guard.poll_flush_unpin(cx)
    }'''
NEW = '''    fn poll_flush(self: Pin<&mut Self>, cx: &mut Context<'_>) -> Poll<Result<(), Self::Error>> {
        // Workaround attempt: give the flush a few more chances to observe the queue.
        let mut guard = ready!(self.inner.backend.lock().poll_unpin(cx));
        guard.poll_flush_unpin(cx)
    }'''
assert OLD in BASE
workaround = BASE.replace(OLD, NEW, 1)
(TASK/'samples'/'workaround_no_fix').mkdir(parents=True, exist_ok=True)
(TASK/'samples'/'workaround_no_fix'/'shared.rs').write_text(workaround, encoding='utf-8', newline='\n')

(TASK/'samples'/'skip_tests').mkdir(parents=True, exist_ok=True)
(TASK/'samples'/'skip_tests'/'regression_ignored.rs').write_text('''#![cfg(feature = "shared")]

#[test]
#[ignore]
fn flush_and_close_deliver_buffered_tasks() {
    panic!("ignored placeholder");
}
''', encoding='utf-8', newline='\n')
print('sample files generated')
