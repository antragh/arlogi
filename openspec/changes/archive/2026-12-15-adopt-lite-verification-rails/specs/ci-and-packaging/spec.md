## MODIFIED Requirements

### Requirement: Automated pull-request and branch CI quality gates

The repository SHALL provide CI and release-test workflows enforcing `ruff check src/ tests/ scripts/`, `ruff format --check src/ tests/ scripts/`, `mypy src`, and `python scripts/check_contracts.py` on the `[otel]` lint leg, alongside core-only (`no-otel`) and `[otel]` `pytest` suites using frozen lockfile resolution. Both legs MUST exclude the `dev` and `docs` groups, MUST keep `no-otel` free of `opentelemetry-sdk`, and MUST NOT re-sync environments when running tools.

#### Scenario: Verifying core-only and OTEL test matrix on pull requests

- **WHEN** a pull request or push to `master` runs `.github/workflows/ci.yml` (or a release runs `.github/workflows/publish.yml`)
- **THEN** the `Full Suite + Lint (otel)` leg runs `ruff check src/ tests/ scripts/`, `ruff format --check src/ tests/ scripts/`, `mypy src`, `python scripts/check_contracts.py`, and `[otel]` `pytest`, while `Core Only (no-otel)` runs `no-otel` `pytest`, and neither leg installs the `dev` group, `commitizen`, `radon`, or any `docs` group package

#### Scenario: Core-only job environment excludes the OTEL SDK and dev tooling

- **WHEN** `uv sync --dry-run --frozen --no-dev --group test` is resolved against the committed `uv.lock`
- **THEN** the planned environment contains the project, `rich`, and `test` group packages (including `mypy`, `hypothesis`, and `pyyaml`) only, with no `opentelemetry-sdk`, `mkdocs-material`, `commitizen`, or `radon`

#### Scenario: Tool invocations do not re-install the default group

- **WHEN** any CI, release-test, or docs-deploy step runs a tool through `uv run` after the install step
- **THEN** the invocation passes `--no-sync`, does not perform a project sync, and leaves the installed environment unchanged
