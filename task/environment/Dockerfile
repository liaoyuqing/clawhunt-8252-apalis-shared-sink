FROM rust:1.90-bookworm

# git is used for the baseline commit; python3 is only for optional local tooling.
RUN apt-get update \
    && apt-get install -y --no-install-recommends git python3 ca-certificates \
    && rm -rf /var/lib/apt/lists/*

# rustfmt and clippy are required by the rubric (code-style dimension).
RUN rustup component add rustfmt clippy

WORKDIR /app
COPY repo/ /app/

# One baseline commit only: the upstream fix commit is intentionally absent.
RUN git init -q \
    && git config user.email baseline@example.invalid \
    && git config user.name baseline \
    && git add -A \
    && git commit -q -m "apalis baseline snapshot" \
    && cargo test -p apalis-core --all-features --no-run

# crates are now cached; the evaluation container has no network.
ENV CARGO_NET_OFFLINE=true
ENV CARGO_HOME=/usr/local/cargo
ENV CARGO_INCREMENTAL=0
ENV CARGO_BUILD_JOBS=2
