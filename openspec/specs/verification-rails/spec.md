# verification-rails Specification

## Purpose

Defines lightweight, machine-checked verification rails for `arlogi` including Class/Module Contracts v2, offline `./check` validation, property-based and secret-hygiene test nets, and ADR/PR-gate governance.

## Requirements

### Requirement: Class and module contracts with bidirectional AST verification

The repository SHALL maintain Class Contract v2 YAML files under `openspec/contracts/` for `LoggerFactory`, `JSONFileHandler`, `ArlogiSyslogHandler`, and `OtelBootstrap`, and SHALL provide a stdlib-AST + `pyyaml` validator at `scripts/check_contracts.py` enforcing schema validity, AST symbol and method existence, zero `forbidden_imports`, unique `INV-*` IDs, and bidirectional linkage with `@pytest.mark.invariant("INV-...")` tests.

#### Scenario: Validating repository contracts and invariant linkage

- **WHEN** `python scripts/check_contracts.py` runs against the repository
- **THEN** all 4 contracts and all 12 `INV-*` IDs pass schema, AST symbol/method, `forbidden_imports`, uniqueness, and bidirectional `@pytest.mark.invariant` checks with exit code 0

#### Scenario: Failing closed on contract violations

- **WHEN** `validate_contracts()` runs against a fixture with a missing target symbol or method, a forbidden absolute or relative import (including inside a function body), a duplicate `INV-*` ID, an untested contract `INV-*`, an unknown `@pytest.mark.invariant` ID, or an invalid schema
- **THEN** validation returns a non-empty list of descriptive errors and the CLI exits with status 1

#### Scenario: Skipping contract unit tests gracefully in sdist-only runs

- **WHEN** `tests/test_check_contracts.py` executes inside an unpacked `sdist` where `scripts/check_contracts.py` is absent
- **THEN** the test module skips gracefully without failing the suite

### Requirement: Unified offline check script and agent constitution

The repository SHALL provide a root `AGENTS.md` constitution aligned with `CLAUDE.md` (source-of-truth rules, OpenSpec lifecycle, Post-Incident Loop, strict English + en-dash typography, and prohibition on autonomous commits, pushes, bumps, or PyPI publishing) and an executable `./check` script running fast offline checks without network access.

#### Scenario: Running unified offline checks locally

- **WHEN** `./check` executes in a synced project environment
- **THEN** it runs `ruff check src/ tests/ scripts/`, `ruff format --check src/ tests/ scripts/`, `mypy src`, `python scripts/check_contracts.py`, `openspec validate --all --strict --no-interactive` (which must pass with zero warnings and zero failures when `openspec` is installed), and local `markdownlint` / `markdownlint-cli` (when installed), skipping absent optional CLI binaries gracefully without triggering network requests

### Requirement: Property-based formatter and secret-hygiene verification nets

The test suite SHALL register `invariant` and `spec` pytest markers and include bounded, deterministic Hypothesis tests in `tests/property/test_formatters_hypothesis.py` and secret-hygiene canaries in `tests/property/test_secret_canary.py` that run cleanly in both `no-otel` and `[otel]` environments.

#### Scenario: Fuzzing formatters, console rendering, and path containment

- **WHEN** `tests/property/test_formatters_hypothesis.py` runs with the `tests/conftest.py` deterministic Hypothesis profile (`max_examples=50`, `deadline=None`, `derandomize=True`, `database=None`) and `pytest.importorskip("hypothesis")`
- **THEN** `JSONFormatter`, `SyslogJSONFormatter`, `ColoredConsoleHandler` (`markup=False`), `JSONFileHandler._resolve_within_base()`, `_validate_prefix()`, and `TraceLogger._process_params()` uphold crash-free single-line framing, envelope protection, containment, and non-mutating `extra` across arbitrary Unicode, control characters, circular structures, and raising `__str__`/`__repr__` objects, and sdist test runs lacking `hypothesis` skip gracefully

#### Scenario: Verifying secret hygiene across no-otel and otel environments

- **WHEN** `tests/property/test_secret_canary.py` runs in `no-otel` or `[otel]`
- **THEN** the `pkgutil.walk_packages(arlogi.__path__, prefix="arlogi.")` dataclass canary catches `ImportError` only for `arlogi.otel.*` submodules in `no-otel` (re-raising core `arlogi.*` `ImportError`), asserts `LoggingConfig` is discovered, verifies every secret-named field uses `repr=False`, confirms `OTEL_EXPORTER_OTLP_HEADERS` never leaks into `LoggingConfig`, OTel `Resource` attributes, or formatted JSON logs, and runs OTLP endpoint redaction assertions under `[otel]` while skipping them cleanly via `pytest.importorskip` under `no-otel`

### Requirement: ADR governance and arlogi-tailored PR validator checklist

The repository SHALL provide `docs/adr/README.md` documenting the 4-question ADR trigger and template, `docs/development/pr-validator-checklist.md` with a 5-axis adversarial checklist tailored to `arlogi`, and `mkdocs.yml` `exclude_docs` entries for `adr/*` and `development/*` so `uv run mkdocs build --strict` remains warning-free.

#### Scenario: Building MkDocs strictly with ADR and development docs excluded

- **WHEN** `uv run mkdocs build --strict` runs after adding `docs/adr/README.md` and `docs/development/pr-validator-checklist.md`
- **THEN** the build exits 0 with zero warnings and `/openspec-gate` can discover `docs/development/pr-validator-checklist.md`
