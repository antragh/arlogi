# Spec Delta: logging-configuration

## ADDED Requirements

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
