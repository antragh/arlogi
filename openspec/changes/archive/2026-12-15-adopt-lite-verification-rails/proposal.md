# Proposal

## Why

`arlogi` is a foundational PyPI logging and optional OpenTelemetry helper library with strict lifecycle and security invariants (zero-handler-window atomic swaps, `sys.modules`-only test mode, `base_dir` path containment, Python 3.13.18+ syslog socket liveness fail-fast from commit `2950609`, SDK-free OTel import isolation, and non-hijack of external global OTel providers). However, the repository currently lacks static type checking (`mypy`), machine-checked class/module contracts, property-based formatter fuzzing, secret-leak canaries (notably `_validate_otlp_endpoint()` currently interpolates raw URLs with embedded credentials or query tokens into `ValueError`), a unified offline `./check` runner, a root `AGENTS.md` constitution, and ADR/PR-gate checklists.

## What Changes

1. **Constitution & Unified Offline `./check`:**
   - Add root `AGENTS.md` aligned with `CLAUDE.md` (source-of-truth rules, OpenSpec lifecycle, `./check`, Post-Incident Loop, strict English-only + en-dash typography, and hard prohibition on autonomous `git commit`, `git push`, `uv run cz bump`, or PyPI publishing).
   - Add an executable `./check` script running fast offline checks: `ruff check src/ tests/ scripts/`, `ruff format --check src/ tests/ scripts/`, `mypy src`, `python scripts/check_contracts.py`, `openspec validate --all --no-interactive` (when `openspec` is installed), and local `markdownlint` / `markdownlint-cli` (skipping gracefully when absent so `./check` remains 100% offline-safe).
   - Add `mypy`, `hypothesis`, and `pyyaml` to `[dependency-groups].test` in `pyproject.toml`, configure `[tool.mypy]` for Python 3.13 (including targeted overrides for untyped stubs such as `google.protobuf.*`), and register `invariant` and `spec` pytest markers under `[tool.pytest.ini_options]`.
   - Wire `ruff` (including `scripts/`), `mypy src`, and `python scripts/check_contracts.py` into the `run-lint == 'true'` (`Full Suite + Lint (otel)`) leg of `.github/workflows/ci.yml` and `.github/workflows/publish.yml`, keeping `Core Only (no-otel)` free of `opentelemetry-sdk` and both legs free of `dev`/`docs` packages. Synchronize `README.md` and `docs/DEVELOPER_GUIDE.md`.

2. **4 Focused Class/Module Contracts v2 & Lean AST Validator (`scripts/check_contracts.py`):**
   - Author 4 YAML contracts under `openspec/contracts/`: `LoggerFactory.yaml`, `JSONFileHandler.yaml`, `ArlogiSyslogHandler.yaml`, and `OtelBootstrap.yaml`, locking 12 `INV-*` invariants and `forbidden_imports` boundaries.
   - Implement a stdlib-AST + `pyyaml` validator at `scripts/check_contracts.py` (with `C901 <= 10`) enforcing contract YAML schema, AST existence of each target symbol and `public_contracts[*].method`, zero `forbidden_imports` (absolute and relative, top-level and function-scoped), global `INV-*` uniqueness, and strict bidirectional linkage with `@pytest.mark.invariant("INV-...")` decorators in `tests/`.
   - Add positive and negative unit tests in `tests/test_check_contracts.py` (skipping gracefully only when `scripts/check_contracts.py` is absent in an sdist-only test run).

3. **High-ROI Verification Nets (`tests/property/` + OTLP Endpoint Error Redaction):**
   - Add bounded, deterministic Hypothesis property/fuzz tests in `tests/property/test_formatters_hypothesis.py` covering `JSONFormatter`, `SyslogJSONFormatter`, `ColoredConsoleHandler` (`markup=False` default), `base_dir` and `_validate_prefix` containment, and non-mutating `extra` merging.
   - Sanitize embedded URL credentials (`user:pass@`), query strings, fragments, `;` parameter segments, and control-character tails in `_validate_otlp_endpoint()` error messages in `src/arlogi/otel/bootstrap.py` while preserving the `"Invalid OTLP endpoint"` `ValueError` contract.
   - Add `tests/property/test_secret_canary.py` verifying OTLP endpoint error redaction, `OTEL_EXPORTER_OTLP_HEADERS` non-leakage, and a `pkgutil`-based dataclass secret-field canary (`repr=False`) that runs in both `no-otel` and `[otel]` environments.
   - Link `@pytest.mark.invariant("INV-...")` across all 12 invariants in new and existing tests (including adding an external `MeterProvider` non-hijack test in `tests/test_otel_metrics.py`).

4. **ADR & Cross-Model Gate Readiness:**
   - Add `docs/adr/README.md` documenting the 4-question ADR trigger and template.
   - Add `docs/development/pr-validator-checklist.md` with a 5-axis adversarial checklist tailored to `arlogi` for automatic discovery by `/openspec-gate`.
   - Add `adr/*` and `development/*` to `exclude_docs` in `mkdocs.yml` so `uv run mkdocs build --strict` remains green with zero warnings.

## Capabilities

### New Capabilities

- `verification-rails`: Class/module YAML contracts (`openspec/contracts/*.yaml`), AST contract validator (`scripts/check_contracts.py`), unified offline `./check`, root `AGENTS.md`, Hypothesis formatter/containment property tests, secret-hygiene canaries, ADR governance, and PR validator checklist.

### Modified Capabilities

- `ci-and-packaging`: Extend the `Full Suite + Lint (otel)` CI and release-test leg with `ruff` over `scripts/`, `mypy src`, and `python scripts/check_contracts.py`, while adding `mypy`, `hypothesis`, and `pyyaml` to `[dependency-groups].test` and preserving `no-otel` and `sdist` isolation.
- `documentation-sync`: Update `Contributor commands match CI gates` so `README.md` and `docs/DEVELOPER_GUIDE.md` mirror the updated CI checks and `./check`.
- `otel-lifecycle`: Require `_validate_otlp_endpoint()` `ValueError` messages to redact embedded URL credentials, query strings, fragments, `;` params, and control-character tails while preserving the `"Invalid OTLP endpoint"` contract.

## Impact

- **Affected Code & Config:** `src/arlogi/otel/bootstrap.py` (error-message sanitization only), `pyproject.toml`, `uv.lock`, `.github/workflows/ci.yml`, `.github/workflows/publish.yml`, `mkdocs.yml`, `README.md`, `docs/DEVELOPER_GUIDE.md`, and new governance/contract/script/test files (`AGENTS.md`, `check`, `openspec/contracts/*.yaml`, `scripts/check_contracts.py`, `tests/test_check_contracts.py`, `tests/property/*`, `docs/adr/README.md`, `docs/development/pr-validator-checklist.md`, plus `@pytest.mark.invariant` markers on existing tests).
- **Compatibility & Zero Breaking Changes:** Zero breaking changes to `arlogi`'s public API, exports, signatures (`ArlogiSyslogHandler(..., facility: int | str)` unchanged), or default runtime behavior. Core runtime `[project].dependencies` remains `rich` only; `opentelemetry-*` stays in `[project.optional-dependencies].otel`; `sdist` remains lean (`/src`, `/tests`, `/README.md`, `/LICENSE`, `/pyproject.toml`).
- **Non-Goals (Out of Scope):**
  - Do NOT add `external-assumptions.yaml` or `ApiContractChecker`.
  - Do NOT touch or archive `openspec/changes/add-console-path-layout-and-env-overrides/`.
  - Do NOT rewrite pre-existing canonical specs (`documentation-sync`, `json-handlers-and-rotation`, `logging-configuration`, `otel-lifecycle`) to silence pre-existing `>500 char` warnings.
  - Do NOT bump version, run `uv run cz bump`, tag, commit, push, or publish to PyPI.
