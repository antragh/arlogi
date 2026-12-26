# Spec Delta

## ADDED Requirements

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
