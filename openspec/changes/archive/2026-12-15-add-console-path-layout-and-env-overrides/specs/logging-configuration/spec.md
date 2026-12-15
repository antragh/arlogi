# Spec Delta: logging-configuration

## ADDED Requirements

### Requirement: Console path layout configuration and validation

The configuration system SHALL define `path_position` (`"right"`, `"above"`, `"below"`, default `"right"`) and `path_style` (`"relative"`, `"filename"`, default `"relative"`), validate both eagerly with `ValueError`, include them in `to_dict()` and `from_kwargs()`, expose them on `LoggingConfigBuilder.with_console_format()`, and support keyword-only overrides on `setup_logging()` and `LoggerFactory.setup()` with `config=` conflict rejection.

#### Scenario: Default console path layout parity between LoggingConfig and builder

- **WHEN** a caller constructs `LoggingConfig()` or `LoggingConfigBuilder().build()` without console path layout overrides
- **THEN** `config.path_position == "right"`, `config.path_style == "relative"`, `LoggingConfigBuilder().build() == LoggingConfig()`, and `config.to_dict()` includes both `"path_position"` and `"path_style"`

#### Scenario: Configuring console path layout via builder, from_kwargs, and setup_logging

- **WHEN** a caller builds `LoggingConfigBuilder().with_console_format(show_time=True, show_level=True, show_path=True, path_position="above", path_style="filename").build()`, calls `LoggingConfig.from_kwargs(path_position="below", path_style="filename")`, or calls `setup_logging(path_position="above", path_style="filename")`
- **THEN** validation succeeds and the resulting configuration preserves `path_position` and `path_style`

#### Scenario: Rejecting invalid path_position and path_style eagerly

- **WHEN** `LoggingConfig` is constructed with `path_position` in `("top", "ABOVE", None, True, 123, ["above"])` or `path_style` in `("basename", "FILENAME", None, False, 42, ["filename"])` (including when `show_path=False` or `json_file_only=True`)
- **THEN** construction MUST raise `ValueError` (never `TypeError`)

#### Scenario: Rejecting simultaneous config object and console path layout overrides

- **WHEN** a caller invokes `setup_logging(config=built_config, path_position="right")` or `LoggerFactory.setup(config=built_config, path_style="relative")` (including default-equal values)
- **THEN** the call MUST raise `ValueError` naming the overridden parameter and leave active logging configuration unchanged

### Requirement: ARLOGI_* environment variable overrides and precedence

When `config` is `None`, `setup_logging()` and `LoggerFactory.setup()` SHALL read `ARLOGI_LEVEL`, `ARLOGI_SHOW_TIME`, `ARLOGI_SHOW_LEVEL`, `ARLOGI_SHOW_PATH`, `ARLOGI_PATH_POSITION`, and `ARLOGI_PATH_STYLE` at call time for omitted parameters (`explicit > env > default`). `LoggingConfig()`, `LoggingConfigBuilder()`, `setup_logging(config=...)`, and `LoggerFactory.apply_config()` MUST ignore environment variables.

#### Scenario: Applying ARLOGI_* environment overrides to omitted setup_logging arguments

- **WHEN** `os.environ` defines `ARLOGI_LEVEL="DEBUG"`, `ARLOGI_SHOW_TIME="true"`, `ARLOGI_SHOW_LEVEL="off"`, `ARLOGI_SHOW_PATH="0"`, `ARLOGI_PATH_POSITION="ABOVE"`, and `ARLOGI_PATH_STYLE="Filename"` and `setup_logging()` is called without arguments
- **THEN** root logging is configured with level `DEBUG`, `show_time=True`, `show_level=False`, `show_path=False`, `path_position="above"`, and `path_style="filename"`

#### Scenario: Supporting numeric integer strings and boolean variants in ARLOGI_*

- **WHEN** `ARLOGI_LEVEL="5"` (or `"trace"`) and boolean env vars use case-insensitive trimmed `1`/`true`/`yes`/`on` or `0`/`false`/`no`/`off`
- **THEN** `ARLOGI_LEVEL` resolves to integer level `5` and boolean env vars resolve to `True` or `False` respectively

#### Scenario: Explicit arguments beat ARLOGI_* environment variables

- **WHEN** `ARLOGI_LEVEL="ERROR"`, `ARLOGI_SHOW_PATH="false"`, and `ARLOGI_PATH_POSITION="below"` are set in `os.environ` and a caller invokes `setup_logging(level="WARNING", show_path=True, path_position="right")`
- **THEN** the explicit arguments (including default-equal `show_path=True` and `path_position="right"`) win over the environment variables

#### Scenario: Pre-built LoggingConfig and builder ignore ARLOGI_* environment variables

- **WHEN** `ARLOGI_LEVEL="ERROR"` and `ARLOGI_SHOW_PATH="false"` are set in `os.environ` and a caller constructs `LoggingConfig()`, builds `LoggingConfigBuilder().build()`, or calls `setup_logging(config=cfg)` or `LoggerFactory.apply_config(cfg)`
- **THEN** the resulting or applied configuration retains its explicit/default values unaffected by `ARLOGI_*`

### Requirement: Invalid ARLOGI_* environment variable warning and fallback

Empty or whitespace-only `ARLOGI_*` environment variables SHALL be ignored silently as unset. Invalid non-empty `ARLOGI_*` values MUST NOT raise exceptions; instead they SHALL emit a `UserWarning` naming the variable, invalid value, valid options, and fallback default, and fall back to the built-in default while valid sibling `ARLOGI_*` variables continue to apply. Explicitly overridden parameters MUST skip parsing and warning for their corresponding env var.

#### Scenario: Treating empty and whitespace-only ARLOGI_* values as unset

- **WHEN** `ARLOGI_LEVEL="   "` or `ARLOGI_PATH_POSITION=""` is set in `os.environ` and `setup_logging()` is called
- **THEN** no warning is emitted and built-in defaults (`INFO` and `"right"`) are used

#### Scenario: Emitting UserWarning and falling back for invalid env var values

- **WHEN** `ARLOGI_SHOW_TIME="maybe"`, `ARLOGI_LEVEL="NOTSET"` (or `"BOGUS"`), and `ARLOGI_PATH_POSITION="above"` are set in `os.environ` and `setup_logging()` runs
- **THEN** `UserWarning` warnings are emitted for `ARLOGI_SHOW_TIME` and `ARLOGI_LEVEL`, built-in defaults are used for `show_time` (`False`) and `level` (`INFO`), and valid `ARLOGI_PATH_POSITION="above"` still takes effect without raising

#### Scenario: Skipping validation warning when explicit argument overrides invalid env var

- **WHEN** `ARLOGI_LEVEL="BOGUS"` is set in `os.environ` and the caller explicitly passes `setup_logging(level="DEBUG")`
- **THEN** no warning is emitted for `ARLOGI_LEVEL` and root level is set to `DEBUG`

### Requirement: Default level resolution with ARLOGI_LEVEL

`get_default_level()` SHALL return the resolved `ARLOGI_LEVEL` integer when `ARLOGI_LEVEL` is set and valid (emitting `UserWarning` and falling back if invalid), and SHALL otherwise return `logging.DEBUG` when `is_test_mode()` is `True` or `logging.INFO` when `False`. `is_test_mode()` MUST remain strictly `sys.modules`-only (`pytest` or `unittest`) and ignore all environment variables.

#### Scenario: ARLOGI_LEVEL overrides mode-based default in get_default_level

- **WHEN** `ARLOGI_LEVEL="WARNING"` is set in `os.environ`
- **THEN** `get_default_level()` returns `logging.WARNING` regardless of `is_test_mode()`

#### Scenario: is_test_mode remains unaffected by ARLOGI_* and PYTEST_CURRENT_TEST

- **WHEN** `ARLOGI_LEVEL="DEBUG"` and `PYTEST_CURRENT_TEST="fake"` are set in a fresh process without `pytest` or `unittest` in `sys.modules`
- **THEN** `is_test_mode()` returns `False` while `get_default_level()` returns `logging.DEBUG`
