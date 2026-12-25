# Proposal: Harden Config Immutability, Shared-Dir OTel Pruning, and Spec Parity (Deep-Audit Wave 1)

## Why

The deep audit (`docs/_audit_/2612251020-deep-audit.md`) confirmed two medium runtime bugs and several low-cost governance gaps that all sit on data-integrity or validation-boundary edges:

1. **DA-001 - Post-validation mutation of `module_levels` bypasses validation and can abort `_apply_configuration` after the atomic handler swap.** `LoggingConfig.__post_init__` validates the caller's live `module_levels` dict in place without copying, `LoggingConfigBuilder.with_module_levels()` stores the caller dict by reference, and `to_dict()` re-exposes the same live reference. A caller that keeps mutating its settings dict can inject an invalid level after validation; `LoggerFactory._apply_configuration()` currently parses module levels only *after* `_clear_and_add_handlers()` has destroyed the previously working root handlers, so the failure leaves half-applied state with `_initialized` left `False`.
2. **DA-002 - Retention pruning deletes another live writer's active file in a shared directory.** `_RotatingJsonlWriter._prune()` passes only its own active path to `prune_archives()`, whose exclusion matches exactly one realpath. A second in-process writer sharing `directory` + `prefix` with `retention_count=1` immediately unlinks the first writer's still-open active file (violating the "Two writers starting in the same second write to distinct files" spec scenario); the victim keeps appending to the unlinked inode and keeps reporting `SUCCESS`, so telemetry vanishes silently. The same exposure exists across OS processes, which no in-process registry can fence and which must be documented as a deployment boundary.
3. **DA-006 / DA-009 - Spec-to-code gaps:** `JSONFormatter._merge_extra_fields()` silently drops every record attribute whose key starts with `_` (reserving them for internals such as `_arlogi_attribution`), but neither the live spec nor the `JSONFileHandler` contract states the reservation; the logging-configuration spec never states that `ARLOGI_*` variables are trusted operator configuration (in deliberate contrast to the spoof-resistant `sys.modules`-only `is_test_mode()`).
4. **DA-011 / DA-012 - Duplicated-logic maintenance hazards:** the 15 setup configuration knobs are enumerated four times in `src/arlogi/factory.py` plus a hand-maintained list in `tests/test_core.py` with no structural parity guard (an omitted `raw_params` entry silently drops a caller value and defeats the `config=` conflict check), and the private `opentelemetry` global-slot reset surgery is duplicated between `src/arlogi/otel/bootstrap.py` and `tests/conftest.py`'s `reset_otel_globals` fixture (an upstream attribute rename silently degrades both at once, defeating the canary).

## What Changes

- **`src/arlogi/config.py`:** after validating `module_levels` in `LoggingConfig.__post_init__()`, snapshot it via `object.__setattr__(self, "module_levels", dict(self.module_levels))` when not `None` (runtime type stays `dict`), and normalize a mutable `list` `syslog_address` to `tuple`; make `to_dict()` return a shallow copy of `module_levels` (when not `None`) so mutating the returned dict cannot mutate the config.
- **`src/arlogi/config_builder.py`:** `LoggingConfigBuilder.with_module_levels()` stores `dict(levels)` instead of aliasing the caller's dict.
- **`src/arlogi/factory.py`:** `LoggerFactory._apply_configuration()` pre-resolves all `config.module_levels` entries to integers *before* calling `cls._clear_and_add_handlers(config)` (defense-in-depth: no invalid module level can fail after the atomic handler swap), then applies the pre-resolved values.
- **`src/arlogi/_rotation.py`:** extend `prune_archives()` backward-compatibly with an optional `active_paths: Iterable[str | os.PathLike[str]] | None = None` collection (alongside the existing `active_path`) whose resolved paths are all excluded from deletion.
- **`src/arlogi/otel/_files.py`:** maintain a module-level lock-protected registry of currently active `_RotatingJsonlWriter` resolved paths (refcount register/release on the `_open_new_file()` transition, `_close_stream_locked()` / error paths, and `close()`, with zero leaked entries) and pass the active snapshot to `prune_archives()` so a second in-process writer sharing `directory` + `prefix` never unlinks another live writer's active file, even at `retention_count=1`.
- **`src/arlogi/otel/bootstrap.py` (DA-012):** extract a single internal `_reset_global_provider_slots()` seam reusing `_clear_global_tracer_provider()` and `_clear_global_meter_provider()`; `tests/conftest.py`'s `reset_otel_globals` fixture calls it instead of duplicating private `opentelemetry` slot-surgery code.
- **Spec amendments (no runtime behavior change):** document the underscore-key reservation in `json-handlers-and-rotation` and the `JSONFileHandler` contract (DA-006); add the `ARLOGI_*` trust-boundary note to `logging-configuration` (DA-009); document the in-process multi-writer active-file exclusion guarantee and the multi-process distinct-`file_prefix` fence in `otel-file-exporters`, `docs/API_REFERENCE.md`, and `docs/USER_GUIDE.md` (DA-002); state the config-input snapshotting and pre-swap module-level resolution guarantees (DA-001).
- **Contracts:** extend the `INV-FACTORY-003` statement (`LoggerFactory.yaml`) to cover config-input snapshotting, note the pre-swap resolution guarantee on `apply_config`, record the underscore reservation in `JSONFileHandler.yaml` (`INV-JSON-001`), and name the `_reset_global_provider_slots()` seam in `OtelBootstrap.yaml`.
- **Tests:** post-construction-mutation and pre-swap-failure regression tests (linked to `INV-FACTORY-002` / `INV-FACTORY-003`); two-writer `retention_count=1` shared-directory regression test; Hypothesis test pinning underscore-key exclusion (`INV-JSON-001`); structural parity test deriving `LoggerFactory.setup()` / `setup_logging()` / `LoggingConfig` field sync from `inspect`/`dataclasses` and proving `raw_params` cannot silently drop a field (DA-011).

### Non-Goals / Out-of-Scope Boundaries

- **Zero breaking changes** to `arlogi`'s public API, exports, or default runtime behavior; `LoggingConfig.module_levels` keeps the annotated and runtime type `dict[str, str | int] | None`, and `prune_archives()` keeps its existing positional/keyword signature with only an optional trailing parameter added.
- **No `JSONFormatter` behavior change:** underscore-prefixed `extra` keys remain excluded from JSON output (DA-006 is spec/contract alignment plus a pinning test only).
- **No cross-process coordination:** the active-path registry is in-process only; separate OS processes sharing `file_dir` are fenced by a documented requirement to use distinct `file_prefix` values (for example including the worker PID), not by file locking.
- **No changes to `is_test_mode()` semantics**, to `docs/DEVELOPER_GUIDE.md` Trusted Publishing text, `docs/C4-Documentation/*`, `README.md` `--no-sync` commands, `openspec/config.yaml`, oversized requirement bodies, or `.github/workflows/` (audit items DA-003/DA-004/DA-005/DA-007/DA-008/DA-010 belong to Wave 2 / backlog).
- **No new runtime, dev, or optional dependencies** (stdlib `threading`/`os` only), and zero new imports of `opentelemetry` in core modules.

## Capabilities

### New Capabilities

<!-- None: all changes extend existing capabilities -->

### Modified Capabilities

- `logging-configuration`: defensive snapshot of caller-owned mutable configuration inputs (`module_levels`, `list` `syslog_address`, `to_dict()` copy, builder copy, pre-swap module-level resolution) and the `ARLOGI_*` trusted-operator trust-boundary note.
- `otel-file-exporters`: retention pruning excludes all in-process active writer paths resolved via a shared registry, and shared-`file_dir` multi-process deployments are fenced behind distinct `file_prefix` values.
- `json-handlers-and-rotation`: record attributes whose keys start with `_` are reserved for internal attributes (such as `_arlogi_attribution`) and are excluded from JSON output.

## Impact

- **Public API & Backward Compatibility:** zero breaking changes. `setup_logging()` / `LoggerFactory.setup()` signatures are untouched; `LoggingConfig` remains a frozen dataclass with identical field types; the previously undocumented-but-harmless ability to mutate config internals through a shared dict is closed, which is the defect being fixed. Code that only reads config fields sees identical values.
- **Behavioral Compatibility:** identical default runtime behavior; the only observable differences are (a) post-construction mutation of a caller's `module_levels` dict or `to_dict()` output no longer leaks into an already-built `LoggingConfig` or applied setup, and (b) two in-process `_RotatingJsonlWriter` instances sharing `directory` + `prefix` now both survive retention pruning as the spec already promises.
- **Governance:** `INV-FACTORY-003` and `INV-JSON-001` statements are extended (same IDs, `scripts/check_contracts.py` bidirectional links preserved); new regression and parity tests carry the existing `INV-FACTORY-002` / `INV-FACTORY-003` / `INV-JSON-001` markers.
- **Affected code:** `src/arlogi/config.py`, `src/arlogi/config_builder.py`, `src/arlogi/factory.py`, `src/arlogi/_rotation.py`, `src/arlogi/otel/_files.py`, `src/arlogi/otel/bootstrap.py`, `tests/conftest.py`, `tests/test_core.py`, `tests/test_otel_exporter.py`, `tests/property/test_formatters_hypothesis.py`, `openspec/contracts/*.yaml`, `docs/API_REFERENCE.md`, `docs/USER_GUIDE.md`.
