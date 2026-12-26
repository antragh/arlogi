# json-handlers-and-rotation Specification

## Purpose
Defines safe console rendering, tamper-resistant JSON record formatting, idempotent stream cleanup, base-directory path containment, and non-fatal scheduled JSON file rotation and retention pruning.

## Requirements

### Requirement: Literal console message rendering by default

The colored console handler SHALL render log message text literally (`markup=False`) by default so untrusted message content cannot inject Rich console markup unless the caller explicitly enables `markup=True`.

#### Scenario: Rendering bracketed untrusted text without Rich markup parsing

- **WHEN** a message containing Rich markup syntax such as `"[bold red]injected[/bold red]"` is emitted to a default-configured console handler
- **THEN** the literal bracketed characters are written without applying Rich markup tags or raising markup parse errors

### Requirement: Protected JSON envelope with nested extra collision handling

The JSON formatter SHALL preserve canonical top-level envelope fields (`timestamp`, `level`, `logger_name`, `message`, `module`, `function`, `line_number`, `exception`, and correlation fields `trace_id`/`span_id` when present on the record) and SHALL place any colliding user-supplied `extra` or keyword fields inside a nested `"extra"` JSON object while keeping non-colliding custom fields at the top level.

#### Scenario: Routing colliding custom keys under nested extra object

- **WHEN** a record is logged with custom fields `timestamp="custom-ts"`, `level="FAKE"`, and `user_id=42`
- **THEN** top-level `timestamp` and `level` retain the canonical `LogRecord` values, top-level `user_id` equals `42`, and `"extra"` contains `{"timestamp": "custom-ts", "level": "FAKE"}`

#### Scenario: Preserving user-supplied extra key alongside other collisions

- **WHEN** a record is logged with both a custom `extra={"k": 1}` attribute and a colliding `logger_name="spoof"` attribute
- **THEN** top-level `logger_name` retains `record.name` and the nested `"extra"` object preserves both the user's `"extra"` value and `"logger_name": "spoof"` without data loss

### Requirement: Resilient JSON fallback serialization

When primary JSON serialization fails for any exception (including `TypeError`, `ValueError`, or custom `__str__` errors), the JSON formatter SHALL emit a valid fallback JSON line constructed directly from canonical `LogRecord` fields using safe string conversion rather than re-reading mutated dictionaries.

#### Scenario: Fallback serialization when custom **str** raises an exception

- **WHEN** a custom structured field raises `TypeError`, `ValueError`, or `RuntimeError` during `json.dumps(..., default=str)`
- **THEN** formatting returns a valid JSON string containing canonical record metadata and an `"error"` diagnostic field without raising out of `format()`

### Requirement: Strict base-directory containment for JSON file logs

When `base_dir` (or `json_file_base_dir`) is configured (not `None`), JSON file handler initialization SHALL validate that `base_dir` is a non-empty, non-whitespace `str` or `Path` without NUL bytes, SHALL resolve symlinks and relative segments, and MUST reject any target path that escapes `base_dir` or resolves to the `base_dir` directory itself with `ValueError` before creating directories or opening files.

#### Scenario: Rejecting traversal and symlink escapes outside base_dir

- **WHEN** a JSON file handler is constructed with `base_dir="/var/log/app"` and `filename="../outside.jsonl"` or a symlink pointing outside `base_dir`
- **THEN** initialization MUST raise `ValueError` before creating directories or opening files outside `base_dir`

#### Scenario: Rejecting path equal to base_dir directory

- **WHEN** a JSON file handler is constructed with `base_dir="/var/log/app"` and `filename="."` or `filename="/var/log/app"`
- **THEN** initialization MUST raise `ValueError`

#### Scenario: Rejecting empty, whitespace, or non-path base_dir

- **WHEN** `JSONFileHandler("app.jsonl", base_dir=v)` is called with `v` in `("", "   ", 123, True, "\x00")`
- **THEN** initialization MUST raise `ValueError` before resolving `os.getcwd()` or creating any directory or file

### Requirement: Current-hour archive naming for unscheduled manual rotation

A JSON file handler without a rotation schedule SHALL name each manually rotated archive after the local hour (`YYYY-MM-DD-HH`) in which that rotation runs and MUST NOT retain a period key across rotations, including after a no-op rotation of an empty file.

#### Scenario: Repeated manual rotations across days on an unscheduled handler

- **WHEN** a logger from `get_json_logger("audit", "audit.jsonl")` writes events and `rotate_json_logger("audit")` is called at `2026-06-10 10:00`, `2026-06-13 15:00`, and `2026-07-01 09:00`
- **THEN** the archives are `audit-2026-06-10-10.jsonl`, `audit-2026-06-13-15.jsonl`, and `audit-2026-07-01-09.jsonl` with no `.1`/`.2` collision suffixes

#### Scenario: Empty-file no-op does not freeze the archive name

- **WHEN** `rotate_now()` is called on an unscheduled handler with an empty file at `2026-06-10 10:00` and again after writing events at `2026-07-01 09:00`
- **THEN** the first call returns `False` and the second call archives to `audit-2026-07-01-09.jsonl`

### Requirement: Deterministic regular-file-only archive retention

Retention pruning SHALL count and delete only regular files (never directories or symlinks, evaluated without following symlinks), SHALL exclude the active log file by resolved path, and SHALL order archives newest-first by nanosecond modification time, then by archive timestamp key, then by numeric collision suffix (unsuffixed counts as `0`, so `.10` is newer than `.2`), deleting only entries beyond the retention count.

#### Scenario: Matching directory or symlink does not consume a retention slot

- **WHEN** a directory contains a real archive `app-2026-06-10.jsonl`, a newer directory named `app-2026-06-15.jsonl/`, and a newer symlink `app-2026-06-16.jsonl`, and `app.jsonl` rotates with `rotate_retention_count=2`
- **THEN** the real archives `app-2026-06-10.jsonl` and the newly rotated archive are both retained and the directory and symlink are left untouched

#### Scenario: Equal modification times prune the older archive

- **WHEN** rotated archives `app-2026-06-10.jsonl`, `app-2026-06-10.1.jsonl`, and `app-2026-06-10.2.jsonl` share an identical `st_mtime_ns` and pruning runs with `rotate_retention_count=2`
- **THEN** `app-2026-06-10.jsonl` is deleted and `app-2026-06-10.1.jsonl` and `app-2026-06-10.2.jsonl` are retained regardless of directory enumeration order

### Requirement: Structured JSON formatting for syslog handler

`ArlogiSyslogHandler` SHALL accept `syslog_format` (`"text"` or `"json"`, default `"text"`), validate it before opening any socket, store `self.syslog_format`, and attach either the standard text formatter or `SyslogJSONFormatter(JSONFormatter)` (`<name>[<pid>]: <single-line JSON>`) across primary, UDP fallback, and `_failed` paths; `HandlerFactory.create_syslog(config)` SHALL forward `config.syslog_format`.

#### Scenario: Formatting records in text and json syslog modes

- **WHEN** a `LogRecord` with `user_id=42` and colliding attribute `level="FAKE"` (plus optional `trace_id`/`span_id`) is formatted by `ArlogiSyslogHandler(syslog_format="text")` vs `ArlogiSyslogHandler(syslog_format="json")`
- **THEN** `"text"` emits `"%(name)s[%(process)d]: %(levelname)s: %(message)s"`, while `"json"` uses `SyslogJSONFormatter` emitting `<record.name>[<record.process>]: <json_payload>` where `<json_payload>` is valid single-line JSON preserving canonical envelope keys, top-level custom fields, nested `"extra"` collisions, and correlation IDs

#### Scenario: Escaping multiline messages and tracebacks to single-line syslog JSON

- **WHEN** `SyslogJSONFormatter.format()` formats a record whose message or `exc_info` traceback contains newline characters
- **THEN** the resulting formatted string contains no literal `\n` line breaks so syslog frames remain single-line events

#### Scenario: Failing fast on invalid syslog_format without opening or leaking sockets

- **WHEN** `ArlogiSyslogHandler(address="/dev/log", syslog_format="jsonl")` or `ArlogiSyslogHandler(address=("localhost", 514), syslog_format="JSON")` is instantiated
- **THEN** `ValueError` is raised immediately before creating any socket or falling back silently

#### Scenario: Preserving SyslogJSONFormatter across fallback and degraded states

- **WHEN** `ArlogiSyslogHandler(address="/dev/log", syslog_format="json")` falls back to UDP `("localhost", 514)` or enters `_failed = True` when both fail
- **THEN** `handler.syslog_format == "json"` and `isinstance(handler.formatter, SyslogJSONFormatter)` holds in all initialization outcomes

#### Scenario: Resilient fallback JSON on unserializable field in syslog JSON mode

- **WHEN** a custom structured attribute raises in `__str__` while formatting with `SyslogJSONFormatter`
- **THEN** formatting succeeds and emits `<record.name>[<record.process>]: <fallback_json>` containing canonical metadata and an `"error"` field without raising

#### Scenario: Forwarding syslog_format through HandlerFactory

- **WHEN** `HandlerFactory.create_syslog(LoggingConfig(use_syslog=True, syslog_format="json"))` is called
- **THEN** the returned `ArlogiSyslogHandler` has `syslog_format == "json"` and uses `SyslogJSONFormatter`

### Requirement: Configurable console path layout and thread-safe rendering

`ColoredConsoleHandler` SHALL accept keyword-only `path_position` (`"right"`, `"above"`, `"below"`) and `path_style` (`"relative"`, `"filename"`), validate both eagerly, fix `_log_render.show_path` at construction to `show_path and path_position == "right"`, and render `"above"` / `"below"` paths via `rich.console.Group` so the message grid uses full width. `HandlerFactory.create_console()` SHALL forward both options.

#### Scenario: Rendering right-aligned relative path by default

- **WHEN** `ColoredConsoleHandler` is initialized with default arguments (`show_path=True`, `path_position="right"`, `path_style="relative"`)
- **THEN** `_log_render.show_path` is `True` and `render()` places the relative `path:lineno` in the right-hand column identically to previous releases

#### Scenario: Rendering above and below paths without squeezing the message column

- **WHEN** a record from a deep module path (e.g. 50+ characters) is logged to a `ColoredConsoleHandler(console=Console(width=80), show_path=True, path_position="above")` (or `"below"`) with a 60-character message
- **THEN** `_log_render.show_path` is `False`, the message grid omits the right-hand path column so the 60-character message stays on a single unwrapped line, and the `path:lineno` line (styled with `"log.path"`) appears immediately above (or below) the message row

#### Scenario: Preserving timestamps, levels, multi-line alignment, and rich tracebacks

- **WHEN** `ColoredConsoleHandler` renders multi-line messages or exception tracebacks with `show_time=True`, `show_level=True`, and `path_position` set to `"above"` or `"below"`
- **THEN** timestamps, level indicators, multi-line message alignment, and rich tracebacks remain intact inside the message grid while the `path:lineno` line renders above or below the group

#### Scenario: Suppressing path rendering when show_path is False

- **WHEN** `ColoredConsoleHandler` is initialized with `show_path=False` and `path_position` in `("right", "above", "below")`
- **THEN** `_log_render.show_path` is `False` and neither a path column nor an above/below path line is rendered

#### Scenario: Thread-safe non-mutating render across concurrent emissions

- **WHEN** multiple threads concurrently log through a single `ColoredConsoleHandler` configured with `path_position="above"` or `"below"`
- **THEN** `_log_render.show_path` remains `False` throughout and every emitted record renders complete without interleaved corruption or mutation

#### Scenario: Rejecting invalid options eagerly and forwarding from HandlerFactory

- **WHEN** `ColoredConsoleHandler(path_position="top")` or `ColoredConsoleHandler(path_style="basename")` is constructed, or `HandlerFactory.create_console(LoggingConfig(path_position="above", path_style="filename"))` is called
- **THEN** invalid arguments raise `ValueError` eagerly and `HandlerFactory.create_console()` returns a handler with `path_position == "above"` and `path_style == "filename"`

### Requirement: Console path style resolution and literal path rendering

When `path_style` is `"relative"`, `ColoredConsoleHandler` SHALL compute paths relative to `project_root` (falling back to filename on `ValueError` or `OSError`); when `path_style` is `"filename"`, it SHALL use only the file basename (`Path(record.pathname).name`). In `"above"` and `"below"` modes, the path line SHALL render `f"{path}:{record.lineno}"` (or `path` if `lineno` is falsy) literally as a `rich.text.Text` styled with `"log.path"`, immune to Rich markup injection.

#### Scenario: Displaying filename-only paths in right, above, and below layouts

- **WHEN** a record from `src/arodonata/adapters/checkpoint/session_cleaner.py` at line `165` is rendered with `path_style="filename"` across `"right"`, `"above"`, and `"below"`
- **THEN** the rendered path is `"session_cleaner.py:165"` without parent directory segments

#### Scenario: Rendering bracketed file paths literally in above/below modes

- **WHEN** a record originates from a directory containing Rich-like brackets such as `svc[v2]/worker.py` with `path_position="above"`
- **THEN** the rendered path line preserves the literal `[v2]` text without interpreting it as Rich markup

### Requirement: Reservation of underscore-prefixed record attributes in JSON output

Record attributes whose keys start with `"_"` SHALL be reserved for internal record attributes (such as `_arlogi_attribution` injected by `TraceLogger` caller attribution) and MUST be excluded entirely from JSON output by `JSONFormatter` and `SyslogJSONFormatter`, appearing neither at the top level nor inside the nested `"extra"` collision object.

#### Scenario: Underscore-prefixed record attributes are reserved and excluded

- **WHEN** a record carries attributes whose keys start with `"_"` (such as an `extra={"_request_id": "req-42"}` attribute alongside the internal `_arlogi_attribution`) and is formatted by `JSONFormatter` or `SyslogJSONFormatter`
- **THEN** no key starting with `"_"` appears at the top level or inside the nested `"extra"` object of the emitted JSON

### Requirement: Owned JSON stream closure is lock-held and idempotent

Closing a JSON stream handler that owns a custom non-system stream SHALL acquire the handler lock across flush and stream closure, SHALL close and release the owned stream even when flushing raises, and SHALL safely allow repeated `close()` calls without raising `ValueError`.

#### Scenario: Calling close twice on an owned file or BytesIO stream

- **WHEN** `handler.close()` is invoked multiple times on a `JSONHandler` wrapping an open file or `io.BytesIO` stream
- **THEN** the first call flushes and closes the stream under lock and subsequent calls complete without raising `ValueError: I/O operation on closed file`

#### Scenario: Releasing an owned stream when flush fails during close

- **WHEN** a `JSONHandler` wraps an owned stream whose `flush()` raises `BrokenPipeError` (or `OSError` with `ENOSPC`) and `handler.close()` is called
- **THEN** the owned stream is closed (`stream.closed` is `True`), the handler's stream reference is cleared, and a second `handler.close()` call completes without raising

### Requirement: System streams are never owned or closed by JSON handlers

System streams (`sys.stdout`, `sys.stderr`, `sys.__stdout__`, `sys.__stderr__`) MUST never be treated as owned or closed by a JSON stream handler, even when passed explicitly or when standard streams are redirected.

#### Scenario: Never closing an explicitly passed system stream under redirection

- **WHEN** a handler is constructed with `JSONHandler(stream=sys.stderr)` and later closed inside `contextlib.redirect_stderr(io.StringIO())`
- **THEN** the original stderr stream remains open (`closed` is `False`) after `handler.close()` returns

### Requirement: Post-close JSONHandler emit is a silent no-op

Once a `JSONHandler` is closed, `JSONHandler.emit()` SHALL return immediately without writing to any stream or invoking `handleError()`.

#### Scenario: Post-close emit on JSONHandler is a silent no-op

- **WHEN** `handler.close()` has completed on a `JSONHandler` wrapping either a custom stream or `sys.stderr` and `handler.handle(record)` is subsequently called
- **THEN** `emit()` returns without writing to the stream and without calling `handleError()` or writing `--- Logging error ---` to `sys.stderr`

### Requirement: Elapsed-period archive naming on schedule boundary crossing

When an incoming log record crosses a configured schedule boundary (`hour`, `day`, `week`, or `month`), or when a manual rotation (`rotate_now()` or `rotate_json_logger()`) runs after such a boundary has elapsed without an intervening record, the JSON file handler SHALL name the rotated archive file using the elapsed active period key before advancing the active period key to the newly entered period.

#### Scenario: Daily boundary rotation names archive after the completed day

- **WHEN** a daily-rotating `app.jsonl` writes events on `2026-06-10` and then emits its first event on `2026-06-11`
- **THEN** the `2026-06-10` events are archived to `app-2026-06-10.jsonl` and subsequent manual rotation on `2026-06-11` writes to `app-2026-06-11.jsonl` without spurious `.1` collision suffixes

#### Scenario: Manual rotation after an elapsed boundary names archive after the completed day

- **WHEN** a daily-rotating `app.jsonl` writes events on `2026-06-10` and `rotate_now()` is called at `2026-06-11 00:05` before any `2026-06-11` record is emitted
- **THEN** the `2026-06-10` events are archived to `app-2026-06-10.jsonl` (not `app-2026-06-11.jsonl`) and the active period key advances to `2026-06-11`

### Requirement: Lexists-based archive collision checks

Archive collision checks during rotation SHALL use `os.path.lexists()` so existing entries, including dangling symlinks, are not overwritten.

#### Scenario: Dangling symlink at archive target forces a collision suffix

- **WHEN** a dangling symlink `app-2026-06-10.jsonl` exists in the log directory and a daily-rotating `app.jsonl` archives the `2026-06-10` period
- **THEN** rotation does not write through the dangling symlink and instead archives to the next free numeric-suffixed name

### Requirement: Exact-pattern archive matching for retention pruning

Retention pruning SHALL match only archive files belonging to the handler's exact stem, valid period-key format, and optional numeric collision suffix (even when directory or file names contain glob metacharacters).

#### Scenario: Preserving sibling hyphenated log files and pruning inside bracketed directories

- **WHEN** `app.jsonl` rotates in a directory that also contains `app-audit.jsonl` (or inside a directory named `svc[v2]/`) with `rotate_retention_count=1`
- **THEN** `app-audit.jsonl` is never deleted and excess `app-<period>.jsonl` archives inside `svc[v2]/` are pruned to the retention limit

### Requirement: Non-fatal rotation and pruning error recovery

Any filesystem error during rotation, stream reopening, or `stat()`/unlink pruning MUST degrade non-fatally without raising out of `emit()`, `rotate_now()`, or `rotate_json_logger()`.

#### Scenario: Non-fatal recovery when stream reopen or file stat fails during rotation

- **WHEN** `rotate_now()` or `rotate_json_logger()` encounters `PermissionError` or `OSError` during `os.replace()`, `_open()`, or concurrent archive deletion during pruning
- **THEN** no exception escapes to the caller and `rotate_now()` returns `False` when rotation did not complete

### Requirement: Period-key advancement and pruning before stream reopen

When `os.replace()` archives the current file during rotation, `_active_period_key` SHALL advance and `_prune_rotated_files()` SHALL execute before attempting to reopen the active stream, and persistent reopen failures MUST NOT invoke `_report_rotation_error()` more than once per rotation attempt.

#### Scenario: Period key advances and retention prunes even when _open() fails after os.replace()

- **WHEN** a daily-rotating `JSONFileHandler` (`rotate_retention_count=1`) rotates across a day boundary (`2026-06-10` -> `2026-06-11`), `os.replace("app.jsonl", "app-2026-06-10.jsonl")` succeeds, and the subsequent `self._open()` raises `OSError`
- **THEN** `_active_period_key` is already updated to `"2026-06-11"`, older expired archives are pruned, subsequent `2026-06-11` emissions do not create a misdated `app-2026-06-10.1.jsonl` that evicts `app-2026-06-10.jsonl`, and persistent `_open()` failure reports at most once

### Requirement: Filename and base directory validation before filesystem side effects

The JSON file handler SHALL validate `filename` (non-empty, non-whitespace `str` without NUL bytes, regardless of whether `base_dir` is set) and `base_dir` (when not `None`, `str` or `Path` with non-empty stripped string and no NUL bytes) and MUST raise `ValueError` before creating any directory, creating any file, or opening any stream.

#### Scenario: Rejecting empty or non-string filename without base_dir

- **WHEN** `JSONFileHandler(bad_name)` is constructed with `bad_name` in `("", "   ", 123, "\x00")` and `base_dir=None`
- **THEN** construction raises `ValueError` before creating any file or raising `IsADirectoryError` / `AttributeError`

### Requirement: Rotation schedule and retention count validation before filesystem side effects

The JSON file handler SHALL validate `rotate_schedule` (when not `None`, a `str` in `{"hour", "day", "week", "month"}` raising `ValueError` with `"Invalid rotate_schedule"` otherwise) and `rotate_retention_count` (when not `None`, a non-boolean integer `>= 1`) and MUST raise `ValueError` before creating any directory, creating any file, or opening any stream.

#### Scenario: Rejecting an invalid schedule without leaving files or descriptors

- **WHEN** `JSONFileHandler("sub/app.jsonl", rotate_schedule="invalid")`, `rotate_schedule=""`, or `rotate_schedule=["day"]` is constructed in an empty directory
- **THEN** construction raises `ValueError` matching `"Invalid rotate_schedule"`, neither `sub/` nor `sub/app.jsonl` is created, and no `ResourceWarning: unclosed file` is emitted

#### Scenario: Rejecting invalid retention counts

- **WHEN** `JSONFileHandler("app.jsonl", rotate_retention_count=...)` is constructed with `0`, `-1`, `True`, `False`, or `"7"`
- **THEN** construction raises `ValueError` and no archive can be deleted by a later rotation

### Requirement: Syslog handler lock-safe socket release on close

Closing the syslog handler SHALL acquire the handler lock, set `_closed = True` so subsequent `emit()` calls return early without reopening a socket, release any open socket even when `_failed` is `True`, and complete without raising even if initialization failed.

#### Scenario: Closing a handler whose initialization failed

- **WHEN** both the `/dev/log` and `("localhost", 514)` fallbacks fail during construction and `handler.close()` is called twice
- **THEN** both calls complete without raising

#### Scenario: Post-close emit never reopens a closed syslog socket

- **WHEN** `handler.close()` completes on an `ArlogiSyslogHandler` and a subsequent `handler.handle(record)` runs
- **THEN** `emit()` sees `_closed == True` and returns immediately without calling `createSocket()` or emitting `ResourceWarning`

### Requirement: Syslog socket liveness detection and custom-address fail-fast

After initialization, `ArlogiSyslogHandler` SHALL verify Unix socket liveness (`self.socket is not None and self.socket.fileno() != -1`) so stale or permission-denied `"/dev/log"` sockets fall back to `("localhost", 514)` (or degrade to `_failed = True`) while custom non-`"/dev/log"` Unix socket failures raise `OSError` immediately.

#### Scenario: Stale or permission-denied /dev/log triggers UDP fallback on Python 3.13

- **WHEN** `/dev/log` exists on disk as a stale or refused Unix socket and `ArlogiSyslogHandler(address="/dev/log")` is constructed on Python 3.13
- **THEN** the handler detects the dead Unix socket (`fileno() == -1`), falls back to UDP `("localhost", 514)` (or marks `_failed = True` if UDP also fails), and does not flood `stderr` on subsequent `emit()` calls

#### Scenario: Custom non-/dev/log Unix socket fails fast with OSError

- **WHEN** `ArlogiSyslogHandler(address="/nonexistent_socket_path")` is constructed with an unreachable custom Unix socket path
- **THEN** initialization raises `OSError` immediately instead of silently leaving a closed socket

### Requirement: Syslog transport failure degradation

On transport `OSError` during `emit()` or `handleError()`, `ArlogiSyslogHandler` SHALL set `_failed = True` and close/clear the socket under lock without flooding `sys.stderr`.

#### Scenario: Closing after a post-initialization emit failure

- **WHEN** an `ArlogiSyslogHandler(address=("localhost", 514))` opens a socket, a transport `OSError` or exception occurs inside `emit()` marking `_failed = True`, and `cleanup_syslog_logger()` or `handler.close()` runs
- **THEN** the socket is closed (`fileno() == -1`), subsequent `emit()` calls are silent no-ops without `stderr` tracebacks, and `close()` completes without raising

### Requirement: TRACE syslog priority mapping

`ArlogiSyslogHandler` SHALL map `"TRACE"` to `"debug"` in `priority_map`.

#### Scenario: Mapping TRACE level records to syslog DEBUG priority

- **WHEN** a `LogRecord` at level `TRACE` (`5`) is emitted via `ArlogiSyslogHandler` in `"text"` or `"json"` mode
- **THEN** `mapPriority("TRACE")` returns `"debug"` and the syslog frame encodes PRI `<15>` (`LOG_USER | LOG_DEBUG`) rather than `<12>` (`WARNING`)

### Requirement: Literal console path prefix stripping

`ColoredConsoleHandler` SHALL accept keyword-only `path_strip_prefixes: Sequence[str] | None = None` (validated identically to `LoggingConfig`). In `_resolve_path()`, when `path_style == "relative"` and prefixes are configured, it SHALL normalize `\` to `/` on the relative path, strip the first matching literal prefix once (single-pass, segment-boundary safe), and fall back to `Path(record.pathname).name` if stripping leaves an empty string.

#### Scenario: First-match-wins single-pass stripping on segment boundary

- **WHEN** `ColoredConsoleHandler` has `path_style="relative"` and `path_strip_prefixes=("src/app/", "src/")`
- **THEN** `src/app/server.py` renders as `server.py`, `src/app_v2/main.py` renders as `app_v2/main.py` (never `_v2/main.py`), and `src/app/src/util.py` strips only `src/app/` once to `src/util.py`

#### Scenario: Empty-result fallback and Windows separator normalization

- **WHEN** stripping a normalized prefix would leave `""`, or a relative path uses `\` separators (such as `src\\escalaitor\\server\\middleware.py`)
- **THEN** an empty result falls back to `Path(record.pathname).name` and backslashes normalize to `/` before matching

#### Scenario: No-op when empty or when path_style is filename

- **WHEN** `path_strip_prefixes` is empty (default) or `path_style == "filename"`
- **THEN** `_resolve_path()` preserves byte-identical existing behavior and ignores prefix stripping in `"filename"` mode

#### Scenario: Forwarding path_strip_prefixes through HandlerFactory

- **WHEN** `HandlerFactory.create_console(LoggingConfig(path_strip_prefixes=("src/app",)))` is called
- **THEN** the returned `ColoredConsoleHandler` has `path_strip_prefixes == ("src/app/",)`
