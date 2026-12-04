# Tasks

## 1. Configuration, Validation, and Environment Overrides (`src/arlogi/config.py`, `src/arlogi/config_builder.py`)

- [x] 1.1 In `src/arlogi/config.py`, define `PathPosition = Literal["right", "above", "below"]`, `VALID_PATH_POSITIONS`, `PathStyle = Literal["relative", "filename"]`, `VALID_PATH_STYLES`, `validate_path_position()`, and `validate_path_style()`, and verify invalid non-string, wrong-case, unknown, and unhashable values raise `ValueError` (never `TypeError`).
- [x] 1.2 In `src/arlogi/config.py`, add `path_position: PathPosition = "right"` and `path_style: PathStyle = "relative"` after `show_path` on `LoggingConfig`, validate both eagerly in `__post_init__` (even when `show_path=False` or `json_file_only=True`), and verify `to_dict()` and `from_kwargs()` preserve both fields.
- [x] 1.3 In `src/arlogi/config.py`, implement dynamic `ARLOGI_*` parsing helpers (`_parse_env_level`, `_parse_env_bool`, `_parse_env_choice`, `resolve_env_overrides`) for `ARLOGI_LEVEL`, `ARLOGI_SHOW_TIME`, `ARLOGI_SHOW_LEVEL`, `ARLOGI_SHOW_PATH`, `ARLOGI_PATH_POSITION`, and `ARLOGI_PATH_STYLE` (empty/whitespace ignored silently, invalid values emit `UserWarning` and fall back, all helpers `C901 <= 10`) and verify unit tests pass for valid, empty, and invalid values.
- [x] 1.4 In `src/arlogi/config.py`, update `get_default_level()` to honor valid `ARLOGI_LEVEL` over the mode default while keeping `is_test_mode()` strictly `sys.modules`-only, and verify `is_test_mode()` ignores `PYTEST_CURRENT_TEST` and `ARLOGI_*`.
- [x] 1.5 In `src/arlogi/config_builder.py`, update `LoggingConfigBuilder` (`__init__`, `with_console_format()`, `build()`) with `path_position: PathPosition = "right"` and `path_style: PathStyle = "relative"`, and verify `LoggingConfigBuilder().build() == LoggingConfig()` and builder unit tests pass.

## 2. Console Handler and HandlerFactory (`src/arlogi/handlers.py`, `src/arlogi/handler_factory.py`)

- [x] 2.1 In `src/arlogi/handlers.py`, update `ColoredConsoleHandler.__init__()` to accept keyword-only `path_position: PathPosition = "right"` and `path_style: PathStyle = "relative"`, validate both eagerly before `super().__init__()`, store `self.show_path`, `self.path_position`, and `self.path_style`, and initialize `RichHandler` with `show_path=(show_path and self.path_position == "right")`, verifying `_log_render.show_path` matches and invalid values raise `ValueError`.
- [x] 2.2 In `src/arlogi/handlers.py`, extract `_resolve_path()` and update `ColoredConsoleHandler.render()` to support `"relative"` vs `"filename"` and `"right"` vs `"above"` / `"below"` via `rich.console.Group` and literal `Text(..., style="log.path")`, verifying in unit tests: full-width rendering without message squeezing in narrow consoles, `"log.path"` styling, preservation of `show_time`, `show_level`, multi-line alignment, and rich tracebacks, `show_path=False` suppression, literal bracketed path rendering, and non-mutation of `_log_render.show_path` under concurrent threads (`C901 <= 10`).
- [x] 2.3 In `src/arlogi/handler_factory.py`, update `HandlerFactory.create_console(config)` to forward `path_position=config.path_position` and `path_style=config.path_style`, and verify the returned handler attributes match `config`.

## 3. Factory, Public Entrypoints, and Lifecycle (`src/arlogi/factory.py`, `tests/`)

- [x] 3.1 In `src/arlogi/factory.py`, update `LoggerFactory.setup()` and `setup_logging()` with keyword-only `path_position: PathPosition | _Unset = _UNSET` and `path_style: PathStyle | _Unset = _UNSET`, add both to `raw_params` for `config=` conflict rejection (including default-equal values), and merge `resolve_env_overrides(exclude=explicit_params.keys())` before acquiring `cls._init_lock` when `config is None`; verify precedence (`explicit > env > default`), `config=` / `apply_config()` isolation, and conflict `ValueError` tests pass.
- [x] 3.2 Verify `LoggerFactory.get_logger()` auto-initialization (`cls.setup(level=get_default_level())`) applies `ARLOGI_LEVEL` and omitted console `ARLOGI_*` env vars in a fresh non-test subprocess, skips root handlers in test mode, and emits at most one `UserWarning` when `ARLOGI_LEVEL` is invalid.

## 4. Documentation Updates (`README.md`, `docs/`)

- [x] 4.1 Update `README.md`, `docs/CONFIGURATION_GUIDE.md`, `docs/API_REFERENCE.md`, `docs/USER_GUIDE.md`, and `docs/ARCHITECTURE.md` to document `path_position` (`"right"`, `"above"`, `"below"`), `path_style` (`"relative"`, `"filename"`), `.env` usage examples, all six `ARLOGI_*` environment variables, precedence rules, `config=` isolation, `is_test_mode()` independence, and invalid-value `UserWarning` fallback behavior; verify `uv run mkdocs build --strict` exits 0.

## 5. Final Verification

- [x] 5.1 Run `uv run ruff check src/ tests/` and `uv run ruff format --check src/ tests/` and confirm zero errors.
- [x] 5.2 Run `uv run pytest` and `uv run --isolated --frozen --no-dev --group test pytest` and confirm all tests pass.
- [x] 5.3 Run `uv run mkdocs build --strict` and confirm clean build.
- [x] 5.4 Run `openspec validate add-console-path-layout-and-env-overrides --strict` and confirm validation passes.
