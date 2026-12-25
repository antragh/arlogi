# Spec Delta: verification-rails

## MODIFIED Requirements

### Requirement: Unified offline check script and agent constitution

The repository SHALL provide a root `AGENTS.md` constitution aligned with `CLAUDE.md` (source-of-truth rules, OpenSpec lifecycle, Post-Incident Loop, strict English + en-dash typography, and prohibition on autonomous commits, pushes, bumps, or PyPI publishing) and an executable `./check` script running fast offline checks without network access.

#### Scenario: Running unified offline checks locally

- **WHEN** `./check` executes in a synced project environment
- **THEN** it runs `ruff check src/ tests/ scripts/`, `ruff format --check src/ tests/ scripts/`, `mypy src`, `python scripts/check_contracts.py`, `openspec validate --all --strict --no-interactive` (which must pass with zero warnings and zero failures when `openspec` is installed), and local `markdownlint` / `markdownlint-cli` (when installed), skipping absent optional CLI binaries gracefully without triggering network requests
