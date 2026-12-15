# Tasks

## 1. Tooling, Constitution & Unified Offline `./check`

- [x] 1.1 Update `pyproject.toml`: add `mypy`, `hypothesis`, and `pyyaml` to `[dependency-groups].test`; add `[tool.mypy]` for Python 3.13 with `[[tool.mypy.overrides]]` for `google.protobuf.*`; register `invariant` and `spec` markers under `[tool.pytest.ini_options]`; update `openspec/config.yaml` (`ty` -> `mypy`); regenerate `uv.lock` cleanly (`uv lock --check` passes); establish a clean `mypy src` baseline using annotation-only edits in `src/arlogi/` if needed (zero runtime changes).
- [x] 1.2 Create root `AGENTS.md` aligned with `CLAUDE.md` (source-of-truth rules, OpenSpec lifecycle, `./check`, Post-Incident Loop, strict English-only + en-dash typography, and hard prohibition on autonomous `git commit`, `git push`, `uv run cz bump`, or PyPI publishing).
- [x] 1.3 Create executable `./check` (`chmod +x check`) running fast offline checks: `uv run --no-sync ruff check src/ tests/ scripts/`, `uv run --no-sync ruff format --check src/ tests/ scripts/`, `uv run --no-sync mypy src`, `uv run --no-sync python scripts/check_contracts.py`, `openspec validate --all --no-interactive` (when `openspec` is installed), and local `markdownlint` / `markdownlint-cli` (skipping gracefully when absent without network access).
- [x] 1.4 Update `.github/workflows/ci.yml` and `.github/workflows/publish.yml` so the `run-lint == 'true'` (`Full Suite + Lint (otel)`) leg runs `ruff check src/ tests/ scripts/`, `ruff format --check src/ tests/ scripts/`, `mypy src`, and `python scripts/check_contracts.py` with `uv run --no-sync`, keeping `Core Only (no-otel)` free of `opentelemetry-sdk` and both legs free of `dev`/`docs` packages.

## 2. Class/Module Contracts v2 & AST Validator

- [x] 2.1 Author the 4 Class/Module Contract v2 YAML files under `openspec/contracts/`: `LoggerFactory.yaml` (`INV-FACTORY-001..003`), `JSONFileHandler.yaml` (`INV-JSON-001..003`), `ArlogiSyslogHandler.yaml` (`INV-SYSLOG-001..002`), and `OtelBootstrap.yaml` (`INV-OTEL-001..004`).
- [x] 2.2 Implement lean stdlib-AST + `pyyaml` validator at `scripts/check_contracts.py` (with `C901 <= 10` per function) verifying contract schema, AST symbol and `public_contracts[*].method` existence, zero `forbidden_imports` (absolute and relative, top-level and function-scoped), global `INV-*` uniqueness, and strict bidirectional linkage by scanning all `*.mark.invariant` / `mark.invariant` `ast.Call` nodes across `tests/` (covering decorators, `pytestmark` lists/tuples, and `pytest.param(..., marks=...)`).
- [x] 2.3 Add positive and negative unit tests in `tests/test_check_contracts.py` (covering real repo validation plus missing symbol/method, forbidden absolute/relative import, duplicate `INV-*`, untested `INV-*`, unknown `@pytest.mark.invariant`, and invalid schema), skipping gracefully only when `scripts/check_contracts.py` is absent in an sdist-only test run.

## 3. OTLP Error Redaction & Verification Nets

- [x] 3.1 Sanitize embedded URL credentials (`user:pass@`), query strings, fragments, `;` params, whitespace/Unicode `Cc` control characters (C0, DEL, C1), and non-`str` inputs in `_validate_otlp_endpoint()` and `_validate_netloc_port()` in `src/arlogi/otel/bootstrap.py` using redact-before-truncate, wrapping `urlparse(endpoint)` (catching Python 3.13 NFKC-netloc and malformed IPv6 `ValueError`) and changing `bootstrap.py:40` `from exc` to `from None`, while preserving the `"Invalid OTLP endpoint"` `ValueError` contract and all valid/invalid URL semantics.
- [x] 3.2 Register a deterministic `arlogi` Hypothesis profile (`max_examples=50`, `deadline=None`, `derandomize=True`, `database=None`) in `tests/conftest.py` (guarded for missing `hypothesis`) and add `tests/property/test_formatters_hypothesis.py` (with `pytest.importorskip("hypothesis")`) covering `JSONFormatter`, `SyslogJSONFormatter`, `ColoredConsoleHandler` (`markup=False`), `JSONFileHandler._resolve_within_base()`, `_validate_prefix()`, and non-mutating `TraceLogger._process_params()`.
- [x] 3.3 Add `tests/property/test_secret_canary.py` verifying OTLP endpoint error redaction without thread leaks (including passwords containing `;`, space, `?`, `#`, `/`, C1 `\x9b`, and NFKC-unstable userinfo chars), `OTEL_EXPORTER_OTLP_HEADERS` non-leakage into `LoggingConfig`, OTel `Resource` attributes, and JSON logs, and a `pkgutil`-based dataclass secret-field canary (`repr=False`) that catches `ImportError` only for `arlogi.otel.*` in `no-otel` environments while asserting `LoggingConfig` is discovered.
- [x] 3.4 Add `test_setup_metrics_preserves_external_global_provider` in `tests/test_otel_metrics.py` and link `@pytest.mark.invariant("INV-...")` decorators across all 12 `INV-*` IDs in new and existing tests.

## 4. ADR Governance, PR Validator Checklist & Docs Sync

- [x] 4.1 Add `docs/adr/README.md` documenting the 4-question ADR trigger and template.
- [x] 4.2 Add `docs/development/pr-validator-checklist.md` with a 5-axis adversarial checklist tailored to `arlogi`.
- [x] 4.3 Add `adr/*` and `development/*` to `exclude_docs` in `mkdocs.yml`.
- [x] 4.4 Synchronize `README.md` and `docs/DEVELOPER_GUIDE.md` to mirror the updated CI commands (`ruff` including `scripts/`, `mypy src`, `python scripts/check_contracts.py`, `./check`, `uv run pytest`, `uv run mkdocs build --strict`).

## 5. Verification & Quality Gates

- [x] 5.1 Run `./check` and verify `ruff check src/ tests/ scripts/`, `ruff format --check src/ tests/ scripts/`, `mypy src`, `python scripts/check_contracts.py`, and `openspec validate --all --no-interactive` all pass cleanly.
- [x] 5.2 Run `uv run --no-sync pytest` (with `[otel]` installed) and verify all tests pass with zero warnings/regressions.
- [x] 5.3 Verify `no-otel` isolation (`uv sync --dry-run --frozen --no-dev --group test` excludes `opentelemetry-sdk`, `mkdocs-material`, `commitizen`, and `radon`, and `pytest` passes in a `no-otel` environment).
- [x] 5.4 Run `uv run mkdocs build --strict`, `uv lock --check`, and inspect `uv build --sdist` contents (`/src`, `/tests`, `/README.md`, `/LICENSE`, `/pyproject.toml` only).
