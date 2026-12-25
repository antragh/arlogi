# Spec Delta: documentation-sync

## MODIFIED Requirements

### Requirement: Contributor commands match CI gates

`README.md` and `docs/DEVELOPER_GUIDE.md` SHALL document the same lint, format-check, type-check, contract-check, test, and strict documentation-build commands and dependency-isolation flags that CI enforces, plus `./check` for local offline verification. `docs/DEVELOPER_GUIDE.md` release instructions SHALL match Commitizen + tag-triggered automation in `CLAUDE.md`, including the actual `publish.yml` PyPI credential mechanism and trigger.

#### Scenario: README development section mirrors CI

- **WHEN** a contributor reads the `README.md` Development section
- **THEN** it lists `./check`, `uv run --no-sync ruff check src/ tests/ scripts/`, `uv run --no-sync ruff format --check src/ tests/ scripts/`, `uv run --no-sync mypy src`, `uv run --no-sync python scripts/check_contracts.py`, `uv run --no-sync pytest`, and `uv run --no-sync mkdocs build --strict`

#### Scenario: Developer guide CI snippet mirrors the workflow

- **WHEN** the GitHub Actions snippet in `docs/DEVELOPER_GUIDE.md` is compared with `.github/workflows/ci.yml`
- **THEN** both use the same `permissions: contents: read`, `no-otel`/`otel` matrix legs, dependency-isolation flags (`--frozen --no-dev`, `--no-sync`), and `ruff` (`src/ tests/ scripts/`), `mypy src`, and `python scripts/check_contracts.py` checks on the `run-lint == 'true'` leg

#### Scenario: Developer guide commands and release checklist match CI and CLAUDE.md

- **WHEN** `docs/DEVELOPER_GUIDE.md` contributor commands and release checklist are compared against `.github/workflows/ci.yml`, `.github/workflows/publish.yml`, and `CLAUDE.md`
- **THEN** contributor commands include `./check`, `src/ tests/ scripts/` for `ruff`, `mypy src`, `python scripts/check_contracts.py`, and `uv run --no-sync mkdocs build --strict`, and the release checklist prescribes `uv run cz bump` + tag push rather than manual edits and local `uv publish`

#### Scenario: Release documentation names the actual PyPI credential mechanism

- **WHEN** the release section of `docs/DEVELOPER_GUIDE.md` is compared with `.github/workflows/publish.yml`
- **THEN** it documents publication via `pypa/gh-action-pypi-publish` authenticated with the `PYPI_API_TOKEN` repository secret on `v*` tag pushes, and never claims Trusted Publishing or OIDC

## REMOVED Requirements

### Requirement: Accurate security and configuration documentation

**Reason**: Body exceeds 500 characters by bundling configuration-API accuracy, formatter/envelope/color accuracy, and infrastructure-metadata omission; split into three single-behavior requirements for `openspec validate --strict` (DA-007).
**Migration**: Behaviors now specified by "Accurate configuration API documentation", "Accurate formatter, envelope, and console color documentation", and "Published documentation omits internal infrastructure metadata"; every original scenario is carried over unchanged or split without loss.

### Requirement: Complete arlogi.otel documentation and MkDocs reference coverage

**Reason**: Body exceeds 500 characters by bundling otel export documentation coverage with the MkDocs anchor-validation configuration requirement (DA-007).
**Migration**: Behaviors now specified by "Complete arlogi.otel public export documentation" and "MkDocs anchor link validation at warn level".

## ADDED Requirements

### Requirement: Accurate configuration API documentation

Published documentation (`README.md` and `docs/`, including published `docs/C4-Documentation/` pages and `docs/C4-Documentation/apis/arlogi-api.yaml`) SHALL accurately document `sys.modules`-only `is_test_mode()`, `json_file_base_dir` containment, `LoggingConfigBuilder`, `setup_logging(config=...)`, `LoggerFactory.apply_config()`, `rotate_json_logger()`, `JSONFileHandler` rotation and `base_dir` parameters, and the `ColoredConsoleHandler` `markup=False` default.

#### Scenario: Following documented configuration and security guides without errors

- **WHEN** a user follows the documented `ArlogiSyslogHandler`, `level_styles`, `module_levels`, `caller_depth`, and `json_file_base_dir` examples
- **THEN** every documented parameter name, type, and JSON output key matches the runtime implementation

#### Scenario: Logger method signatures show the real caller_depth default

- **WHEN** a reader consults the documented logger method signatures in `docs/API_REFERENCE.md`
- **THEN** every method, including `fatal`, shows `caller_depth=None` as the default

#### Scenario: Syslog fallback is described per address type

- **WHEN** a reader consults the `ArlogiSyslogHandler` fallback behavior (including `docs/ARCHITECTURE.md` Error Boundaries)
- **THEN** the documentation states that silent degradation applies only to the default `/dev/log` address and that initialization errors for custom addresses are raised to the caller

#### Scenario: Module-level overrides in examples take effect

- **WHEN** the multi-environment `module_levels` example in `docs/CONFIGURATION_GUIDE.md` is evaluated for the production environment
- **THEN** the explicit production overrides (for example `<app>.auth` = `ERROR`, `<app>.api` = `WARNING`) are the values passed to `setup_logging()`

#### Scenario: Documented lint rules match the ruff configuration

- **WHEN** a reader compares the rule table in `docs/DEVELOPER_GUIDE.md` with `.ruff.toml`
- **THEN** every listed rule or rule family is selected in `.ruff.toml`

#### Scenario: Public configuration API has runnable examples

- **WHEN** a reader searches the hand-authored guides for `LoggingConfigBuilder`, `LoggerFactory.apply_config()`, `rotate_json_logger()`, and `json_file_base_dir`/`base_dir`
- **THEN** each has at least one runnable example whose parameter names match the runtime signatures

### Requirement: Accurate formatter, envelope, and console color documentation

Published documentation (`README.md` and `docs/`, including published `docs/C4-Documentation/` pages and `docs/C4-Documentation/apis/arlogi-api.yaml`) SHALL accurately document valid configuration parameter types/keys, the actual JSON envelope fields (including `exception`), the `stderr` default for `get_json_logger()`, atomic handler rollback/re-raising, and the actual `ColoredConsoleHandler` default colors.

#### Scenario: Published documentation matches runtime output contracts

- **WHEN** `README.md`, `mkdocs.yml`, and published pages under `docs/C4-Documentation/` are inspected
- **THEN** `c4-component-core-logging.md`/`c4-container.md` document real JSON envelope keys and `setup_logging()` without false deprecation, `c4-code-tests-example.md` uses `caller_depth`, `c4-code-src-arlogi.md` reflects `sys.modules`-only `is_test_mode()`, `apis/arlogi-api.yaml` states `stderr` for `get_json_logger`, and `docs/API_REFERENCE.md` lists `exception` in the protected JSON envelope

### Requirement: Published documentation omits internal infrastructure metadata

Published documentation (`README.md` and `docs/`, including published `docs/C4-Documentation/` pages and `docs/C4-Documentation/apis/arlogi-api.yaml`) MUST NOT disclose internal private IP addresses, SSH credentials/key paths, internal server docroots, or local workstation paths, and SHALL exclude or remove C4 pages documenting gitignored directories (`docs/scripts/`, `subdir/`) and any narrative describing their build, deployment, or manual `uv publish` pipelines.

#### Scenario: Published C4 documentation omits internal metadata and fictitious pipelines

- **WHEN** published pages under `docs/C4-Documentation/` are searched
- **THEN** `c4-code-docs-scripts.md` and `c4-code-subdir.md` are absent, zero private IPs (`192.168.168.5`), SSH key paths, `/opt/c/nginx` paths, or local `/opt/Code/...` workstation paths appear, and no page references `docs/scripts/build_pub.sh`, `docs/scripts/gen_ref_pages.py`, SSH/rsync documentation deployment, or manual `uv publish` as a real pipeline

### Requirement: Complete arlogi.otel public export documentation

`README.md`, `docs/USER_GUIDE.md`, `docs/API_REFERENCE.md`, `docs/ARCHITECTURE.md`, and `mkdocs.yml` SHALL document all 9 public exports of `arlogi.otel` (`setup_tracing`, `shutdown_tracing`, `setup_metrics`, `shutdown_metrics`, `install_log_correlation`, `set_trace_modules`, `traced`, `RotatingJsonlSpanExporter`, `RotatingJsonlMetricExporter`) and its SDK-free lazy import boundary.

#### Scenario: User guide and architecture document every otel export

- **WHEN** `docs/USER_GUIDE.md` and `docs/ARCHITECTURE.md` are each searched for the 9 `arlogi.otel` export names and the `arlogi[otel]` extra
- **THEN** every name is present in each file, and each file states that bare `import arlogi.otel` does not import `opentelemetry-sdk`

### Requirement: MkDocs anchor link validation at warn level

`mkdocs.yml` SHALL configure anchor link validation at `warn` level so `uv run mkdocs build --strict` fails on broken heading anchors.

#### Scenario: Building MkDocs site with complete arlogi.otel reference

- **WHEN** `uv run mkdocs build --strict` executes
- **THEN** the documentation site builds cleanly with navigation entries for `arlogi.otel`, valid heading anchors (`#jsonhandler-and-jsonformatter` rather than `#jsonhandler`), and zero broken links or anchor warnings
