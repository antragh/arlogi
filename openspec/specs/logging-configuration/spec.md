# logging-configuration Specification

## Purpose
Defines immutable logging configuration validation, fluent builder construction, spoof-resistant test-mode detection, and public configuration application contracts for `arlogi`.

## Requirements

### Requirement: Strict log level validation and resolution

The configuration system and `get_logger(name, level=...)` SHALL accept global, per-module, and per-logger log levels only as `int` (excluding `bool`) or recognized level-name strings (case-insensitive standard logging level names plus `"TRACE"`), and SHALL resolve `"TRACE"` to numeric level `5` even before global `TRACE` registration occurs. `get_logger()` SHALL additionally accept a case-insensitive `"NOTSET"` string, resolving it to `0`.

#### Scenario: Resolving TRACE level before logger initialization

- **WHEN** a configuration instance is constructed with `level="TRACE"` or `module_levels={"app.db": "trace"}` in a fresh process prior to logger setup
- **THEN** validation succeeds and level resolution returns integer `5` without raising `AttributeError`

#### Scenario: Rejecting boolean values as log levels

- **WHEN** a configuration instance is constructed with `level=True`, `level=False`, or `module_levels={"app": True}`
- **THEN** construction MUST raise `ValueError`

#### Scenario: Rejecting non-level stdlib logging attributes

- **WHEN** a configuration instance is constructed with a non-level attribute name from Python's `logging` module (such as `"BASIC_FORMAT"` or `"_STYLES"`) or an unknown string
- **THEN** construction MUST raise `ValueError` listing only valid level names

#### Scenario: Case-insensitive level names in get_logger

- **WHEN** a caller invokes `get_logger("app.worker", level="trace")` or `get_logger("app.worker", level="debug")`
- **THEN** the call succeeds and the logger's level is `5` or `10` respectively

#### Scenario: Rejecting boolean levels in get_logger

- **WHEN** a caller invokes `get_logger("app.worker", level=True)` or `get_logger("app.worker", level=False)`
- **THEN** the call MUST raise `ValueError` and the logger's existing level is unchanged

#### Scenario: Resetting a logger level to NOTSET via get_logger

- **WHEN** a caller invokes `get_logger("app.worker", level="NOTSET")` or `get_logger("app.worker", level=logging.NOTSET)`
- **THEN** the logger's level is `0`

### Requirement: Rotation parameter validation

The configuration system SHALL validate `rotate_schedule` as a `str` matching `{"hour", "day", "week", "month"}` when set (raising `ValueError` with `"Invalid rotate_schedule"` for non-string, unhashable, or unsupported values) and SHALL require `rotate_retention_count` to be a non-boolean integer greater than or equal to `1` when provided.

#### Scenario: Rejecting invalid retention count types and bounds

- **WHEN** a configuration instance is constructed with `rotate_retention_count=0`, `rotate_retention_count=-1`, `rotate_retention_count=True`, or `rotate_retention_count="7"`
- **THEN** construction MUST raise `ValueError`

#### Scenario: Rejecting unhashable or non-string rotate_schedule

- **WHEN** a configuration instance is constructed with `rotate_schedule=["day"]`, `rotate_schedule={"schedule": "day"}`, or `rotate_schedule=123`
- **THEN** construction MUST raise `ValueError` (never `TypeError`)

### Requirement: Fluent configuration builder parity and console-only override

The fluent configuration builder SHALL produce a default configuration equal to a default configuration object and SHALL clear any previously configured JSON file path, JSON file base directory, and file rotation settings (`rotate_schedule`, `rotate_retention_count`) when `with_json_console_only()` is called.

#### Scenario: Default builder output matches default configuration

- **WHEN** a caller builds a configuration from a newly instantiated builder without overrides
- **THEN** the resulting configuration equals a default-constructed configuration object (including `level == 20`)

#### Scenario: Overriding JSON file output with console-only JSON

- **WHEN** a caller chains `.with_json_file("logs/app.jsonl").with_json_console_only().build()`
- **THEN** the built configuration has `json_file_name=None`, `json_file_only=True`, and `show_console=False`, routing JSON output to `stderr` rather than a file

#### Scenario: Console-only override clears the JSON base directory and rotation settings

- **WHEN** a caller chains `.with_json_file("a.jsonl").with_json_base_dir("/tmp").with_rotation("day", retention_count=7).with_json_console_only().build()`
- **THEN** the built configuration has `json_file_base_dir=None`, `rotate_schedule=None`, and `rotate_retention_count=None`

### Requirement: Public configuration application and root package exports

The library SHALL export `LoggingConfigBuilder` from the top-level `arlogi` package and SHALL provide thread-safe public entrypoints (`setup_logging(config=...)`, `LoggerFactory.setup(config=...)`, and `LoggerFactory.apply_config(config)`) to apply a pre-built `LoggingConfig` without calling private methods. Any explicitly passed configuration keyword combined with `config` MUST be rejected regardless of whether its value equals the parameter default.

#### Scenario: Applying a pre-built configuration via setup_logging

- **WHEN** a caller passes `setup_logging(config=built_config)` with no conflicting keyword overrides
- **THEN** the library applies `built_config` under initialization lock protection

#### Scenario: Rejecting simultaneous config object and keyword overrides

- **WHEN** a caller invokes `setup_logging(config=built_config, level="DEBUG")` or `LoggerFactory.setup(config=built_config, use_syslog=True)` with both `config` and explicit keyword overrides
- **THEN** the call MUST raise `ValueError`

#### Scenario: Rejecting default-equal explicit overrides combined with config

- **WHEN** `cfg = LoggingConfigBuilder().with_level("DEBUG").with_syslog().with_json_file("app.jsonl", console_also=False).build()` and a caller invokes `setup_logging(config=cfg, level=logging.INFO)`, `setup_logging(config=cfg, use_syslog=False)`, `setup_logging(config=cfg, json_file_name=None)`, or `LoggerFactory.setup(config=cfg, json_file_base_dir=None)`
- **THEN** each call MUST raise `ValueError` naming the overridden parameter, and the previously applied configuration remains in effect

#### Scenario: Keyword-only setup without config keeps existing defaults

- **WHEN** a caller invokes `setup_logging()` or `setup_logging(level="DEBUG")` without `config`
- **THEN** omitted parameters take the `LoggingConfig` defaults and the resulting configuration matches the previous behavior

### Requirement: Spoof-resistant test-mode detection

Test-mode detection SHALL return `True` exclusively when `pytest` or `unittest` is loaded in `sys.modules` and MUST ignore `PYTEST_CURRENT_TEST` or other environment variables when no test runner module is loaded.

#### Scenario: Ignoring spoofed PYTEST_CURRENT_TEST in production processes

- **WHEN** `PYTEST_CURRENT_TEST` is set in `os.environ` while neither `"pytest"` nor `"unittest"` is present in `sys.modules`
- **THEN** `is_test_mode()` returns `False` and `setup_logging()` attaches configured handlers normally

### Requirement: Syslog format configuration and validation

The configuration system SHALL provide a `syslog_format` setting defaulting to `"text"` and accepting only exact lowercase `"text"` or `"json"`, SHALL validate it eagerly on configuration creation (even when `use_syslog=False`), SHALL expose it on `LoggingConfigBuilder.with_syslog()`, and SHALL support keyword-only `syslog_format` in `setup_logging()` and `LoggerFactory.setup()` with conflict detection when combined with `config=`.

#### Scenario: Default syslog_format parity between LoggingConfig and builder

- **WHEN** a caller constructs `LoggingConfig()` or `LoggingConfigBuilder().build()` without syslog format overrides
- **THEN** `config.syslog_format == "text"` and `LoggingConfigBuilder().build() == LoggingConfig()`

#### Scenario: Configuring JSON syslog output through builder and setup_logging

- **WHEN** a caller configures `LoggingConfigBuilder().with_syslog(address=("syslog.example.com", 514), syslog_format="json").build()` or calls `setup_logging(use_syslog=True, syslog_format="json")`
- **THEN** the resulting configuration has `use_syslog=True`, `syslog_address` as configured, and `syslog_format="json"`

#### Scenario: Rejecting invalid syslog_format values

- **WHEN** `LoggingConfig` is constructed with `syslog_format="jsonl"`, `"JSON"`, `None`, `True`, `123`, or `["json"]` (including when `use_syslog=False`)
- **THEN** construction MUST raise `ValueError`

#### Scenario: Rejecting simultaneous config object and syslog_format override

- **WHEN** a caller invokes `setup_logging(config=built_config, syslog_format="text")` or `LoggerFactory.setup(config=built_config, syslog_format="json")`
- **THEN** the call MUST raise `ValueError`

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

### Requirement: Defensive snapshot of caller-owned mutable configuration inputs

`LoggingConfig` SHALL snapshot caller-owned mutable inputs at construction: after validation it MUST retain its own `dict` copy of `module_levels` and MUST normalize a `list` `syslog_address` to `tuple`. `to_dict()` SHALL return a copy of `module_levels` and `LoggingConfigBuilder.with_module_levels()` SHALL store a copy, so post-construction mutation of caller-owned dicts cannot alter a built configuration.

#### Scenario: Post-construction mutation of the caller dict cannot alter the configuration

- **WHEN** a caller builds `cfg = LoggingConfig(module_levels=source)` from a live dict `source` and then mutates `source` (setting a value to an invalid level such as `"BOGUS"` or adding a new key) before calling `setup_logging(config=cfg)`
- **THEN** `cfg.module_levels` still equals the originally validated mapping and is of runtime type `dict`, no exception is raised, and the module logger levels applied match the originally validated values

#### Scenario: Mutating the to_dict output cannot leak into the configuration

- **WHEN** a caller obtains `d = cfg.to_dict()` for a config with `module_levels={"app.db": "DEBUG"}` and mutates `d["module_levels"]` (adding a key or setting an invalid level)
- **THEN** `cfg.module_levels` is unchanged

#### Scenario: List syslog_address is normalized to a tuple

- **WHEN** a caller constructs `LoggingConfig(syslog_address=["192.168.1.1", 514])`
- **THEN** `config.syslog_address == ("192.168.1.1", 514)`, its type is `tuple`, and it equals `LoggingConfig(syslog_address=("192.168.1.1", 514))`

#### Scenario: Builder copies the caller module_levels dict

- **WHEN** a caller invokes `LoggingConfigBuilder().with_module_levels(levels).build()` and then mutates the `levels` dict passed in
- **THEN** the built configuration retains the mapping as provided at the time of the call

### Requirement: Module level resolution before the atomic handler swap

`LoggerFactory` SHALL resolve every `module_levels` entry of a `LoggingConfig` to an integer before replacing or closing root handlers, so a `ValueError` from module-level parsing surfaces before the irreversible handler swap and can never leave partially applied configuration with destroyed handlers.

#### Scenario: Invalid module level fails before the atomic handler swap

- **WHEN** in a non-test process the root logger has an active handler, module-level resolution is made to raise `ValueError` for a constructed configuration, and `setup_logging(config=cfg)` is called
- **THEN** the call raises `ValueError` and the previously active root handler remains attached and unclosed (create-before-detach preserved)

### Requirement: ARLOGI_* trust model as operator configuration

`ARLOGI_*` environment variables SHALL be treated as trusted operator configuration: they are applied when `config is None` without authenticity checks beyond value validation, `base_dir`/`json_file_base_dir` path containment still applies when configured, and this stance is intentionally asymmetric with `is_test_mode()`, which remains `sys.modules`-only and ignores all environment variables.

#### Scenario: Trusted ARLOGI_* application contrasted with spoof-resistant test-mode detection

- **WHEN** `ARLOGI_LEVEL="DEBUG"` and `PYTEST_CURRENT_TEST="fake"` are set in a process with neither `pytest` nor `unittest` in `sys.modules`
- **THEN** `setup_logging()` applies `ARLOGI_LEVEL` as trusted operator configuration while `is_test_mode()` still returns `False`

### Requirement: JSON file name value validation

Wherever a JSON file name is accepted (`LoggingConfig`, the fluent builder, `setup_logging()`, `get_json_logger()`, and `JSONFileHandler`), a `json_file_name` that is not `None` MUST be a non-empty, non-whitespace `str` free of NUL bytes; otherwise `ValueError` SHALL be raised before any handler or filesystem side effect occurs.

#### Scenario: Rejecting an empty file name in configuration

- **WHEN** a caller constructs `LoggingConfig(json_file_name="")`, `LoggingConfig(json_file_name="   ", json_file_base_dir="/tmp")`, `LoggingConfigBuilder().with_json_file("").build()`, or calls `setup_logging(json_file_name="", json_file_base_dir="/var/log/app")`
- **THEN** each call MUST raise `ValueError` before any handler is created

#### Scenario: Rejecting a non-string file name in configuration

- **WHEN** a caller constructs `LoggingConfig(json_file_name=123)`
- **THEN** construction MUST raise `ValueError`

#### Scenario: Rejecting an empty file name for a dedicated JSON logger

- **WHEN** a caller invokes `get_json_logger("audit", "")` or `get_json_logger("audit", "", base_dir="/tmp")`
- **THEN** the call MUST raise `ValueError` stating the file name must be non-empty, and no `stderr` JSON handler is attached

### Requirement: Valid JSON file base directory types and values

Wherever a JSON file base directory is accepted (`LoggingConfig`, the fluent builder, `setup_logging()`, `get_json_logger()`, and `JSONFileHandler`), a `json_file_base_dir` / `base_dir` that is not `None` MUST be a `str` or `Path` (excluding `bool` and other non-path types) whose string form is non-empty after stripping whitespace and free of NUL bytes; otherwise `ValueError` SHALL be raised before any handler or filesystem side effect occurs.

#### Scenario: Rejecting invalid json_file_base_dir values

- **WHEN** a caller constructs `LoggingConfig(json_file_name="app.jsonl", json_file_base_dir=v)`, `LoggingConfigBuilder().with_json_file("app.jsonl").with_json_base_dir(v).build()`, or calls `get_json_logger("audit", "app.jsonl", base_dir=v)` with `v` in `("", "   ", 123, True, "\x00")`
- **THEN** each call MUST raise `ValueError` before creating any directory or file, and containment MUST NOT silently anchor to `os.getcwd()`

### Requirement: JSON file handler selection depends only on name absence

JSON file handler selection SHALL depend only on whether the JSON file name is `None`, never on its truthiness, so an invalid name never silently falls back to console or `stderr` output.

#### Scenario: Omitted file name still selects stderr JSON output

- **WHEN** a caller invokes `get_json_logger("audit")` or applies `LoggingConfig(json_file_only=True)`
- **THEN** a stream JSON handler writing to `stderr` is attached as before

### Requirement: Console path strip prefix configuration and validation

The configuration system SHALL define `path_strip_prefixes: tuple[str, ...] = ()` on `LoggingConfig`, eagerly validating and snapshotting caller sequences to `tuple[str, ...]` via `object.__setattr__` and raising `ValueError` (never `TypeError`) for `str`, `bytes`, non-sequences, or items that are non-`str`, empty, whitespace-only, slash-only, or contain NUL bytes. Each valid item MUST replace `\` with `/`, strip trailing `/`, and append one `/`.

#### Scenario: Default parity and defensive tuple snapshot

- **WHEN** a caller constructs `LoggingConfig(path_strip_prefixes=items)` from a mutable `list` `["src/app"]` and later mutates `items`
- **THEN** `config.path_strip_prefixes` equals `("src/app/",)`, its type is `tuple`, `LoggingConfig().path_strip_prefixes == ()`, and `LoggingConfigBuilder().build() == LoggingConfig()`

#### Scenario: Rejecting invalid prefix container and item types with ValueError

- **WHEN** `LoggingConfig` is constructed with `path_strip_prefixes` set to `"src/app"`, `b"src/app"`, `True`, `123`, `{"a": "b"}`, `{"src/app"}`, `[""]`, `["   "]`, `["/"]`, `["///"]`, `["src/\x00app"]`, or `[123]`
- **THEN** construction MUST raise `ValueError` (never `TypeError`)

#### Scenario: Full API surface parity and config conflict rejection

- **WHEN** a caller passes `path_strip_prefixes` to `LoggingConfig.from_kwargs()`, `LoggingConfigBuilder.with_console_format()`, `setup_logging()`, or `LoggerFactory.setup()`, or combines `config=` with explicit `path_strip_prefixes=()` or `None`
- **THEN** valid calls preserve normalized prefixes (defensively copied in builder), `to_dict()` includes `"path_strip_prefixes"`, and `config=` combinations MUST raise `ValueError` naming `"path_strip_prefixes"`

### Requirement: ARLOGI_PATH_STRIP_PREFIXES environment override

When `config` is `None`, `setup_logging()` and `LoggerFactory.setup()` SHALL read comma-separated `ARLOGI_PATH_STRIP_PREFIXES` for omitted `path_strip_prefixes` (`explicit > ARLOGI_* > default`), silently ignoring empty or whitespace-only values, trimming items, ignoring empty adjacent/trailing segments where valid items exist, and emitting a `UserWarning` falling back to `()` on invalid items or no valid items. Pre-built configs, builder, and `apply_config()` MUST ignore it.

#### Scenario: Parsing valid comma-separated prefixes with whitespace and empty segments

- **WHEN** `ARLOGI_PATH_STRIP_PREFIXES=" .venv/lib/python3.13/ , src/escalaitor , "` is set and `setup_logging()` is called without `path_strip_prefixes`
- **THEN** the resolved configuration has `path_strip_prefixes == (".venv/lib/python3.13/", "src/escalaitor/")`

#### Scenario: Warning and fallback on invalid or empty-only prefix lists

- **WHEN** `ARLOGI_PATH_STRIP_PREFIXES` is set to `","`, `"/"`, or `"src/app,src/\x00bad"` and `setup_logging()` is called without `path_strip_prefixes`
- **THEN** a `UserWarning` naming `ARLOGI_PATH_STRIP_PREFIXES` is emitted, no exception is raised, and `path_strip_prefixes` falls back to `()`

#### Scenario: Explicit override and config isolation

- **WHEN** `ARLOGI_PATH_STRIP_PREFIXES="src/app/"` is set and the caller invokes `setup_logging(path_strip_prefixes=())`, `setup_logging(path_strip_prefixes=None)`, `LoggingConfig()`, `LoggingConfigBuilder().build()`, `setup_logging(config=cfg)`, or `LoggerFactory.apply_config(cfg)`
- **THEN** explicit `()` or `None` suppresses the env var and resolves to `()`, and pre-built config/builder paths ignore `ARLOGI_PATH_STRIP_PREFIXES`
