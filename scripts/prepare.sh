#!/usr/bin/env bash
# Install the two reference engines outside the timed protocols.
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p .cache/basalt
archive=.cache/basalt-0.8.0.tar.gz
if [[ ! -s "$archive" ]]; then
    curl --fail --location --retry 3 -o "$archive.partial" \
      https://github.com/jesdga95/basalt/releases/download/v0.8.0/basalt-v0.8.0-linux-x64.tar.gz
    mv "$archive.partial" "$archive"
fi
echo "f398fc998b1d54136c400684607c6e0ee2bb2c4169f179c700976c7da0da85bd  $archive" | sha256sum --check
tar xzf "$archive" --strip-components=1 -C .cache/basalt
uv sync --project .cache/basalt --frozen --no-dev
uv sync --project vllm --frozen --no-dev
python3 scripts/check_runtime.py
