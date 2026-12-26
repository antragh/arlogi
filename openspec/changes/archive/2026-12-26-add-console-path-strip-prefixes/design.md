# Design

## Context

`arlogi` currently exposes `path_position` (`"right"`, `"above"`, `"below"`) and `path_style` (`"relative"`, `"filename"`) across `LoggingConfig`, `LoggingConfigBuilder`, `LoggerFactory.setup()`, `setup_logging()`, `HandlerFactory.create_console()`, and `ColoredConsoleHandler`, along with `ARLOGI_*` environment overrides in `resolve_env_overrides()`. See `proposal.md` for motivation and scope.

## Goals / Non-Goals

**Goals:**
- Provide strictly literal, segment-boundary-safe, single-pass prefix stripping for relative console paths.
- Maintain full parity across `LoggingConfig`, `LoggingConfigBuilder`, `LoggerFactory.setup()`, `setup_logging()`, `HandlerFactory.create_console()`, and `ColoredConsoleHandler`.
- Enforce eager validation with `ValueError` (never `TypeError`) and defensive `tuple[str, ...]` snapshotting consistent with `INV-FACTORY-003`.

**Non-Goals:**
- No regex, glob, or wildcard prefix matching.
- No new `path_style` literal (`PathStyle` stays `Literal["relative", "filename"]`).
- No modification to JSON/Syslog formatters or `arlogi.otel`.

## Decisions

1. **Normalization rule (`validate_path_strip_prefixes` in `src/arlogi/config.py`)**
   - Accept `None` -> `()` or `Sequence[str]` (explicitly excluding `str` and `bytes`). Reject non-sequences (`bool`, `int`, `dict`, `set`, etc.) with `ValueError`.
   - For each element: require `isinstance(item, str)`, non-empty after `.strip()`, no `"\x00"`, and non-empty after replacing `\` with `/` and stripping trailing `/`. Normalize via `item.replace("\\", "/").rstrip("/") + "/"` (slash-only strings like `"/"` or `"///"` become `""` after `.rstrip("/")` and are rejected with `ValueError`).
   - Rationale: Appending a single `/` guarantees segment-boundary matching (`"src/app/"` does not match `"src/app_v2/main.py"`). Returning a `tuple[str, ...]` prevents caller mutation (`INV-FACTORY-003`) and keeps `LoggingConfig` hashable.
   - Alternative considered: Regex or `fnmatch` patterns. Rejected due to ReDoS/complexity risk, escaping ambiguity with Windows paths, and explicit Tech Lead decision.

2. **Environment variable parsing (`ARLOGI_PATH_STRIP_PREFIXES`)**
   - In `src/arlogi/config.py`, add `_parse_env_path_strip_prefixes()` called from `resolve_env_overrides()` when `"path_strip_prefixes"` is not excluded.
   - Empty or whitespace-only raw values return `None` silently (treated as unset).
   - Split on `,`, trim whitespace around each segment, skip empty segments. If the resulting list is empty (e.g., `","` or `",  ,"`), emit a `UserWarning` naming `ARLOGI_PATH_STRIP_PREFIXES` and return `None` (falling back to `()`).
   - Validate the non-empty list through `validate_path_strip_prefixes()`; on `ValueError`, emit a `UserWarning` naming `ARLOGI_PATH_STRIP_PREFIXES` and return `None` (falling back to `()`).
   - Pass `skip_file_prefixes=(_ARLOGI_PACKAGE_PREFIX,)` to `warnings.warn()` so warnings point to the user call site and match existing `ARLOGI_*` warning behavior.
   - **Error-recovery stance:** Fail-open with `UserWarning` for env vars (operator misconfiguration must not crash startup); fail-fast with `ValueError` for direct Python API calls (`LoggingConfig`, `ColoredConsoleHandler`, `setup_logging(path_strip_prefixes=...)`).

3. **Public API wiring and `config=` conflict detection**
   - `LoggingConfig.path_strip_prefixes: tuple[str, ...] = ()` validated and normalized in `__post_init__` via `object.__setattr__(self, "path_strip_prefixes", validate_path_strip_prefixes(self.path_strip_prefixes))`.
   - `LoggingConfigBuilder.with_console_format(..., path_strip_prefixes: Sequence[str] | None = None)` eagerly calls `validate_path_strip_prefixes(path_strip_prefixes)` and stores the returned immutable `tuple[str, ...]`. Invalid inputs raise `ValueError` at `with_console_format()` call time, and post-call mutation of caller-owned lists cannot affect the builder or the resulting `LoggingConfig`.
   - `LoggerFactory.setup(...)` and `setup_logging(...)` add keyword-only `path_strip_prefixes: Sequence[str] | None | _Unset = _UNSET` and include `"path_strip_prefixes": path_strip_prefixes` in `raw_params`. Passing `path_strip_prefixes=None` or `()` is treated as an explicit value (non-`_UNSET`): without `config=`, it suppresses `ARLOGI_PATH_STRIP_PREFIXES` and resolves to `()`; with `config=`, it raises `ValueError` naming `"path_strip_prefixes"`, preserving `test_setup_surface_parity_with_logging_config_fields()`.
   - `HandlerFactory.create_console(config)` forwards `path_strip_prefixes=config.path_strip_prefixes`.

4. **Handler resolution (`ColoredConsoleHandler._resolve_path`)**
   - `ColoredConsoleHandler.__init__()` adds keyword-only `path_strip_prefixes: Sequence[str] | None = None`, storing `self.path_strip_prefixes: tuple[str, ...] = validate_path_strip_prefixes(path_strip_prefixes)`.
   - In `_resolve_path(record)`:
     - If `self.path_style == "filename"`, return `Path(record.pathname).name` unchanged.
     - Compute `rel_path = os.path.relpath(record.pathname, self.project_root)` (falling back to `Path(record.pathname).name` on `ValueError`/`OSError`).
     - If `not self.path_strip_prefixes`, return `rel_path` immediately (byte-identical existing behavior).
     - Otherwise, normalize `normalized = rel_path.replace("\\", "/")`. Iterate over `self.path_strip_prefixes` once; on the first `prefix` where `normalized.startswith(prefix)`:
       - `stripped = normalized[len(prefix):]`
       - Return `stripped if stripped else Path(record.pathname).name`.
     - If no prefix matches, return `rel_path` unchanged, preserving native separators and byte-identical existing behavior for unmatched paths. (Note: prefix matching is case-sensitive on all platforms; comma characters cannot appear inside `ARLOGI_PATH_STRIP_PREFIXES` items because `,` is the delimiter.)

5. **Concurrency, Locking & Optional-Dependency Boundaries**
   - **Concurrency/locking:** `self.path_strip_prefixes` is an immutable `tuple[str, ...]` assigned once in `__init__`. `_resolve_path()` uses only local variables and performs zero shared mutable state writes, so concurrent logging is thread-safe without additional locks. Env var warnings in `resolve_env_overrides()` execute outside `LoggerFactory._init_lock`.
   - **Optional-dependency (`no-otel`) boundary:** All changes stay strictly inside core `src/arlogi/` using stdlib only (`collections.abc.Sequence`). Zero new dependencies and zero imports from `arlogi.otel` or `opentelemetry`.

## Risks / Trade-offs

- [Unmatched Windows paths with `\` separators] -> Only normalized for prefix comparison; returning the stripped normalized string when matched and original `rel_path` when unmatched keeps unmatched paths unchanged and matched paths consistent.
- [Overlapping prefixes in wrong order, e.g., `("src/", "src/app/")`] -> Documented clearly as first-match-wins, single-pass ordering so users place more specific prefixes first.
- [Stripping matches the entire relative path] -> Guarded by returning `Path(record.pathname).name` whenever stripping yields `""`.
- [Cyclomatic complexity `C901 <= 10`] -> Keep validation, env parsing, and prefix stripping in small, single-purpose helper functions.
