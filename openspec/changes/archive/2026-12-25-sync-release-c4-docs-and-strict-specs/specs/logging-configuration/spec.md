# Spec Delta: logging-configuration

## REMOVED Requirements

### Requirement: Non-empty JSON file name validation

**Reason**: Body exceeds 500 characters by bundling file-name validation, base-directory validation, and None-based handler selection; split into three single-behavior requirements for `openspec validate --strict` (DA-007).
**Migration**: Behaviors now specified by "JSON file name value validation", "Valid JSON file base directory types and values", and "JSON file handler selection depends only on name absence"; all five original scenarios carried over unchanged.

## ADDED Requirements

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
