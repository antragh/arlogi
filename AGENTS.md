# Repository Agent Constitution (`arlogi`)

This file defines binding engineering, verification, and safety rules for AI agents and contributors working in `arlogi`, aligned with `CLAUDE.md`.

## Source of Truth

- Live source code under `src/` and OpenSpec specifications under `openspec/specs/` are the authoritative sources of truth for behavior, architecture, and invariants.
- Machine-checked Class/Module Contracts v2 under `openspec/contracts/*.yaml` lock core module boundaries, forbidden imports, and `INV-*` invariants enforced by `scripts/check_contracts.py`.
- Keep documentation under `docs/` and `README.md` synchronized with `src/`, `openspec/specs/`, and `.github/workflows/`.

## OpenSpec Lifecycle

- Use the OpenSpec workflow (`propose` -> `apply` -> `archive`) for non-trivial behavioral, architectural, or governance changes.
- Validate new changes strictly before apply (`openspec validate <change> --strict --no-interactive`) and validate the repository cleanly (`openspec validate --all --strict --no-interactive`).
- Never modify or archive unrelated active changes under `openspec/changes/`.

## Verification Rails (`./check` & Tests)

- Run `./check` for fast, 100% offline verification:
  - `uv run --no-sync ruff check src/ tests/ scripts/`
  - `uv run --no-sync ruff format --check src/ tests/ scripts/`
  - `uv run --no-sync mypy src`
  - `uv run --no-sync python scripts/check_contracts.py`
  - `openspec validate --all --strict --no-interactive` (when `openspec` is installed)
  - Local `markdownlint` / `markdownlint-cli` (when installed; never invokes `npx`)
- Run `uv run --no-sync pytest` for the full test suite (including `[otel]` and `tests/property/`).
- Verify optional-dependency isolation with `uv sync --dry-run --frozen --no-dev --group test` (must exclude `opentelemetry-sdk`, `mkdocs-material`, `commitizen`, and `radon`).
- Verify documentation with `uv run --no-sync mkdocs build --strict`.

## Post-Incident Loop

- Every production bug fix or regression fix MUST add a targeted regression test.
- When an incident violates a core boundary, lifecycle guarantee, or security invariant, codify or tighten an `INV-*` invariant in `openspec/contracts/*.yaml` and link it via `@pytest.mark.invariant("INV-...")`.

## Authoring & Typography

- Every file persisted to disk – source code, tests, OpenSpec artifacts, contracts, documentation, and scripts – MUST be written strictly in English.
- Prefer en-dashes (`–`) over em-dashes in all files, Markdown docs, specs, and prose.
- Keep `ruff` cyclomatic complexity `C901 <= 10` across `src/`, `tests/`, and `scripts/`.

## Hard Prohibitions (Autonomous Actions)

- Agents MUST NOT autonomously run `git commit`, `git push`, `uv run cz bump`, create git tags, or publish to PyPI.
- Follow `CLAUDE.md` for human-driven Conventional Commits and Commitizen releases (`uv run cz bump` + `git push origin master --tags`).
