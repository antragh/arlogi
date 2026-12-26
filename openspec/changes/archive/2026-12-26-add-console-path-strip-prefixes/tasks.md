# Tasks

## 1. Configuration, Validation & Env Var Parsing

- [x] 1.1 Add `validate_path_strip_prefixes(value: Any) -> tuple[str, ...]` and `path_strip_prefixes: tuple[str, ...] = ()` to `LoggingConfig` in `src/arlogi/config.py` (eagerly validated and snapshotted via `object.__setattr__`, included in `to_dict()` and `from_kwargs()`), and verify with unit tests for defaults, normalization, defensive list snapshot, and `ValueError` rejections.
- [x] 1.2 Add `_parse_env_path_strip_prefixes()` for `ARLOGI_PATH_STRIP_PREFIXES` in `resolve_env_overrides()` (`src/arlogi/config.py`) with silent ignore on empty/whitespace-only values, comma splitting/trimming, `UserWarning` fallback to `()` on invalid or empty-only lists, and `skip_file_prefixes=(_ARLOGI_PACKAGE_PREFIX,)`; verify with unit tests for precedence, warnings, fallback, and `config=`/`builder`/`apply_config()` isolation.

## 2. Public API & Handler Wiring

- [x] 2.1 Add `path_strip_prefixes: Sequence[str] | None = None` to `LoggingConfigBuilder.with_console_format(...)` in `src/arlogi/config_builder.py` (eagerly calling `validate_path_strip_prefixes()` and storing the immutable `tuple[str, ...]`) and verify builder parity, eager `ValueError`, and post-call mutation isolation in `tests/test_console_layout_and_env.py`.
- [x] 2.2 Add keyword-only `path_strip_prefixes` to `LoggerFactory.setup(...)` and `setup_logging(...)` in `src/arlogi/factory.py` (wired into `_UNSET` / `raw_params`), forward `path_strip_prefixes=config.path_strip_prefixes` in `HandlerFactory.create_console()` (`src/arlogi/handler_factory.py`), and verify `tests/test_core.py::test_setup_surface_parity_with_logging_config_fields` passes.
- [x] 2.3 Add keyword-only `path_strip_prefixes: Sequence[str] | None = None` to `ColoredConsoleHandler.__init__()` and implement single-pass, first-match-wins literal segment-boundary prefix stripping in `_resolve_path()` (`src/arlogi/handlers.py`) for `path_style == "relative"` only (normalizing `\` to `/` before comparison, falling back to `Path(record.pathname).name` on empty result, byte-identical when empty); verify with unit tests in `tests/test_console_layout_and_env.py`.

## 3. Tests & Documentation

- [x] 3.1 Add `"ARLOGI_PATH_STRIP_PREFIXES"` to `ARLOGI_ENV_VARS` in `tests/test_console_layout_and_env.py` and add unit tests covering defaults, builder parity, defensive snapshot (`INV-FACTORY-003`), validation errors (`str`, `bytes`, non-sequences, empty/whitespace/slash-only/NUL/non-str items), `config=` conflict rejection, segment-boundary safety (`src/app` vs `src/app_v2`), first-match-wins single-pass stripping, empty-result fallback, `path_style="filename"` unaffected, `ARLOGI_PATH_STRIP_PREFIXES` precedence/warning/fallback, and Windows separator normalization.
- [x] 3.2 Add a Hypothesis property test in `tests/property/test_formatters_hypothesis.py` verifying arbitrary paths and valid normalized prefixes never crash `_resolve_path()` or return an empty string.
- [x] 3.3 Update `docs/API_REFERENCE.md`, `docs/USER_GUIDE.md`, and `README.md` to document `path_strip_prefixes` (including case-sensitive matching and comma-delimiter note for env var) and `ARLOGI_PATH_STRIP_PREFIXES`, and verify with `uv run --no-sync mkdocs build --strict`.
- [x] 3.4 Extend `INV-FACTORY-003` in `openspec/contracts/LoggerFactory.yaml` to mention `path_strip_prefixes` sequences alongside `module_levels` dicts and `list` `syslog_address`, and verify with `uv run --no-sync python scripts/check_contracts.py`.

## 4. Verification Rails

- [x] 4.1 Run `./check` and verify exit 0 (`uv run --no-sync ruff check src/ tests/ scripts/`, `uv run --no-sync ruff format --check src/ tests/ scripts/`, `uv run --no-sync mypy src`, `uv run --no-sync python scripts/check_contracts.py`, `openspec validate --all --strict --no-interactive`, and local `markdownlint`).
- [x] 4.2 Run `uv run --no-sync pytest` (full `[otel]` suite), verify optional-dependency isolation with `uv sync --dry-run --frozen --no-dev --group test`, and run an isolated no-otel pytest check.

## Workflow follow-up

- Archive `add-console-path-strip-prefixes` with `/opsx:archive` after verification rails pass.
- Run `/openspec-gate pr` once against `master`, fix any confirmed findings, and re-run verification rails before leaving the working tree uncommitted for human review.
