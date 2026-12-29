#!/usr/bin/env bash
# Harbor verifier entry point. /tests exists only at verify time.
set -uo pipefail
cd /app
mkdir -p /logs/verifier 2>/dev/null || true
export CARGO_NET_OFFLINE=true

mkdir -p /app/apalis-core/tests
cp /tests/hidden_shared_sink.rs /app/apalis-core/tests/zz_hidden_shared_sink.rs
echo '=== hidden behavioural suite ==='
cargo test -p apalis-core --features shared --test zz_hidden_shared_sink -- --test-threads=1
rc_hidden=$?
echo '=== existing apalis-core unit tests ==='
cargo test -p apalis-core --all-features --lib
rc_lib=$?
if [ "$rc_lib" -ne 0 ]; then
  echo '=== retrying existing unit tests once (known upstream timing-sensitive test) ==='
  cargo test -p apalis-core --all-features --lib
  rc_lib=$?
fi

echo "rc_hidden=$rc_hidden rc_lib=$rc_lib"
if [ "$rc_hidden" -eq 0 ] && [ "$rc_lib" -eq 0 ]; then
  echo 1 > /logs/verifier/reward.txt 2>/dev/null || true
  exit 0
else
  echo 0 > /logs/verifier/reward.txt 2>/dev/null || true
  exit 1
fi
