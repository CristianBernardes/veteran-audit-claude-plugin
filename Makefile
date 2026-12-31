# Everything that must pass before a commit. It needs uv: https://docs.astral.sh/uv/
.PHONY: check
check:
	uvx ruff format --check .
	uvx ruff check .
	uvx mypy
	python3 -m unittest
	uv run --no-project --python 3.9 python -m unittest
