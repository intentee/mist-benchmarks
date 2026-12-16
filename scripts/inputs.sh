#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
base=https://raw.githubusercontent.com/fstandhartinger/jevbench/609a664e81f46e03731600bd7bd9f1b7a61257c5
mkdir -p inputs
download() {
    if [[ ! -s "$2" ]]; then
        curl --fail --location --retry 3 "$base/$1" --output "$2.partial"
        mv "$2.partial" "$2"
    fi
}
download datasets/public/hard.jsonl inputs/hard.jsonl
download results/v1.2/jevbench-v1.2-per-task.json inputs/jev.json
sha256sum --check inputs.sha256
