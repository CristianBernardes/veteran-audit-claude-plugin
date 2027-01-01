# Everything that must pass before a commit. It needs Rust, and uv for the Python part: https://docs.astral.sh/uv/
# The parts do not depend on each other, so they run at the same time.
MAKEFLAGS += --jobs=4 --output-sync=target

.PHONY: check format rust ruff mypy unittest unittest-oldest
check: format rust ruff mypy unittest unittest-oldest

format:
	+cargo fmt --check

rust:
	+cargo clippy --quiet --all-targets -- -D warnings
	+cargo test --quiet

ruff:
	uvx ruff format --check .
	uvx ruff check .

mypy:
	uvx mypy

unittest:
	python3 -m unittest

unittest-oldest:
	uv run --no-project --python 3.9 python -m unittest
