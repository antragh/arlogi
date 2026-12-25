# Spec Delta: json-handlers-and-rotation

## REMOVED Requirements

### Requirement: Idempotent and synchronized JSON stream closure

**Reason**: Body exceeds 500 characters by bundling owned-stream closure, system-stream protection, and post-close emit behavior; split into three single-behavior requirements for `openspec validate --strict` (DA-007).
**Migration**: Behaviors now specified by "Owned JSON stream closure is lock-held and idempotent", "System streams are never owned or closed by JSON handlers", and "Post-close JSONHandler emit is a silent no-op"; all four original scenarios carried over unchanged.

### Requirement: Elapsed-period archive naming on schedule rotation

**Reason**: Body exceeds 500 characters by adding the lexists collision clause to the elapsed-period naming behavior (DA-007).
**Migration**: Behaviors now specified by "Elapsed-period archive naming on schedule boundary crossing" and "Lexists-based archive collision checks".

### Requirement: Exact-pattern retention pruning and non-fatal rotation error recovery

**Reason**: Body exceeds 500 characters by bundling exact-pattern archive matching, non-fatal error degradation, and period-key advancement ordering; split into three single-behavior requirements (DA-007).
**Migration**: Behaviors now specified by "Exact-pattern archive matching for retention pruning", "Non-fatal rotation and pruning error recovery", and "Period-key advancement and pruning before stream reopen"; all three original scenarios carried over unchanged.

### Requirement: JSON file handler parameter validation before filesystem side effects

**Reason**: Body exceeds 500 characters by validating filename/base_dir and rotate_schedule/rotate_retention_count in one requirement (DA-007).
**Migration**: Behaviors now specified by "Filename and base directory validation before filesystem side effects" and "Rotation schedule and retention count validation before filesystem side effects"; all three original scenarios carried over unchanged.

### Requirement: Syslog handler socket release on close

**Reason**: Body exceeds 500 characters by bundling liveness detection/fail-fast, transport-failure degradation, lock-safe close, and TRACE priority mapping; split into four single-behavior requirements (DA-007).
**Migration**: Behaviors now specified by "Syslog handler lock-safe socket release on close", "Syslog socket liveness detection and custom-address fail-fast", "Syslog transport failure degradation", and "TRACE syslog priority mapping"; all six original scenarios carried over unchanged.

## ADDED Requirements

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
