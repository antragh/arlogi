# Proposal

## Why

Console log output with `path_style="relative"` frequently repeats long directory prefixes (such as `.venv/lib/python3.13/` or `src/escalaitor/`), consuming terminal width and making log lines harder to scan. Users need an optional, strictly literal way to strip repetitive directory prefixes from console paths while keeping `path_style` unchanged and preserving zero breaking changes.

## What Changes

- Add `validate_path_strip_prefixes(value: Any) -> tuple[str, ...]` in `src/arlogi/config.py` to validate and normalize literal directory/segment prefixes (replacing `\` with `/`, trimming trailing `/`, and appending a single `/` so matching occurs strictly on segment boundaries).
- Add `path_strip_prefixes: tuple[str, ...] = ()` to `LoggingConfig`, eagerly validated and defensively snapshotted to `tuple[str, ...]` in `__post_init__` via `object.__setattr__`, and included in `to_dict()` and `from_kwargs()`.
- Add `ARLOGI_PATH_STRIP_PREFIXES` comma-separated environment variable parsing in `resolve_env_overrides()` with `explicit > ARLOGI_* > default` precedence, silent ignore for empty/whitespace-only values, and `UserWarning` fallback to `()` on invalid entries or when no valid prefixes remain.
- Wire `path_strip_prefixes` across public APIs: `LoggingConfigBuilder.with_console_format(...)`, keyword-only `path_strip_prefixes` on `LoggerFactory.setup(...)` and `setup_logging(...)` (with `_UNSET` conflict rejection when combined with `config=`), and `HandlerFactory.create_console(config)`.
- Update `ColoredConsoleHandler.__init__()` and `_resolve_path(record)` to apply single-pass, first-match-wins literal prefix stripping only when `path_style == "relative"`, normalizing `\` to `/` before comparison and falling back to `Path(record.pathname).name` if stripping yields an empty string.
- Update documentation (`docs/API_REFERENCE.md`, `docs/USER_GUIDE.md`, and `README.md`), unit tests, and Hypothesis property tests.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `logging-configuration`: Add literal `path_strip_prefixes` configuration/validation, defensive tuple snapshotting, full public API parity (`builder`, `setup_logging()`, `LoggerFactory.setup()` with `config=` conflict rejection), and `ARLOGI_PATH_STRIP_PREFIXES` env override/warning/fallback behavior.
- `json-handlers-and-rotation`: Add keyword-only `path_strip_prefixes` on `ColoredConsoleHandler` and single-pass segment-boundary prefix stripping in `_resolve_path()` when `path_style == "relative"`.
- `documentation-sync`: Synchronize published docs (`docs/API_REFERENCE.md`, `docs/USER_GUIDE.md`, `README.md`) with `path_strip_prefixes` and `ARLOGI_PATH_STRIP_PREFIXES`.

## Non-Goals & Compatibility Impact

- **No new `path_style`:** `PathStyle = Literal["relative", "filename"]` remains unchanged.
- **No regex or glob matching:** Prefixes are strictly literal path-segment prefixes (no `re`, no `fnmatch`, no `*`/`?` wildcards).
- **Zero breaking changes:** Default `path_strip_prefixes=()` preserves byte-identical console path formatting for all existing callers. `LoggingConfig()`, `LoggingConfigBuilder()`, `setup_logging(config=...)`, and `LoggerFactory.apply_config()` continue to ignore `ARLOGI_*` environment variables.
- **Core dependencies unchanged:** Zero new runtime dependencies (`rich` only).

## Impact

- Source: `src/arlogi/config.py`, `src/arlogi/config_builder.py`, `src/arlogi/handler_factory.py`, `src/arlogi/factory.py`, `src/arlogi/handlers.py`.
- Tests: `tests/test_console_layout_and_env.py`, `tests/test_core.py` (parity check already covers new fields), `tests/property/test_formatters_hypothesis.py`.
- Docs: `docs/API_REFERENCE.md`, `docs/USER_GUIDE.md`, `README.md`.
- Specs: `openspec/specs/logging-configuration/spec.md`, `openspec/specs/json-handlers-and-rotation/spec.md`, `openspec/specs/documentation-sync/spec.md` (via delta specs).
