# otel-lifecycle Specification

## Purpose
Defines provider-restart-resilient `@traced` span instrumentation across sync, async, and generator functions, strict OTLP endpoint bootstrap with clean rollback, and chained log-correlation idempotency while preserving the `opentelemetry-api`-only lazy import boundary.

## Requirements

### Requirement: Complete sync and async generator lifecycle forwarding in @traced

Sync and async generator functions decorated with `@traced` SHALL not leak open spans when argument binding raises, SHALL close the underlying generator on early consumer abandonment (`close()` / `aclose()`), and SHALL preserve `send()`/`asend()`, `throw()`/`athrow()`, and `StopIteration.value` return values. This forwarding MUST be identical whether per-module gating (`set_trace_modules()`) enables or disables the span.

#### Scenario: Closing inner generator on early break and argument-binding errors

- **WHEN** a consumer breaks early from a `@traced` sync or async generator (triggering `close()`/`aclose()`) or passes invalid call arguments (`TypeError`)
- **THEN** the inner generator's `finally` block executes and any started span is ended cleanly without leaking active spans

#### Scenario: Forwarding send, throw, and return values through @traced generators

- **WHEN** a caller drives a `@traced` generator with `.send(value)`, `.throw(exc)`, or inspects the `StopIteration.value` returned by `yield from`
- **THEN** sent values, thrown exceptions, and generator return values are forwarded identically to the undecorated generator

#### Scenario: Gated-off async generator forwards asend, athrow, and aclose

- **WHEN** `set_trace_modules({"<module>": False})` disables spans for the module of a `@traced` async generator that computes `val = yield x`, catches `RuntimeError` to yield `"caught:<msg>"`, and records cleanup in `finally`, and a caller performs `await agen.asend(7)`, `await agen.athrow(RuntimeError("boom"))`, and `await agen.aclose()`
- **THEN** the inner generator receives `7`, yields `"caught:boom"` from its own handler, and its `finally` block runs on `aclose()`, exactly as the undecorated generator would, and no span is started

#### Scenario: Gated-off decorated async generator remains an async generator function

- **WHEN** an async generator function is decorated with `@traced` and its module is gated off
- **THEN** `inspect.isasyncgenfunction()` on the decorated callable returns `True` and plain `async for` iteration yields the same items as the undecorated generator

### Requirement: Chained LogRecordFactory idempotency for log correlation

`install_log_correlation()` SHALL detect prior installation even when third-party wrappers (via `_arlogi_prev_factory`, `__wrapped__`, `functools.partial` including callable `args` and `keywords`, or closure cells) have subsequently wrapped `logging.getLogRecordFactory()`, avoiding duplicate correlation wrapper stacking.

#### Scenario: Calling install_log_correlation after third-party factory wrapping

- **WHEN** `install_log_correlation()` is called, a third-party closure wraps `logging.setLogRecordFactory()`, and `install_log_correlation()` is called again
- **THEN** no second correlation wrapper is installed on top of the third-party factory

#### Scenario: Calling install_log_correlation after third-party functools.partial wrapping

- **WHEN** `install_log_correlation()` is called, a third-party wrapper wraps the factory via `functools.partial(wrapper, prev_factory)` or `functools.partial(wrapper, prev=prev_factory)`, and `install_log_correlation()` is called again
- **THEN** `_has_arlogi_correlation()` detects the prior correlation factory through `node.args`/`node.keywords` and no duplicate correlation wrapper is stacked

### Requirement: Generator cleanup runs inside the generator span

When early `close()` / `aclose()` on a traced `@traced` generator runs the inner generator's cleanup, that cleanup MUST execute with the generator's span as the current span, and an exception raised by the cleanup MUST be recorded on the span as an exception event with `ERROR` status before it propagates. Normal close and `asyncio.CancelledError` MUST NOT set `ERROR` status.

#### Scenario: Cleanup observes the generator span as current

- **WHEN** a consumer breaks early from a traced sync or async `@traced` generator whose `finally` block captures `trace.get_current_span()` and starts a child span, with no other span active
- **THEN** the captured current span is the generator's span and the child span's parent is the generator's span

#### Scenario: Cleanup exception marks the span as failed

- **WHEN** the `finally` block of a traced `@traced` sync or async generator raises `RuntimeError("cleanup boom")` during early `close()` / `aclose()`
- **THEN** `RuntimeError("cleanup boom")` propagates to the caller and the ended span has `StatusCode.ERROR` and exactly one exception event for it

#### Scenario: Clean early close keeps non-error status

- **WHEN** a consumer breaks early from a traced `@traced` generator whose cleanup does not raise, or the consuming task is cancelled
- **THEN** the span is ended exactly once with a status other than `ERROR` and no exception event

### Requirement: Shutdown always leaves providers restartable

`shutdown_tracing()` and `shutdown_metrics()` SHALL clear arlogi's cached provider and release the corresponding global provider slot even when the provider's own `shutdown()` raises, and SHALL then re-raise the original exception to the caller.

#### Scenario: Metrics restart after a failing reader shutdown

- **WHEN** `setup_metrics()` installs provider P1 whose metric reader raises during shutdown, `shutdown_metrics()` is called, and `setup_metrics()` is called again
- **THEN** `shutdown_metrics()` raises the provider's shutdown exception, the second `setup_metrics()` returns a new provider that is not P1, logs no "called more than once" warning, and exports subsequently recorded metrics

#### Scenario: Tracing restart after a failing span processor shutdown

- **WHEN** `setup_tracing()` installs provider P1 with a span processor that raises during shutdown, `shutdown_tracing()` is called, and `setup_tracing()` is called again
- **THEN** `shutdown_tracing()` raises the processor's exception, the second `setup_tracing()` returns a new provider that is not P1 and is the active global provider, and spans from `@traced` functions are exported by it

#### Scenario: Repeated shutdown after a failure is a no-op

- **WHEN** `shutdown_metrics()` or `shutdown_tracing()` has raised because provider shutdown failed and is then called again before any new setup
- **THEN** the second call returns without raising and without calling the failed provider's `shutdown()` again

### Requirement: OTLP endpoint validation error redaction

When `_validate_otlp_endpoint()` rejects a malformed OTLP endpoint with `ValueError`, it SHALL preserve the `"Invalid OTLP endpoint"` prefix, redact userinfo up to the last `@` before truncating at `?`, `#`, `;`, whitespace, or Unicode `Cc` control characters (C0, DEL, C1), and re-raise `urlparse()` (including Python 3.13 NFKC-netloc) and `parsed.port` `ValueError`s with `from None`.

#### Scenario: Redacting credentials, query strings, and fragments in OTLP ValueError

- **WHEN** `setup_tracing()` or `setup_metrics()` is called with a malformed OTLP endpoint containing secrets (such as `"https://alice:S3CR3T@collector:4318?token=TOK#frag"`, `"http://alice:S3;CRET@collector:4318"`, `"http://u:pa ss@collector:4318"`, `"http://u:pa/ss@collector:4318"`, `"http://u:p?w@collector:4318"`, `"http://u:p#w@collector:4318"`, `"http://u:PASS\u2100@collector:4318"`, `"http://u:PASS@collector:4318\x9b31m"`, `"ftp://admin:PASS@collector:4318"`, `"http://u:PASS@collector:99999"`, `"http://u:PASS@collector:4318\r\nAuthorization: Bearer TOK"`, or `"http://u:PASS@[::1"`)
- **THEN** `ValueError` is raised matching `"Invalid OTLP endpoint"`, zero secret substrings appear in `str(exc)`, `repr(exc)`, or `exc.__cause__`, and zero background OTel threads are leaked

#### Scenario: Non-string OTLP endpoints omit raw object representations

- **WHEN** `_validate_otlp_endpoint()` is called with a non-string value such as `0`, `False`, or a custom object
- **THEN** `ValueError` is raised matching `"Invalid OTLP endpoint"` showing only the type placeholder (for example `<int>`, `<bool>`) without calling `repr()` on the raw object

### Requirement: @traced resolves tracers against the active global provider

Functions decorated with `@traced` SHALL resolve their tracer against the currently active global `TracerProvider` so spans continue recording after an in-process `shutdown_tracing()` followed by `setup_tracing()`, without importing `opentelemetry-sdk`.

#### Scenario: Emitting spans after shutdown_tracing and setup_tracing restart

- **WHEN** a module-level `@traced` function executes under a first `TracerProvider`, `shutdown_tracing()` and `setup_tracing()` are called in-process, and the same `@traced` function executes again
- **THEN** spans from the post-restart invocation are exported by the new `TracerProvider`

### Requirement: Tracer cache keyed to its originating provider

A cached tracer MUST always originate from the exact provider it is cached against, and `@traced` MUST NOT cache tracers keyed against `opentelemetry.trace.ProxyTracerProvider`, so concurrent callers never pair `_PROXY_TRACER_PROVIDER` with a real SDK tracer or latched `ProxyTracer` across a shutdown-and-restart gap.

#### Scenario: Concurrent invocations across a provider swap never return a stale tracer

- **WHEN** a `@traced` function has run under provider P0, provider P1 becomes the global provider, and thread A is paused inside P1's tracer acquisition for that function while thread B invokes the same `@traced` function
- **THEN** thread B's span is recorded by P1 (never by a tracer obtained from P0), and once both threads finish every span from both invocations is exported by P1

#### Scenario: Tracer is acquired from the provider the cache is keyed on

- **WHEN** the global `TracerProvider` changes between reading the current provider and acquiring the tracer inside a `@traced` invocation
- **THEN** the tracer used for that invocation is the one returned by the provider that was read, and the cache entry pairs that provider with that tracer

#### Scenario: ProxyTracerProvider is never cached across setup_tracing and shutdown_tracing

- **WHEN** a `@traced` invocation runs concurrently with `setup_tracing()` (or caches a `ProxyTracer` that latches onto P1) and `shutdown_tracing()` subsequently clears the global `TracerProvider`
- **THEN** post-shutdown `@traced` invocations during the gap obtain a fresh no-op `NonRecordingSpan` rather than recording spans against shut-down P1

### Requirement: OTLP endpoint disable semantics with validate-before-construct rollback

`setup_tracing()` and `setup_metrics()` SHALL treat `otlp_endpoint=None` or `otlp_endpoint=""` as remote OTLP export disabled (file-only export) and SHALL validate any other `otlp_endpoint` value before constructing any `TracerProvider`, `BatchSpanProcessor`, or `PeriodicExportingMetricReader`, and MUST shut down partially created components if initialization fails.

#### Scenario: Empty string OTLP endpoint disables remote export for file-only mode

- **WHEN** `setup_tracing(..., otlp_endpoint="")` or `setup_metrics(..., otlp_endpoint="")` is called
- **THEN** initialization succeeds with only the rotating file exporter configured and no remote OTLP exporter attached

### Requirement: OTLP endpoint URL grammar constraints

A configured `otlp_endpoint` MUST be a non-empty `str` with an `http`/`https` scheme, a non-empty `hostname`, and `1 <= port <= 65535` when a port is specified with no dangling empty `:` separator; the URL MUST NOT contain empty `//` path segments or whitespace, control characters, `?`, `#`, or `;` delimiters anywhere; valid path prefixes are preserved before `/v1/traces` and `/v1/metrics`.

#### Scenario: Rejecting malformed OTLP endpoints without leaking background threads

- **WHEN** `setup_tracing()` or `setup_metrics()` is called with `" "`, `"   "`, `0`, `False`, `"http://:4318"`, `"http://localhost:99999"`, `"http://localhost:0"`, `"http://localhost:"`, `"http://[::1]:"`, `"http://localhost:4318\r\n"`, `"http://collector:4318?"`, `"http://collector:4318#"`, `"http://collector:4318/otlp;"`, `"http://collector:4318?token=x"`, `"http://collector:4318//"`, or `"http://collector:4318//otlp"`
- **THEN** `ValueError` is raised and zero new OTEL background threads remain alive

### Requirement: Attribute-checked slot release and global provider acceptance

When releasing global provider slots during shutdown, helper functions SHALL verify attribute existence before mutation, and `setup_tracing()` / `setup_metrics()` MUST verify that the newly constructed provider became the active global provider, shutting down and not caching the new provider if an external global provider rejected override.

#### Scenario: Preserving an externally registered global TracerProvider

- **WHEN** an external library registers its own global `TracerProvider` before `setup_tracing()` is called
- **THEN** `setup_tracing()` shuts down its unused provider without caching `_tracer_provider` and a subsequent `shutdown_tracing()` does not clobber the external provider

#### Scenario: Tolerating missing proxy meter provider internals

- **WHEN** `shutdown_metrics()` runs against an `opentelemetry-api` build whose proxy meter provider lacks the expected lock or delegate attribute
- **THEN** no exception is raised, the arlogi-owned global slot is still released, and a single warning is logged that re-initialisation may be ignored

### Requirement: Proxy meter provider release stops stale delegates

Releasing the global `MeterProvider` slot MUST also stop the OpenTelemetry API's proxy meter provider and any pre-existing `_ProxyMeter` / `_ProxyInstrument` instances registered in `proxy._meters` from delegating to the shut-down provider, acquiring locks in `proxy._lock` -> `meter._lock` order.

#### Scenario: Meter acquired between shutdown_metrics and setup_metrics records to the new provider

- **WHEN** `setup_metrics()` installs provider P1, `shutdown_metrics()` is called, `metrics.get_meter("app.between")` creates a counter that is incremented after a subsequent `setup_metrics()` installs provider P2, and P2 is flushed
- **THEN** no "shut down MeterProvider" warning is logged, the meter is not a permanent no-op, and P2 exports the counter measurement

#### Scenario: Pre-existing module-level meter creates an instrument in the shutdown gap and upgrades on restart

- **WHEN** `meter = metrics.get_meter("app.pre")` is acquired before the first `setup_metrics()` (P1), `shutdown_metrics()` runs, `c_gap = meter.create_counter("c_gap")` is created during the shutdown gap, and `setup_metrics()` restarts with P2
- **THEN** `c_gap` is a `_ProxyCounter` that upgrades to P2 when P2 is installed, and `c_gap.add(...)` measurements are exported by P2
