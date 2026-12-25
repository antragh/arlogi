# Design: Defensive Config Snapshots, In-Process Active-Path OTel Pruning, and Spec Parity

## Context

See `proposal.md` for motivation and compatibility summary. At the code level (verified on disk against `master` `5eb0700`):

- `LoggingConfig.__post_init__` (`src/arlogi/config.py:126-157`) validates the caller's live `module_levels` dict in place; `to_dict()` (`config.py:242-248`) re-exposes the same live reference; `LoggingConfigBuilder.with_module_levels()` (`src/arlogi/config_builder.py:58-74`) stores the caller dict by reference.
- `LoggerFactory._apply_configuration()` (`src/arlogi/factory.py:294-307`) order is `_initialize_trace_level()` -> `_clear_and_add_handlers()` (swap + close old root handlers, skipped in test mode) -> `_configure_root_logger()` -> `_configure_module_levels()` (re-parses levels via `config.resolve_module_level`, which raises `ValueError` for a post-construction-invalid value) -> `_initialized = True`.
- `prune_archives()` (`src/arlogi/_rotation.py:41-72`) excludes exactly one resolved `active_path`; `_RotatingJsonlWriter._prune()` (`src/arlogi/otel/_files.py:137-139`) passes only its own `self._active_path` with `keep = retention_count - 1`, so at `retention_count=1` a second co-located writer deletes the first writer's live file. `JSONFileHandler` (`src/arlogi/handlers.py:613-617`) also calls `prune_archives()` with a single `active_path` and is unaffected by this change (shared static `baseFilename`, one active file per handler).
- `JSONFormatter._merge_extra_fields()` (`src/arlogi/handlers.py:322-344`) skips `key.startswith("_")` at line 329; the only internal consumer is `_arlogi_attribution` (`factory.py:114` -> `handlers.py:247`), but the skip is intentionally blanket (archived design `2026-11-24-harden-core-and-rotation/design.md:63`).
- `src/arlogi/otel/bootstrap.py` implements the private `opentelemetry` slot reset in `_clear_global_tracer_provider()` (105-121), `_reset_proxy_meters_locked()` (124-135), and `_clear_global_meter_provider()` (137-160); `tests/conftest.py:40-63` re-implements the same surgery inline.
- `LoggerFactory.setup()` (`factory.py:208-269`), `setup_logging()` (`factory.py:547-607`), the `raw_params` literal, and the hand-written list in `tests/test_core.py:122-141` enumerate the same 15 knobs four-plus times with no structural guard.

## Goals / Non-Goals

**Goals:**

- Snapshot caller-owned mutable `LoggingConfig` inputs at the validation boundary and copy on read (`to_dict()`), copy in the builder, and pre-resolve `module_levels` before the atomic handler swap.
- Exclude every live in-process writer's active file from OTel retention pruning via a lock-protected refcounted registry, with zero leaked entries after `close()` or I/O failure, and fence multi-process sharing behind distinct `file_prefix` values in spec and docs.
- Close the spec/contract gaps for underscore-key exclusion (DA-006) and `ARLOGI_*` trust boundary (DA-009) without any behavior change.
- Consolidate the OTel global-slot reset into one auditable internal seam consumed by `tests/conftest.py`, and pin the setup surface with a derived structural parity test.

**Non-Goals:**

- No public API changes, no new exports, no annotated-type changes (`module_levels` stays `dict[str, str | int] | None`).
- No cross-process file locking or `flock`-style coordination.
- No change to `is_test_mode()`, `JSONFormatter` filtering behavior, `docs/DEVELOPER_GUIDE.md`, `docs/C4-Documentation/*`, `README.md`, `openspec/config.yaml`, or `.github/workflows/`.

## Decisions

### 1. Snapshot in `LoggingConfig.__post_init__`, Copy on Read, Copy in the Builder (DA-001)

- In `__post_init__`, after the existing validation loop over `module_levels`, apply `object.__setattr__(self, "module_levels", dict(self.module_levels))` when `self.module_levels is not None` (snapshot even an empty dict so the frozen instance never aliases a caller dict), and `object.__setattr__(self, "syslog_address", tuple(self.syslog_address))` when `isinstance(self.syslog_address, list)`. `object.__setattr__` is required because the dataclass is `frozen=True`.
- In `to_dict()`, build the field dict as today, then replace `data["module_levels"]` with `dict(...)` when not `None`. Returning a plain mutable `dict` copy (not `MappingProxyType`) keeps the return type `dict[str, Any]` fully backward-compatible for consumers that mutate their own copy.
- In `LoggingConfigBuilder.with_module_levels()`, store `dict(levels)`.
- `from_kwargs()` funnels through `__post_init__`, so it inherits the snapshot automatically. `dataclasses.replace()` re-runs `__post_init__`, so it also re-snapshots.

*Alternative considered:* `MappingProxyType` for `module_levels`. Rejected: it changes the runtime type of a public field (breaks `dict` consumers such as `to_dict()` round-trips and JSON serialization) and would violate the zero-breaking-change constraint.

### 2. Pre-Swap Module-Level Resolution in `_apply_configuration` (DA-001, defense-in-depth)

Restructure `LoggerFactory._apply_configuration()` to:

1. `_initialize_trace_level()`.
2. `resolved_levels = cls._resolve_module_levels(config)` - a new classmethod that returns `{name: config.resolve_module_level(name, m_level) for name, m_level in (config.module_levels or {}).items()}`; any `ValueError` propagates here, before any handler is touched.
3. `_clear_and_add_handlers(config)` (unchanged, test-mode skip preserved).
4. `_configure_root_logger(config)`.
5. `cls._apply_resolved_module_levels(resolved_levels)` - sets each logger level and `propagate = True` from the already-resolved integer map (no re-parsing).
6. `_initialized = True`.

The existing `_configure_module_levels(config)` is replaced by the two helpers above (it is private with no external callers; `INV-FACTORY-002`'s create-before-detach guarantee then covers the entire configuration path, closing the post-swap re-parse gap). Cyclomatic complexity of each helper stays well under `C901 <= 10`.

*Alternative considered:* catching `ValueError` in `_configure_module_levels` and rolling back handlers. Rejected: rollback of a partially applied configuration is strictly more complex and less honest than validating everything before the irreversible swap (fail-fast before side effects, matching the contract `fail_mode: fail-fast on invalid configuration, rollback active handlers`).

### 3. `prune_archives()` Gains an `active_paths` Collection (DA-002)

- New signature: `prune_archives(directory, pattern, keep, active_path=None, active_paths=None)` where `active_paths: Iterable[str | os.PathLike[str]] | None`. Existing keyword usage (`JSONFileHandler`, tests) is unchanged.
- Build `active_reals: set[str]` from `os.path.realpath()` of `active_path` (when not `None`) plus every entry of `active_paths` (each individually wrapped so an `OSError` on one path only skips that exclusion, consistent with the helper's non-fatal contract); `_entry_sort_key` skips entries whose `os.path.realpath(entry.path)` is in the set (unchanged behavior when the set is empty or `None`-derived).

### 4. Module-Level Active-Path Registry in `otel/_files.py` (DA-002)

- Module state: `_ACTIVE_PATH_LOCK = threading.Lock()` and `_ACTIVE_PATHS: dict[str, int]` mapping resolved path -> refcount (a dict, not a set, so two claims on the same path cannot be double-released into thin air, and release is O(1)).
- Module functions `_register_active_path(path)` / `_unregister_active_path(path)` (decrement, pop at zero, ignore unknown) / `_active_paths_snapshot() -> frozenset[str]`, all under `_ACTIVE_PATH_LOCK`.
- Per-writer bookkeeping field `self._registered_path: Path | None`, maintained only while holding `self._lock`:
  - `_open_new_file()`: the rotation transition now closes the old stream via `_close_stream_locked()` (which releases `self._registered_path`, turning the old file back into an ordinary archive candidate), then after the exclusive-create succeeds and `self._active_path = target.resolve()` is set, registers the new path and records `self._registered_path`. If the create loop raises (`OSError` for suffix exhaustion or `fdopen` failure after `os.close(fd)`), no new registration exists and the old one was already released, so nothing leaks; `write_line()`'s `except OSError` path additionally calls `_close_stream_locked()`, which is idempotent when nothing is registered.
  - `_close_stream_locked()`: releases `self._registered_path` (best-effort, never raises) before clearing `_stream`. This is the single release seam, so the I/O-failure path, the rotation transition, and `close()` all release through it.
  - `close()`: unchanged order (`_closed = True`, `_active_path = None`, `_close_stream_locked()`), which releases registration via the same seam.
- `_prune()` passes `active_paths=_active_paths_snapshot()` alongside the existing `active_path=self._active_path`. The calling writer's own path is in the snapshot (registered just before `_prune()`), so exclusion is correct at `retention_count=1` (`keep=0`): the directory holds exactly the two live active files, both are excluded, nothing is deleted.
- Registry entries are keyed by `Path.resolve()` strings matching the `os.path.realpath()` comparison in `_rotation.py`.

*Alternative considered:* skipping deletion candidates whose `st_mtime_ns` is newer than the new file's creation time (audit option A). Rejected: mtime heuristics misclassify fresh legitimate archives (immediate post-rotation writes) and would under-prune; the registry is exact for the in-process case, and the remaining cross-process hole is explicitly fenced by distinct `file_prefix` instead of pretending to solve it.

### 5. `_reset_global_provider_slots()` Seam in `otel/bootstrap.py` (DA-012)

- Add `def _reset_global_provider_slots() -> None:` that best-effort shuts down any provider still occupying the global slots (`trace._TRACER_PROVIDER`, `metrics._internal._METER_PROVIDER`, each `hasattr-guarded` and wrapped so a missing upstream attribute is tolerated exactly like the existing helpers), then calls `_clear_global_tracer_provider()` and `_clear_global_meter_provider()`.
- The seam is used by `tests/conftest.py`'s `reset_otel_globals` fixture after `set_trace_modules(None)` / `shutdown_tracing()` / `shutdown_metrics()`, replacing the duplicated slot surgery (fixture keeps the `logging.setLogRecordFactory(orig_factory)` restore).
- `shutdown_tracing()` / `shutdown_metrics()` keep calling their single-slot helpers (not the combined seam): calling the combined reset from `shutdown_tracing()` would also clear a still-live or foreign global `MeterProvider` slot, violating `INV-OTEL-001` (never hijack or tear down a foreign global provider). This is an intentional narrowing of the audit's "used by both the shutdown helpers and the fixture" suggestion; the duplication that mattered (fixture vs bootstrap) is eliminated and all private-API knowledge moves into `bootstrap.py`.

### 6. Underscore-Key Reservation and Trust Note: Spec/Contract Text Only (DA-006, DA-009)

- Amend the live spec text (via this change's delta) and `openspec/contracts/JSONFileHandler.yaml` `INV-JSON-001` statement to state the `_`-prefix reservation explicitly; `handlers.py:329` is not touched (the skip was deliberately designed, per the archived design).
- Pin the exclusion with a new Hypothesis test in `tests/property/test_formatters_hypothesis.py` marked `@pytest.mark.invariant("INV-JSON-001")`: arbitrary `_`-prefixed attribute keys (including `_arlogi_attribution`) set on a `LogRecord` never appear at the top level or inside the nested `"extra"` object of `JSONFormatter` or `SyslogJSONFormatter` output.
- DA-009 becomes its own ADDED requirement ("ARLOGI_* trust model as operator configuration") in the `logging-configuration` delta - a normative trust statement with one testable fresh-process scenario - instead of bloating the already-large `ARLOGI_*` precedence requirement body (the validator explicitly asks for single-behavior requirements), and it avoids `openspec/config.yaml`/ADR churn for a documentation-hardening note.

### 7. Structural Parity Test for the Setup Surface (DA-011)

In `tests/test_core.py`, add one test that derives the expectation from the sources of truth:

- `{f.name for f in dataclasses.fields(LoggingConfig)}` must equal `{p for p in inspect.signature(LoggerFactory.setup).parameters if p != "config"}` and the same for `setup_logging`.
- Raw-params coverage: for every `LoggingConfig` field, `setup_logging(config=cfg, **{name: getattr(cfg, name)})` must raise `ValueError` - a knob omitted from `raw_params` would silently pass the conflict check and fail this test. The existing parametrized `tests/test_core.py:122-141` list stays (it pins the per-key spec scenario); the new test is the staleness-proof superset guard.
- No production code change in `factory.py` for DA-011 (signatures stay explicit and typed; only the test derives parity), keeping the public API literally untouched.

### 8. Concurrency, Locking, Error Recovery, and Optional-Dependency Boundaries

- **Concurrency:** the registry lock is module-level in `arlogi.otel._files` and is only ever acquired while holding (or outside) a writer's own `self._lock`; the lock ordering is strictly `_lock -> _ACTIVE_PATH_LOCK` (never the reverse: `_active_paths_snapshot()` is called inside `_prune()` while holding `self._lock`, and register/release run under the same writer lock), so no deadlock cycle is possible and pruning remains correct under concurrent writers. Config snapshotting is single-threaded at construction; `to_dict()` returns a fresh dict per call.
- **Error recovery:** config validation stays fail-fast `ValueError`, now guaranteed to fire before the irreversible handler swap; registry and pruning stay fail-open non-fatal (registry release never raises; `prune_archives` keeps swallowing per-entry `OSError`s); the OTel reset seam keeps the existing warn-and-skip posture for renamed upstream internals.
- **`no-otel` boundary:** all DA-002 code lives in `src/arlogi/otel/_files.py` (already OTel-side); `_rotation.py` changes are stdlib-only (`os`, `collections.abc` typing import at most). Core `config.py` / `factory.py` / `handlers.py` still never import `opentelemetry`; both CI matrix legs (`[otel]` and `no-otel`) must pass.
- **Contract governance:** `INV-FACTORY-003` statement extended to cover config-input snapshotting; `apply_config` gains a guarantee bullet naming the pre-swap resolution (`enforces` still `INV-FACTORY-001/002`); `INV-JSON-001` statement extended with the underscore reservation; `OtelBootstrap.yaml` `concurrency.cleanup` names `_reset_global_provider_slots()`. All invariant IDs and their bidirectional test markers stay unchanged, so `scripts/check_contracts.py` stays green.

## External Assumptions

Not applicable - `arlogi` does not adopt `external-assumptions.yaml` or `ApiContractChecker`; upstream assumptions introduced or leaned on here (`opentelemetry` private global slots already warn-and-skip guarded in `bootstrap.py`, `os.path.realpath` equivalence for active-file identity, Python `dataclasses` frozen-instance `object.__setattr__` rewrite) are locked by existing or extended `openspec/contracts/*.yaml` invariants and regression tests, not by an external assumptions file.

## Red-Zone Threat Model

- **Assets touched:** the durable JSONL telemetry trail (span/metric files), the atomic root-handler swap (log continuity), validated configuration integrity (level routing, destination paths), and process-global OTel provider slots.
- **Trust boundaries crossed:** caller-owned mutable dicts crossing into frozen `LoggingConfig` (DA-001); co-located writers sharing one filesystem directory (DA-002, in-process registry vs cross-process fence); record `extra` dicts entering `JSONFormatter` (DA-006, reservation documented not widened); operator `ARLOGI_*` env plane vs `sys.modules` test-detection plane (DA-009, documented asymmetry).
- **Top 2 abuse cases:** (1) a long-lived caller-owned settings dict mutated after config construction injects an invalid level that aborts `_apply_configuration` after root handlers are destroyed, leaving half-applied logging and silent env-based re-init - mitigated by the construction snapshot plus pre-swap resolution, pinned by new `INV-FACTORY-002/003` regression tests. (2) a second co-located writer (or a misconfigured second process) silently unlinks a live writer's active telemetry file, splitting the audit trail with no error signal - mitigated by the in-process active-path registry (retention never deletes a registered path) and the distinct-`file_prefix` multi-process fence documented in spec and docs.

## Adversarial Checklist

| Axis | Answer |
| --- | --- |
| Fail-Closed | Config validation stays fail-fast and moves strictly earlier (snapshot at construction, pre-swap resolution before any handler is detached), so invalid module levels can never half-apply; `prune_archives` treats an unresolvable active path as "skip that exclusion" but never deletes an entry it cannot stat; the registry release path is idempotent and ignores unknown paths so a double-release cannot corrupt retention. |
| Trust / Secret / Auth Boundary | No new secrets or credential surfaces; DA-009 only documents that `ARLOGI_*` is trusted operator config with `base_dir` containment intact, keeping the spoof-resistant `sys.modules`-only `is_test_mode()` asymmetry explicit; DA-006 documents the `_`-prefix reservation without widening or narrowing `handlers.py:329`, so internal `_arlogi_attribution` stays hidden. |
| Concurrency / Cleanup / Idempotency | Single documented lock order (`writer._lock` -> `_ACTIVE_PATH_LOCK`); registration and release run only under the owning writer's lock, refcounts make same-path claims safe; `_close_stream_locked()` is the one release seam covering rotation, `close()`, and OSError paths, with tests asserting zero leaked registry entries; `reset_otel_globals` becomes a consumer of one idempotent bootstrap seam instead of a second private-API copy; `./check` and the OTel matrix still gate `INV-FACTORY-001/002`, `INV-OTEL-004`. |
| Real Seam Verification | New tests exercise the real public seams only: `LoggingConfig`/builder construction, `setup_logging(config=cfg)` with mutated caller dicts (plus a non-test subprocess for the pre-swap handler-survival proof), real `_RotatingJsonlWriter` pairs in a temp directory at `retention_count=1` (both files survive, every line exactly once), real `JSONFormatter`/`SyslogJSONFormatter` output via Hypothesis, and derived `inspect.signature` / `dataclasses.fields` parity against real `setup()`/`setup_logging()` signatures; no behavior is pinned through mocks except the deliberate `resolve_module_level` failure injection. |
| ADR Trigger | `Not required` - evaluated all 4 ADR trigger questions: (1) no public API, dependency, or external contract boundary changes (only an optional keyword added to the internal `prune_archives` helper and a private module registry); (2) no implemented architectural decision is overturned - the multi-process fence documents the existing no-coordination stance rather than replacing a chosen coordination mechanism, and the single-slot shutdown helpers keep their `INV-OTEL-001` isolation; (3) wheel/sdist consumers see identical behavior absent the two fixed defects (easy to reverse); (4) no existing ADR under `docs/adr/` is superseded (none reference config snapshotting or retention pruning). |

## Risks / Trade-offs

- **Registry is per-module-import** (e.g., two copies of `arlogi` in one interpreter, or a test process that forks after writes) - accepted: the registry closes the realistic same-process gunicorn-thread/asyncio and multi-writer-API cases; forked or multi-process deployments use the distinct-`file_prefix` fence, now normative in the spec.
- **Post-fix, mutating a caller dict no longer leaks into an already-built config** - applications relying on that aliasing were relying on the audited defect; the change is silent but strictly narrows an undocumented capability, matching the frozen-dataclass contract the spec already states.
- **Rotation transition now releases + re-registers instead of keeping the old path registered** - slightly more registry churn per rotation; accepted for exact retention semantics (a rotated file must be prunable again, otherwise archives would leak forever).
- **`to_dict()` copy of `module_levels`** - one small dict copy per call; `to_dict()` is not on a hot path (diagnostics/tests), so cost is irrelevant.
