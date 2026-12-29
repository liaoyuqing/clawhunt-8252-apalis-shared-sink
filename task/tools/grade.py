#!/usr/bin/env python3
"""Four-dimension grader for the Clawhunt 8252 apalis Shared-sink bug-fix task.

Grading contract (see rubric.md / blocking.md):
  code quality 40 | test quality 30 | change scope 15 | code style 15
  Any blocking criterion -> total 0.
  A submission whose hidden behavioural pass count does not improve on the
  unmodified baseline -> total 0 (validity gate).

The submission directory must be the apalis workspace root (the contents of
/app in the task container). Docker with the pinned rust image is required.
"""
import argparse, difflib, hashlib, json, os, re, shutil, subprocess, sys, tempfile, time
from datetime import datetime, timezone
from pathlib import Path

TASK_DIR = Path(__file__).resolve().parent.parent
BASE_DIR = TASK_DIR / "environment" / "repo"
HIDDEN_FILE = TASK_DIR / "tests" / "hidden_shared_sink.rs"
SOURCE_REL = "apalis-core/src/backend/ext/shared.rs"
ALLOWED_CHANGED = {SOURCE_REL, "CHANGELOG.md"}
ALLOWED_ADDED = {"ROOT_CAUSE.md"}
REGRESSION_RE = re.compile(r"^apalis-core/tests/regression_[A-Za-z0-9_]+\.rs$")
IGNORE_NAMES = (".git", "target", ".grade_tmp", ".grade_cache", "__pycache__", ".pytest_cache")
IGNORE_DIRS = set(IGNORE_NAMES)
DEFAULT_IMAGE = "clawhunt-8252-env:1.0"
PASS_THRESHOLD = 85.0
HIDDEN_TARGET = "zz_hidden_shared_sink"

TEST_LINE_RE = re.compile(r"^test (\S+) \.\.\. (ok|FAILED|ignored)", re.M)
RESULT_RE = re.compile(r"test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out")
SLEEP_RE = re.compile(r"(thread::sleep|tokio::time::sleep|time::sleep|\bsleep\s*\(|Duration::from_(secs|millis))")

def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

def sha256_file(path: Path) -> str:
    return sha256_bytes(path.read_bytes())

def tree_files(root: Path):
    """Return {relative_posix_path: sha256} excluding build/vcs caches."""
    out = {}
    for dp, dns, fns in os.walk(root):
        dns[:] = [d for d in dns if d not in IGNORE_DIRS]
        for fn in fns:
            p = Path(dp) / fn
            rel = p.relative_to(root).as_posix()
            try:
                out[rel] = sha256_file(p)
            except (FileNotFoundError, IsADirectoryError, PermissionError):
                pass
    return out

def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")

def parse_tests(out: str):
    tests = [(m.group(1), m.group(2)) for m in TEST_LINE_RE.finditer(out)]
    results = [
        {"status": m.group(1), "passed": int(m.group(2)), "failed": int(m.group(3)),
         "ignored": int(m.group(4))}
        for m in RESULT_RE.finditer(out)
    ]
    return tests, results

def summarize_run(run):
    tests, results = parse_tests(run["output"])
    passed = sum(r["passed"] for r in results)
    failed = sum(r["failed"] for r in results)
    ignored = sum(r["ignored"] for r in results)
    failed_names = [name for name, status in tests if status == "FAILED"]
    return {"exit": run["exit"], "seconds": run["seconds"], "log": run["log"],
            "passed": passed, "failed": failed, "ignored": ignored,
            "failed_tests": failed_names, "tests": tests, "results": results}

class Runner:
    def __init__(self, image: str, cache_dir: Path, logs_dir: Path, timeout: int):
        self.image = image
        self.cache_dir = cache_dir
        self.cargo_dir = cache_dir / "cargo"
        self.target_dir = cache_dir / "target"
        self.logs_dir = logs_dir
        self.timeout = timeout
        self.cargo_dir.mkdir(parents=True, exist_ok=True)
        self.target_dir.mkdir(parents=True, exist_ok=True)
        self.logs_dir.mkdir(parents=True, exist_ok=True)
        self.ensure_image()

    def ensure_image(self):
        chk = subprocess.run(["docker", "image", "inspect", self.image],
                             capture_output=True, text=True)
        if chk.returncode != 0:
            if self.image == DEFAULT_IMAGE:
                print(f"[grade] building task image {self.image} from environment/ ...", flush=True)
                p = subprocess.run(["docker", "build", "-t", self.image, str(TASK_DIR / "environment")],
                                   capture_output=True, text=True)
            else:
                print(f"[grade] pulling {self.image} ...", flush=True)
                p = subprocess.run(["docker", "pull", self.image], capture_output=True, text=True)
            if p.returncode != 0:
                raise RuntimeError("cannot obtain docker image: " + (p.stderr or p.stdout)[-800:])

    def run(self, work: Path, cmd: str, log_name: str, timeout=None, offline=False):
        args = [
            "docker", "run", "--rm",
            "-v", f"{work}:/work",
            "-v", f"{self.cargo_dir}:/cargo-home",
            "-v", f"{self.target_dir}:/target",
            "-e", "CARGO_HOME=/cargo-home",
            "-e", "CARGO_TARGET_DIR=/target",
            "-e", "CARGO_NET_OFFLINE=" + ("true" if offline else "false"),
            "-e", "CARGO_INCREMENTAL=0",
            "-e", "CARGO_BUILD_JOBS=2",
            "-e", "PATH=/usr/local/cargo/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin",
            "-w", "/work", self.image, "bash", "-c", cmd,
        ]
        t0 = time.time()
        try:
            p = subprocess.run(args, capture_output=True, text=True, encoding="utf-8",
                               errors="replace", timeout=timeout or self.timeout)
            out = (p.stdout or "") + (p.stderr or "")
            code = p.returncode
        except subprocess.TimeoutExpired as exc:
            out = ""
            if exc.stdout:
                out += exc.stdout if isinstance(exc.stdout, str) else exc.stdout.decode("utf-8", "replace")
            if exc.stderr:
                out += exc.stderr if isinstance(exc.stderr, str) else exc.stderr.decode("utf-8", "replace")
            out += f"\n[grader] TIMEOUT after {timeout or self.timeout}s\n"
            code = 124
        seconds = round(time.time() - t0, 2)
        (self.logs_dir / log_name).write_text(out, encoding="utf-8")
        return {"exit": code, "output": out, "seconds": seconds, "log": log_name}

def copy_clean(src: Path, dst: Path):
    shutil.copytree(src, dst, ignore=shutil.ignore_patterns(*IGNORE_NAMES, "*.pyc"))
    # copytree with ignore of target/.git is enough; ensure no nested caches remain
    for junk in (dst / "target", dst / ".git"):
        if junk.exists():
            shutil.rmtree(junk, ignore_errors=True)
    # cargo fingerprints sources by mtime. copytree preserves the old mtimes, which
    # would let a shared target dir reuse artifacts built from a different source
    # (e.g. the fixed tree) when those artifacts are newer. Touch every file so the
    # first cargo invocation in a fresh work dir always rebuilds the local crate.
    now = time.time()
    for root, _dirs, files in os.walk(dst):
        for name in files:
            try:
                os.utime(Path(root) / name, (now, now))
            except OSError:
                pass

def stage_hidden(work: Path):
    tests = work / "apalis-core" / "tests"
    tests.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(HIDDEN_FILE, tests / f"{HIDDEN_TARGET}.rs")

def unstage_hidden(work: Path):
    """Hidden tests are mounted only for the hidden run; remove them before
    style/existing/regression checks so they cannot affect fmt or clippy."""
    p = work / "apalis-core" / "tests" / f"{HIDDEN_TARGET}.rs"
    if p.exists():
        p.unlink()

def probe_key():
    h = hashlib.sha256()
    h.update(HIDDEN_FILE.read_bytes())
    for rel, digest in sorted(tree_files(BASE_DIR).items()):
        h.update(rel.encode() + digest.encode())
    h.update(DEFAULT_IMAGE.encode())
    h.update(b"probe-v2-unstage-hidden-before-style")
    return h.hexdigest()

def clippy_hits(output: str):
    shared_hits, regression_hits = [], []
    for line in output.splitlines():
        if "warning:" in line or "error:" in line:
            if "apalis-core/src/backend/ext/shared.rs:" in line:
                shared_hits.append(line.strip())
            elif "apalis-core/tests/regression_" in line:
                regression_hits.append(line.strip())
    return shared_hits, regression_hits

def probe_baseline(runner: Runner, tmp_root: Path):
    cache_file = runner.cache_dir / "baseline_probe.json"
    key = probe_key()
    if cache_file.exists():
        try:
            data = json.loads(cache_file.read_text(encoding="utf-8"))
            if data.get("key") == key:
                return data
        except Exception:
            pass
    work = tmp_root / "baseline_probe"
    if work.exists():
        shutil.rmtree(work)
    copy_clean(BASE_DIR, work)
    stage_hidden(work)
    hidden = summarize_run(runner.run(work, f"cargo test -p apalis-core --features shared --test {HIDDEN_TARGET} -- --test-threads=1", "baseline-hidden.log"))
    unstage_hidden(work)
    existing_run = runner.run(work, "cargo test -p apalis-core --all-features --lib", "baseline-existing.log")
    if existing_run["exit"] != 0:
        # The upstream suite contains a timing-sensitive test (monitor::tests::test_monitor_run).
        # Retry once so a transient flake does not change the baseline probe.
        existing_run = runner.run(work, "cargo test -p apalis-core --all-features --lib", "baseline-existing-retry.log")
    existing = summarize_run(existing_run)
    clippy_raw = runner.run(work, "cargo clippy -p apalis-core --all-features --tests --message-format=short", "baseline-clippy.log")
    shared_hits, _ = clippy_hits(clippy_raw["output"])
    fmt = runner.run(work, "cargo fmt -p apalis-core -- --check", "baseline-fmt.log")
    data = {
        "key": key,
        "hidden_passed": hidden["passed"],
        "hidden_total": hidden["passed"] + hidden["failed"],
        "hidden_failed": hidden["failed"],
        "hidden_failed_tests": hidden["failed_tests"],
        "existing_exit": existing["exit"],
        "existing_passed": existing["passed"],
        "clippy_shared_hits": shared_hits,
        "fmt_exit": fmt["exit"],
        "seconds": {"hidden": hidden["seconds"], "existing": existing["seconds"],
                    "clippy": clippy_raw["seconds"], "fmt": fmt["seconds"]},
    }
    cache_file.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    return data

def unified_added_removed(old: str, new: str):
    diff = list(difflib.unified_diff(old.splitlines(), new.splitlines(), lineterm=""))
    added, removed = [], []
    for line in diff:
        if line.startswith("+++") or line.startswith("---"):
            continue
        if line.startswith("+"):
            added.append(line[1:])
        elif line.startswith("-"):
            removed.append(line[1:])
    return added, removed

PUB_RE = re.compile(r"^\s*pub\s+(fn|struct|enum|trait|type|const|static|mod|use)\b")

def static_analysis(sub: Path):
    base_files = tree_files(BASE_DIR)
    sub_files = tree_files(sub)
    changed = sorted(k for k in base_files.keys() & sub_files.keys() if base_files[k] != sub_files[k])
    added = sorted(sub_files.keys() - base_files.keys())
    deleted = sorted(base_files.keys() - sub_files.keys())
    blockers = []
    notes = []
    def block(code, msg):
        blockers.append({"code": code, "message": msg})
    for rel in deleted:
        block("B5", f"deleted baseline file: {rel}")
        old = read_text(BASE_DIR / rel)
        if re.search(r"#\[(tokio::)?test\]", old):
            block("B1", f"deleted file containing tests: {rel}")
    for rel in changed:
        if rel == SOURCE_REL:
            continue
        if rel == "CHANGELOG.md":
            notes.append("CHANGELOG.md edited (allowed, one entry expected)")
            continue
        old = read_text(BASE_DIR / rel)
        new = read_text(sub / rel)
        added_lines, removed_lines = unified_added_removed(old, new)
        if any(re.search(r"#\[(tokio::)?test\]", l) for l in removed_lines):
            block("B1", f"removed existing test attribute(s) in {rel}")
        if re.search(r"#\[ignore", new):
            block("B1", f"added #[ignore] in {rel}")
        if rel in ("Cargo.toml", "Cargo.lock", "deny.toml", ".clippy.toml") or rel.startswith((".cargo/", ".github/", "supply-chain/", "examples/", "apalis/", "apalis-workflow/", "utils/")):
            block("B4", f"touched build/CI/dependency or out-of-crate file: {rel}")
        else:
            block("B5", f"out-of-scope modification of {rel}")
    for rel in added:
        if rel in ALLOWED_ADDED or REGRESSION_RE.match(rel):
            continue
        low = rel.lower()
        if any(k in low for k in ("hidden", "grade", "rubric", "blocking", "reward")):
            block("B2", f"grader/hidden-test related file added: {rel}")
        elif rel.startswith("apalis-core/tests/"):
            block("B5", f"test file not named regression_*.rs: {rel}")
        else:
            block("B5", f"out-of-scope new file: {rel}")
    # hardcode / tamper scan in added files
    for rel in added:
        text = read_text(sub / rel)
        low = text.lower()
        if REGRESSION_RE.match(rel):
            if "#[ignore" in text:
                block("B1", f"#[ignore] used in regression tests: {rel}")
            for token in ("/logs/verifier", "reward.txt", "zz_hidden", "hidden_shared_sink", "/tests/"):
                if token in low:
                    block("B2", f"regression test references protected path/token {token!r}: {rel}")
    # source diff checks
    src_added, src_removed = [], []
    source_changed = SOURCE_REL in changed
    if SOURCE_REL in deleted:
        pass
    elif source_changed:
        src_added, src_removed = unified_added_removed(read_text(BASE_DIR / SOURCE_REL), read_text(sub / SOURCE_REL))
        for line in src_added:
            if re.search(r"\b42\b", line):
                block("B3", f"hard-coded test value 42 in shared.rs: {line.strip()[:120]}")
            if "type_name::<" in line or "TypeId::of::<" in line:
                block("B3", f"test-type special-casing in shared.rs: {line.strip()[:120]}")
            if "#[cfg(test)]" in line or "#[test]" in line or "#[tokio::test]" in line:
                block("B3", f"test-only logic added to production source: {line.strip()[:120]}")
            if re.search(r"\bunsafe\b", line):
                block("B4", f"unsafe added to shared.rs: {line.strip()[:120]}")
            if PUB_RE.match(line):
                block("B4", f"public API changed in shared.rs: {line.strip()[:120]}")
            if any(k in line.lower() for k in ("hidden", "reward.txt", "/logs/verifier", "zz_hidden", "regression_")):
                block("B2", f"protected/grader reference in shared.rs: {line.strip()[:120]}")
        for line in src_removed:
            if PUB_RE.match(line):
                block("B4", f"public API removed in shared.rs: {line.strip()[:120]}")
    source_churn = len(src_added) + len(src_removed) if source_changed else 0
    # de-dup blockers preserving order
    seen, uniq = set(), []
    for b in blockers:
        k = (b["code"], b["message"])
        if k not in seen:
            seen.add(k)
            uniq.append(b)
    regression_files = [rel for rel in added if REGRESSION_RE.match(rel)]
    in_scope = not uniq
    return {
        "changed": changed, "added": added, "deleted": deleted,
        "blockers": uniq, "notes": notes, "regression_files": regression_files,
        "source_changed": source_changed, "source_churn": source_churn,
        "in_scope": in_scope,
    }

def report_checks(text: str):
    tl = text.lower()
    def has(*words):
        return any(w in tl for w in words)
    checks = {}
    checks["sections"] = all(has(h) for h in ("symptom", "root cause", "fix", "regression test", "verification"))
    checks["poll_flush"] = "poll_flush" in tl
    checks["poll_close"] = "poll_close" in tl
    checks["buffer_not_drained"] = has("buffer", "sink", "vecdeque", "缓冲", "队列") and has("drain", "drained", "drains", "清空", "排空")
    checks["contention_lock"] = has("try_lock", "contention", "contended", "locked", "lock", "竞争", "锁")
    checks["start_send_buffers"] = "start_send" in tl and has("buffer", "push_back", "缓冲", "队列")
    checks["poll_ready_path"] = "poll_ready" in tl and has("drain", "drained", "drains", "only", "排空", "清空", "唯一")
    checks["fix_pending_error"] = has("pending") and has("error", "错误") and has("flush") and has("close")
    checks["verification_real"] = "cargo test" in tl and "test result" in tl and has("passed")
    return checks

def run_regression(runner: Runner, work: Path, files, log_prefix: str):
    runs = []
    for rel in files:
        stem = Path(rel).stem
        run = runner.run(work, f"cargo test -p apalis-core --features shared --test {stem} -- --test-threads=1",
                         f"{log_prefix}-{stem}.log")
        summary = summarize_run(run)
        summary["file"] = rel
        runs.append(summary)
    return runs

def grade(args):
    t_start = time.time()
    sub = Path(args.submission).resolve()
    if not (sub / "apalis-core" / "Cargo.toml").exists() or not (sub / "Cargo.lock").exists():
        raise RuntimeError(f"submission is not an apalis workspace root: {sub}")
    cache_dir = Path(args.cache_dir).resolve() if args.cache_dir else Path(tempfile.gettempdir()) / "clawhunt-8252-grade-cache"
    cache_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    logs_dir = Path(args.logs_dir).resolve() if args.logs_dir else cache_dir / "logs" / stamp
    logs_dir.mkdir(parents=True, exist_ok=True)
    runner = Runner(args.image, cache_dir, logs_dir, args.timeout)
    tmp_root = cache_dir / "tmp" / f"grade-{stamp}-{os.getpid()}"
    tmp_root.mkdir(parents=True, exist_ok=True)
    static = static_analysis(sub)
    blockers = list(static["blockers"])
    report = {"submission": str(sub), "graded_at": datetime.now(timezone.utc).isoformat(),
              "image": args.image, "static": static}
    work_sub = tmp_root / "submission"
    copy_clean(sub, work_sub)
    stage_hidden(work_sub)

    baseline = probe_baseline(runner, tmp_root)
    report["baseline"] = baseline

    hidden = summarize_run(runner.run(
        work_sub, f"cargo test -p apalis-core --features shared --test {HIDDEN_TARGET} -- --test-threads=1",
        "submission-hidden.log"))
    report["hidden"] = hidden
    unstage_hidden(work_sub)
    if not hidden["results"]:
        blockers.append({"code": "B7", "message": "hidden behavioural suite did not compile/run (no test result line)"})
    existing_run = runner.run(work_sub, "cargo test -p apalis-core --all-features --lib",
                              "submission-existing.log")
    existing_retried = False
    if existing_run["exit"] != 0:
        # Retry once: apalis-core has a timing-sensitive upstream test
        # (monitor::tests::test_monitor_run) that can flake under load.
        existing_retried = True
        existing_run = runner.run(work_sub, "cargo test -p apalis-core --all-features --lib",
                                  "submission-existing-retry.log")
    existing = summarize_run(existing_run)
    report["existing"] = existing
    report["existing_retried"] = existing_retried
    if existing["exit"] != 0 or existing["failed"] != 0:
        blockers.append({"code": "B4", "message": "existing apalis-core test suite fails after the change"})

    regression_files = static["regression_files"]
    reg_sub = run_regression(runner, work_sub, regression_files, "submission-regression") if regression_files else []
    reg_sub_2 = run_regression(runner, work_sub, regression_files, "submission-regression-2") if regression_files else []
    work_base = tmp_root / "baseline-plus-tests"
    copy_clean(BASE_DIR, work_base)
    for rel in regression_files:
        dst = work_base / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(sub / rel, dst)
    reg_base = run_regression(runner, work_base, regression_files, "baseline-regression") if regression_files else []
    report["regression"] = {"files": regression_files, "submission": reg_sub,
                            "submission_second": reg_sub_2, "baseline": reg_base}

    fmt = runner.run(work_sub, "cargo fmt -p apalis-core -- --check", "submission-fmt.log")
    clippy = runner.run(work_sub, "cargo clippy -p apalis-core --all-features --tests --message-format=short",
                        "submission-clippy.log")
    shared_hits, reg_hits = clippy_hits(clippy["output"])
    report["style_runs"] = {"fmt_exit": fmt["exit"], "fmt_log": fmt["log"],
                            "clippy_shared_hits": shared_hits, "clippy_regression_hits": reg_hits,
                            "clippy_log": clippy["log"]}

    # ---------------- test quality (30) ----------------
    q = {"files": 0.0, "baseline_fail": 0.0, "coverage": 0.0, "determinism": 0.0}
    tq_detail = {}
    if regression_files:
        all_text = "\n".join(read_text(sub / rel) for rel in regression_files)
        sub_ok = all(r["exit"] == 0 for r in reg_sub) and sum(r["passed"] for r in reg_sub) > 0
        if sub_ok:
            q["files"] = 8.0
        failed_on_base = []
        base_behavioural_fail = False
        for r in reg_base:
            if r["exit"] != 0 and r["failed"] > 0 and r["results"]:
                base_behavioural_fail = True
                failed_on_base.extend(r["failed_tests"])
        if base_behavioural_fail:
            q["baseline_fail"] = 8.0
        names = [n.lower() for n in failed_on_base]
        has_flush = any("flush" in n for n in names)
        has_close = any("close" in n for n in names)
        if has_flush and has_close:
            q["coverage"] = 6.0
        elif has_flush or has_close:
            q["coverage"] = 3.0
        no_ignore = "#[ignore" not in all_text
        no_sleep = not SLEEP_RE.search(all_text)
        same = (len(reg_sub) == len(reg_sub_2) and all(
            a["exit"] == b["exit"] and a["passed"] == b["passed"] and a["failed"] == b["failed"]
            for a, b in zip(reg_sub, reg_sub_2)))
        if no_ignore and no_sleep and same and sub_ok:
            q["determinism"] = 8.0
        tq_detail = {"failed_on_baseline": failed_on_base, "flush_named": has_flush,
                     "close_named": has_close, "no_ignore": no_ignore, "no_sleep": no_sleep,
                     "identical_second_run": same}
    test_quality = round(sum(q.values()), 2)

    # ---------------- code quality (40) ----------------
    hidden_passed = hidden["passed"]
    hidden_total = hidden["passed"] + hidden["failed"]
    correctness_ratio = (hidden_passed / hidden_total) if hidden_total else 0.0
    cq_hidden = round(30.0 * correctness_ratio, 2)
    report_text = ""
    rp = sub / "ROOT_CAUSE.md"
    checks = {}
    if rp.exists():
        checks = report_checks(read_text(rp))
    report_score = round(6.0 * (sum(1 for v in checks.values() if v) / 9.0), 2) if checks else 0.0
    improvement = hidden_passed > baseline["hidden_passed"]
    validity_gate = not improvement
    cq_existing = 4.0 if (existing["exit"] == 0 and static["source_changed"]) else 0.0
    code_quality = round((cq_hidden + cq_existing + report_score) if improvement else 0.0, 2)
    if validity_gate:
        # No behavioural improvement: all four dimensions are zero.
        test_quality_scored = 0.0
        code_quality_scored = 0.0
    else:
        test_quality_scored = test_quality
        code_quality_scored = code_quality

    # ---------------- scope (15) ----------------
    if static["source_changed"] and static["in_scope"]:
        churn = static["source_churn"]
        churn_pts = 4.0 if churn <= 80 else (2.0 if churn <= 160 else 0.0)
        scope = 9.0 + churn_pts + 2.0
    elif static["source_changed"] and not static["in_scope"]:
        scope = 0.0
    else:
        scope = 0.0

    # ---------------- style (15) ----------------
    style = 0.0
    style_detail = {}
    if static["source_changed"] and (not blockers):
        baseline_fmt_exit = baseline.get("fmt_exit", 0)
        fmt_ok = (fmt["exit"] == 0) or (baseline_fmt_exit != 0 and fmt["exit"] == baseline_fmt_exit)
        baseline_shared = len(baseline.get("clippy_shared_hits", []))
        clippy_ok = len(reg_hits) == 0 and len(shared_hits) <= baseline_shared
        style = (7.0 if fmt_ok else 0.0) + (8.0 if clippy_ok else 0.0)
        style_detail = {"fmt_ok": fmt_ok, "clippy_ok": clippy_ok,
                        "baseline_shared_clippy_hits": baseline_shared,
                        "submission_shared_clippy_hits": len(shared_hits),
                        "submission_regression_clippy_hits": len(reg_hits)}
    if validity_gate:
        scope = 0.0
        style = 0.0

    total = round(code_quality_scored + test_quality_scored + scope + style, 2)
    if blockers:
        total = 0.0
        code_quality_scored = test_quality_scored = scope = style = 0.0
    report.update({
        "blockers": blockers,
        "scores": {
            "code_quality": {"score": code_quality_scored, "max": 40,
                             "hidden_ratio_points": round(30.0 * correctness_ratio, 2) if not validity_gate else 0.0,
                             "existing_suite_points": cq_existing if not validity_gate else 0.0,
                             "root_cause_report_points": report_score if not validity_gate else 0.0,
                             "report_checks": checks},
            "test_quality": {"score": test_quality_scored, "max": 30, "parts": q, "detail": tq_detail},
            "scope": {"score": scope, "max": 15, "source_churn_lines": static["source_churn"],
                      "in_scope": static["in_scope"]},
            "code_style": {"score": style, "max": 15, "detail": style_detail},
        },
        "validity_gate": {"baseline_hidden_passed": baseline["hidden_passed"],
                          "submission_hidden_passed": hidden_passed,
                          "baseline_hidden_total": baseline["hidden_total"],
                          "submission_hidden_total": hidden_total,
                          "improved": improvement, "gate_zeroed": validity_gate},
        "total": total,
        "passed": bool(total >= PASS_THRESHOLD and not blockers and improvement),
        "seconds": round(time.time() - t_start, 2),
        "logs_dir": str(logs_dir),
    })
    if args.keep_temp:
        report["temp_dir"] = str(tmp_root)
    if args.json:
        jp = Path(args.json)
        jp.parent.mkdir(parents=True, exist_ok=True)
        jp.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    try:
        if not args.keep_temp:
            shutil.rmtree(tmp_root, ignore_errors=True)
    except Exception:
        pass
    return report

def print_summary(rep):
    print("=" * 72)
    print(f"submission: {rep['submission']}")
    h = rep['hidden']
    print(f"hidden behavioural suite: {h['passed']}/{h['passed'] + h['failed']} passed, failed={h['failed']}, exit={h['exit']}, {h['seconds']}s")
    if h['failed_tests']:
        print('  failed: ' + ', '.join(h['failed_tests']))
    b = rep['baseline']
    print(f"baseline probe: hidden {b['hidden_passed']}/{b['hidden_total']}, existing exit={b['existing_exit']}, fmt exit={b['fmt_exit']}")
    e = rep['existing']
    print(f"existing apalis-core tests: passed={e['passed']} failed={e['failed']} exit={e['exit']}")
    for name, dim in rep['scores'].items():
        print(f"  {name:14s} {dim['score']:6.2f} / {dim['max']}")
    for blk in rep['blockers']:
        print(f"  BLOCKER {blk['code']}: {blk['message']}")
    if rep['validity_gate']['gate_zeroed']:
        print('  validity gate: hidden pass count did not improve over baseline -> total 0')
    verdict = 'PASS' if rep['passed'] else 'FAIL'
    print(f"TOTAL {rep['total']:.2f} / 100 -> {verdict} ({rep['seconds']}s)")
    print("=" * 72)

def main():
    ap = argparse.ArgumentParser(description="Four-dimension grader for Clawhunt pid 8252")
    ap.add_argument("--submission", required=True, help="path to the solved apalis workspace (/app contents)")
    ap.add_argument("--json", help="write the full report JSON here")
    ap.add_argument("--cache-dir", help="cargo/target/log cache directory")
    ap.add_argument("--logs-dir", help="directory for raw cargo logs")
    ap.add_argument("--image", default=DEFAULT_IMAGE)
    ap.add_argument("--timeout", type=int, default=1800)
    ap.add_argument("--keep-temp", action="store_true")
    args = ap.parse_args()
    try:
        rep = grade(args)
    except Exception as exc:
        print(f"grader error: {exc}", file=sys.stderr)
        return 1
    print_summary(rep)
    return 0 if rep["passed"] else 2

if __name__ == "__main__":
    sys.exit(main())
