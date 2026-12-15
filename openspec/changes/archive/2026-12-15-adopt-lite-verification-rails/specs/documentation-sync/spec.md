## MODIFIED Requirements

### Requirement: Contributor commands match CI gates

`README.md` and `docs/DEVELOPER_GUIDE.md` SHALL document the same lint, format-check, type-check, contract-check, test, and strict documentation-build commands and dependency-isolation flags that CI enforces, plus `./check` for local offline verification. `docs/DEVELOPER_GUIDE.md` release instructions SHALL match Commitizen + tag-triggered automation in `CLAUDE.md`.

#### Scenario: README development section mirrors CI

- **WHEN** a contributor reads the `README.md` Development section
- **THEN** it lists `./check`, `uv run ruff check src/ tests/ scripts/`, `uv run ruff format --check src/ tests/ scripts/`, `uv run mypy src`, `uv run python scripts/check_contracts.py`, `uv run pytest`, and `uv run mkdocs build --strict`

#### Scenario: Developer guide CI snippet mirrors the workflow

- **WHEN** the GitHub Actions snippet in `docs/DEVELOPER_GUIDE.md` is compared with `.github/workflows/ci.yml`
- **THEN** both use the same `permissions: contents: read`, `no-otel`/`otel` matrix legs, dependency-isolation flags (`--frozen --no-dev`, `--no-sync`), and `ruff` (`src/ tests/ scripts/`), `mypy src`, and `python scripts/check_contracts.py` checks on the `run-lint == 'true'` leg

#### Scenario: Developer guide commands and release checklist match CI and CLAUDE.md

- **WHEN** `docs/DEVELOPER_GUIDE.md` contributor commands and release checklist are compared against `.github/workflows/ci.yml`, `.github/workflows/publish.yml`, and `CLAUDE.md`
- **THEN** contributor commands include `./check`, `src/ tests/ scripts/` for `ruff`, `mypy src`, `python scripts/check_contracts.py`, and `uv run mkdocs build --strict`, and the release checklist prescribes `uv run cz bump` + tag push rather than manual edits and local `uv publish`
