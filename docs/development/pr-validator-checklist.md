# PR Validator Adversarial Checklist (`arlogi`)

This 5-axis checklist is tailored to `arlogi` and is automatically discovered by `/openspec-gate`. Review every PR and OpenSpec design against all five axes before approval.

## 1. Secret & Credential Hygiene

- `_validate_otlp_endpoint()` and `_validate_netloc_port()` redact embedded URL credentials (`user:pass@`) **before** truncating at `?`, `#`, `;`, whitespace, or Unicode `Cc` control characters (C0, DEL, C1), and re-raise `urlparse()` and `parsed.port` errors with `from None`.
- Non-`str` OTLP endpoint inputs omit raw `repr()` and emit only a `<type>` placeholder.
- `OTEL_EXPORTER_OTLP_HEADERS` and other env secrets never leak into `LoggingConfig`, OTel `Resource` attributes, or formatted logs.
- Any secret-named field on a config dataclass uses `field(repr=False)`.

## 2. Optional OTel Dependency & Global Provider Isolation

- `[project].dependencies` remains `rich` only; `opentelemetry-*` stays strictly in `[project.optional-dependencies].otel`.
- Core `arlogi`, bare `arlogi.otel`, and `arlogi.otel.decorator` never eagerly import `opentelemetry-sdk`.
- `setup_tracing()` and `setup_metrics()` never hijack or shut down a foreign process-global `TracerProvider` or `MeterProvider`.
- `shutdown_tracing()` and `shutdown_metrics()` clear cached and global state in `finally` blocks so restarts succeed, and `@traced` never caches `ProxyTracerProvider`.

## 3. Thread, FD, Rotation & Syslog Fail-Fast Safety

- Lock ordering (`_init_lock`, `_dedicated_lock`, handler locks, OTel `_lock`, `proxy._lock -> meter._lock`) is preserved with no deadlocks.
- Handler reconfiguration uses create-before-detach atomic swaps with rollback on construction failure and zero FD/socket leaks (`ResourceWarning`).
- File rotation and archive pruning degrade non-fatally, prune regular files only (never directories or symlinks), and closed handlers never reopen streams.
- `ArlogiSyslogHandler` enforces the fail-fast socket liveness barrier (`socket is not None and socket.fileno() != -1`, commit `2950609`) on custom addresses, latches `_failed` on `OSError`, and closes idempotently.

## 4. Formatter Framing & Path Containment

- `JSONFormatter` and `SyslogJSONFormatter` produce crash-free single-line JSONL frames and protect standard envelope keys against `extra` collisions.
- `ColoredConsoleHandler` defaults to `markup=False` and escapes caller attribution suffixes.
- `JSONFileHandler` enforces strict `base_dir` path containment and pre-FS validation; `_validate_prefix()` rejects traversal and control characters.
- `is_test_mode()` inspects `sys.modules` only (never environment variables), and `TraceLogger` never mutates caller-supplied `extra` dicts.

## 5. Downstream PyPI Backward Compatibility & Packaging

- Public API exports, signatures (including `ArlogiSyslogHandler(..., facility: int | str)`), and default runtime behavior remain backward-compatible unless explicitly planned as a breaking change.
- `uv build --sdist` stays lean (`/src`, `/tests`, `/README.md`, `/LICENSE`, `/pyproject.toml` only).
- `uv.lock` is synchronized (`uv lock --check`), `Core Only (no-otel)` CI leg excludes `opentelemetry-sdk`/`dev`/`docs`, and `README.md` + `docs/DEVELOPER_GUIDE.md` mirror CI commands.
