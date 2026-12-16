SHELL := bash
.DEFAULT_GOAL := check
MIST ?= ../mist
export MIST
export BASELINE

.PHONY: check lint test verify inputs setup dev decisions compare bundle
check: lint test verify

node_modules/.package-lock.json: package-lock.json package.json
	npm ci --cache .cache/npm --ignore-scripts --no-audit --no-fund

lint: node_modules/.package-lock.json
	ruff check scripts tests
	ruff format --check scripts tests
	nixfmt --check nix/flake.nix
	uv lock --project vllm --check --offline
	node_modules/.bin/eslint --max-warnings=0 scripts/*.mjs tests/*.mjs eslint.config.mjs
	node_modules/.bin/prettier --check scripts/*.mjs tests/*.mjs eslint.config.mjs package.json
	shellcheck scripts/*.sh
	for file in scripts/*.mjs; do node --check "$$file" || exit 1; done

test:
	PYTHONPATH=scripts python3 -m unittest discover -s tests -v
	node --test tests/*.test.mjs

inputs:
	bash scripts/inputs.sh

verify: inputs
	sha256sum --check study/SHA256SUMS
	node scripts/decisions.mjs inputs/hard.jsonl --check-inputs
	set -o pipefail; python3 scripts/report.py | diff -u study/RESULTS.md -

setup: inputs
	python3 scripts/weights.py
	bash scripts/prepare.sh

decisions: inputs
dev decisions compare:
	python3 scripts/run.py $@

bundle: check
	tar --sort=name --mtime=@0 --owner=0 --group=0 --numeric-owner --exclude=__pycache__ \
	    -czf benchmarks.tar.gz README.md Makefile inputs.sha256 \
	    scripts study tests nix vllm/pyproject.toml vllm/uv.lock package*.json ruff.toml eslint.config.mjs .prettierrc
