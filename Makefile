# Everything that must pass before a commit. It needs Rust, and uv for the Python part: https://docs.astral.sh/uv/
.PHONY: check rust python
check: rust python

rust:
	cargo fmt --check
	cargo clippy --all-targets -- -D warnings
	cargo test --quiet

python:
	uvx ruff format --check .
	uvx ruff check .
	uvx mypy
	python3 -m unittest
	uv run --no-project --python 3.9 python -m unittest
