# API and Data Flow Rules

## Python Environment
* Use `uv` as the default Python package and environment manager.
* Prefer:
  * `uv add`
  * `uv remove`
  * `uv sync`
  * `uv run`
* Avoid raw `pip install` unless explicitly requested.
* Keep dependencies declared in `pyproject.toml`.
* Keep `uv.lock` authoritative and reproducible.
* Do not introduce undeclared ad-hoc dependencies.
* Separate runtime and development dependencies correctly.

## Dependency Policy
* Prefer fewer dependencies.
* Avoid large frameworks unless justified.
* Avoid dependencies for trivial functionality.
* Prefer mature and well-maintained libraries.
* Remove unused dependencies promptly.

## Code Standards
* Prefer standard library solutions first.
* Use type hints where useful.
* Prefer dataclasses or Pydantic models over loose dictionaries.
* Avoid metaprogramming unless absolutely necessary.
* Avoid mutable global state.
* Keep imports explicit and organized.
