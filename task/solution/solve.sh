#!/usr/bin/env bash
# Reference solution for clawhunt pid 8252 (apalis Shared sink data-loss bug).
# Source fix is the unmodified upstream fix diff (apalis commit 885ff13, MIT).
set -euo pipefail
cd /app
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

git apply --whitespace=nowarn "$HERE/fix.patch" 2>/dev/null || patch -p1 < "$HERE/fix.patch"
mkdir -p apalis-core/tests
cp "$HERE/regression_shared_sink.rs" apalis-core/tests/regression_shared_sink.rs
cp "$HERE/ROOT_CAUSE.md" ROOT_CAUSE.md

# Optional upstream changelog entry (kept short so the reference stays in scope).
printf '%s\n' '- **fix (core)**: drain shared sink buffers before flush and close ([#798](https://github.com/apalis-dev/apalis/pull/798))' >> CHANGELOG.md

echo 'reference solution applied'
