# Proposal: Add Configurable Console Path Layout and `ARLOGI_*` Environment Overrides

## Why

1. **Right-hand console path column squeezes log messages:** `ColoredConsoleHandler.render()` passes the full project-relative path (for example, `src/arodonata/adapters/checkpoint/session_cleaner.py:165`) to Rich's `LogRender`, which places it in a right-hand column on the same row as the message. Long relative paths reserve 50+ columns on the right and severely wrap or squeeze log messages in typical terminals.
2. **No built-in environment variable configuration:** `arlogi` currently provides no environment variable overrides for log level or console formatting (while `is_test_mode()` intentionally inspects `sys.modules` only and ignores `PYTEST_CURRENT_TEST` for spoof-resistance). Consumers using `.env` files or container environment variables must manually parse `os.getenv(...)` and forward every flag into `setup_logging()`.

## What Changes

- Add `PathPosition = Literal["right", "above", "below"]` (`VALID_PATH_POSITIONS`), `PathStyle = Literal["relative", "filename"]` (`VALID_PATH_STYLES`), and eager validators `validate_path_position()` and `validate_path_style()` in `src/arlogi/config.py`.
- Add `path_position: PathPosition = "right"` and `path_style: PathStyle = "relative"` fields to `LoggingConfig`, validated eagerly in `LoggingConfig.__post_init__` (even when `show_path=False` or `json_file_only=True`) and included automatically in `LoggingConfig.to_dict()` and `LoggingConfig.from_kwargs()`.
- Extend `LoggingConfigBuilder.with_console_format()` with trailing optional `path_position: PathPosition = "right"` and `path_style: PathStyle = "relative"`, forwarding both in `LoggingConfigBuilder.build()`.
- Extend `HandlerFactory.create_console(config)` to forward `config.path_position` and `config.path_style` to `ColoredConsoleHandler`.
- Extend `ColoredConsoleHandler.__init__()` with keyword-only `path_position: PathPosition = "right"` and `path_style: PathStyle = "relative"`, eager validation, thread-safe `RichHandler` / `_log_render` initialization (`show_path=(show_path and path_position == "right")`), `_resolve_path()` supporting `"relative"` and `"filename"`, and `rich.console.Group`-based `"above"` / `"below"` rendering with `"log.path"` styling so the message grid omits the right-hand path column and uses the full terminal width while preserving `show_time`, `show_level`, multi-line alignment, and rich tracebacks.
- Extend `LoggerFactory.setup()` and `setup_logging()` with keyword-only `path_position: PathPosition | _Unset = _UNSET` and `path_style: PathStyle | _Unset = _UNSET`, rejecting combinations with `config=` (including default-equal overrides).
- Add dynamic `ARLOGI_*` environment variable override resolution (`ARLOGI_LEVEL`, `ARLOGI_SHOW_TIME`, `ARLOGI_SHOW_LEVEL`, `ARLOGI_SHOW_PATH`, `ARLOGI_PATH_POSITION`, `ARLOGI_PATH_STYLE`) with strict precedence `explicit argument > ARLOGI_* env var > built-in default`, applied to omitted parameters in `setup_logging()` / `LoggerFactory.setup()` (when `config is None`) and to auto-initialization in `LoggerFactory.get_logger()` / `get_default_level()`, emitting `UserWarning` and falling back to defaults on invalid env values.
- Add comprehensive unit tests and update `README.md` and `docs/` (`CONFIGURATION_GUIDE.md`, `API_REFERENCE.md`, `USER_GUIDE.md`, `ARCHITECTURE.md`) with `.env` and console path layout examples.

### Non-Goals / Out-of-Scope Boundaries

- **No automatic `.env` file loading:** `arlogi` will NOT add `python-dotenv` or parse `.env` files itself; it reads `os.environ` only, so applications continue using `load_dotenv()`, `uv --env-file`, systemd, or container runtime env injection.
- **No env overrides for non-console/routing destinations:** File paths (`json_file_name`, `json_file_base_dir`), rotation (`rotate_schedule`, `rotate_retention_count`), syslog (`use_syslog`, `syslog_address`, `syslog_format`), and `module_levels` remain Python-configured only in this change.
- **No change to `is_test_mode()` semantics:** `is_test_mode()` MUST remain strictly `sys.modules`-only (`"pytest" in sys.modules or "unittest" in sys.modules`) and MUST continue ignoring `PYTEST_CURRENT_TEST` and all other environment variables.
- **No implicit env mutation of explicit config objects:** `LoggingConfig()`, `LoggingConfigBuilder().build()`, `setup_logging(config=...)`, and `LoggerFactory.apply_config(config)` remain deterministic value objects/paths and MUST NOT read or be overridden by `ARLOGI_*` environment variables.
- **No OTEL changes or new runtime dependencies:** `arlogi.otel` and core runtime dependencies (`rich` only) remain untouched.

## Capabilities

### New Capabilities

<!-- None: all changes extend existing capabilities -->

### Modified Capabilities

- `logging-configuration`: Add `path_position` and `path_style` configuration, eager validation, builder/setup support, `ARLOGI_*` environment variable overrides with `explicit > env > default` precedence, and `ARLOGI_LEVEL` resolution in `get_default_level()`.
- `json-handlers-and-rotation`: Add `path_position` (`"right"`, `"above"`, `"below"`) and `path_style` (`"relative"`, `"filename"`) rendering to `ColoredConsoleHandler` with thread-safe `_log_render` initialization and `HandlerFactory.create_console()` propagation.
- `logger-lifecycle`: Ensure `LoggerFactory.get_logger()` auto-initialization respects `ARLOGI_LEVEL` and omitted console formatting `ARLOGI_*` environment variables while preserving `is_test_mode()` behavior.
- `documentation-sync`: Document `path_position`, `path_style`, and `ARLOGI_*` environment variables with `.env` examples and precedence/fallback semantics across `README.md` and `docs/`.

## Impact

- **Public API & Backward Compatibility:** Zero breaking changes. `path_position` defaults to `"right"` and `path_style` defaults to `"relative"`. New parameters on `setup_logging()`, `LoggerFactory.setup()`, and `ColoredConsoleHandler.__init__()` are keyword-only, and new parameters on `LoggingConfigBuilder.with_console_format()` are trailing optional arguments. Existing positional and keyword calls continue working identically.
- **Behavioral Compatibility:** When no `ARLOGI_*` environment variables are set, runtime behavior is 100% identical to previous releases. When `ARLOGI_*` variables are present in `os.environ`, omitted arguments to `setup_logging()` / `LoggerFactory.setup()` and auto-initialization via `get_logger()` / `get_default_level()` honor them instead of built-in defaults.
- **Dependencies:** Zero new runtime, dev, or optional dependencies (`rich.console.Group` and stdlib `os`/`warnings` only).
