# Spec Delta: logger-lifecycle

## ADDED Requirements

### Requirement: Auto-initialization respects ARLOGI_* environment variables

When `LoggerFactory.get_logger()` (or `get_logger()`) auto-initializes logging before `setup_logging()` has been called, it SHALL apply `ARLOGI_LEVEL` via `get_default_level()` (overriding mode-based `DEBUG`/`INFO` defaults) and honor omitted console formatting `ARLOGI_*` environment variables, while preserving `is_test_mode()` root-handler skipping and emitting at most one `UserWarning` if `ARLOGI_LEVEL` is invalid.

#### Scenario: Production auto-initialization applies ARLOGI_* level and console layout

- **WHEN** a fresh process (without `pytest` or `unittest` in `sys.modules`) has `ARLOGI_LEVEL="WARNING"`, `ARLOGI_PATH_POSITION="above"`, and `ARLOGI_PATH_STYLE="filename"` in `os.environ` and calls `get_logger("app")` directly without calling `setup_logging()`
- **THEN** root logger level is `logging.WARNING` and the attached `ColoredConsoleHandler` has `path_position == "above"` and `path_style == "filename"`

#### Scenario: Test-mode auto-initialization honors ARLOGI_LEVEL without attaching root handlers

- **WHEN** `LoggerFactory._initialized` is `False` under `pytest` (`is_test_mode() == True`) with `ARLOGI_LEVEL="ERROR"` in `os.environ` and `get_logger("app.test")` is called
- **THEN** root logger level becomes `logging.ERROR` and no root console handlers are attached; when `ARLOGI_LEVEL` is unset, root logger level remains `logging.DEBUG`

#### Scenario: Invalid ARLOGI_LEVEL emits at most one warning during auto-initialization

- **WHEN** `LoggerFactory._initialized` is `False` and `ARLOGI_LEVEL="INVALID"` is set when `get_logger("app.bad_env")` triggers auto-initialization
- **THEN** exactly one `UserWarning` is emitted for `ARLOGI_LEVEL` and root level falls back to the mode default (`DEBUG` in test mode, `INFO` otherwise)
