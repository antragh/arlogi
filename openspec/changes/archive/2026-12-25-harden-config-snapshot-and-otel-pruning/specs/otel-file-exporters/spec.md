# Spec Delta: otel-file-exporters

## MODIFIED Requirements

### Requirement: Deterministic regular-file-only retention in rotating JSONL writers

Retention pruning in `_RotatingJsonlWriter` SHALL follow the same rules as JSON file handler pruning: it SHALL count and delete only regular files (never directories or symlinks, evaluated without following symlinks), SHALL exclude active files by resolved path, and SHALL order archives newest-first by nanosecond modification time, then by archive timestamp, then by numeric collision suffix (unsuffixed counts as `0`).

#### Scenario: Matching directory does not evict a real telemetry archive

- **WHEN** a telemetry directory contains a real archive `traces-20200101-000000.jsonl` and a newer directory named `traces-20200102-000000.jsonl/`, and a writer with `retention_count=2` opens a new file
- **THEN** `traces-20200101-000000.jsonl` is retained alongside the active file and the directory is left untouched

#### Scenario: Equal modification times keep the newer telemetry archive

- **WHEN** archives `traces-20200101-000000.jsonl` and `traces-20200101-000001.jsonl` share an identical `st_mtime_ns` and a writer with `retention_count=2` opens a new active file
- **THEN** `traces-20200101-000001.jsonl` is retained and `traces-20200101-000000.jsonl` is deleted regardless of directory enumeration order

#### Scenario: Pruning stays non-fatal and needs no OpenTelemetry for the core helper

- **WHEN** pruning encounters `OSError` on `stat()` or unlink, or the core package is imported in an environment without the `otel` extra
- **THEN** telemetry writes continue with `_broken` remaining `False`, and importing the core package never imports `opentelemetry`

## ADDED Requirements

### Requirement: In-process active-file exclusion in shared telemetry directories

`_RotatingJsonlWriter` instances SHALL share a module-level, lock-protected registry of currently active resolved file paths, registered while a writer holds an open active file and released when the stream closes, on I/O failure, and on `close()`. Retention pruning SHALL receive a snapshot of the registry and MUST NOT delete any registered path, so co-located in-process writers sharing directory and prefix never unlink each other's live files, even at `retention_count=1`.

#### Scenario: Second in-process writer never prunes a live sibling's active file

- **WHEN** two `_RotatingJsonlWriter` instances with the same directory and prefix each open their first file and write lines with `retention_count=1`
- **THEN** both active files still exist, and every line written by each writer appears exactly once in its own file

#### Scenario: Closed or failed writers return their active file to normal retention

- **WHEN** the first writer of a co-located pair is `close()`d (or degraded by an injected I/O error) and writers later open enough new files to exceed a small retention limit
- **THEN** the closed writer's former file becomes an ordinary archive candidate eligible for pruning, and the registry holds no active entries for writers that have closed or failed

### Requirement: Multi-process shared-directory retention fence

Shared-directory retention isolation across OS processes SHALL be achieved by configuration rather than coordination: separate processes writing into the same `file_dir` MUST use distinct `file_prefix` values (for example including the worker or process id), because exact-pattern pruning has no cross-process visibility of active files.

#### Scenario: Co-located processes are fenced to distinct prefixes

- **WHEN** two separate OS processes write telemetry into the same `file_dir` using distinct `file_prefix` values
- **THEN** each process's exact-pattern pruning matches only its own prefix and never deletes files owned by the other process
