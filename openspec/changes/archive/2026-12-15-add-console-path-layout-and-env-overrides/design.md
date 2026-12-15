# Design: Configurable Console Path Layout and `ARLOGI_*` Environment Overrides

## Context

See `proposal.md` for motivation and compatibility summary. At the code level:

- `ColoredConsoleHandler.render()` (`src/arlogi/handlers.py:151-194`) computes a project-relative path and delegates to Rich's `LogRender` (`rich._log_render.LogRender.__call__`), which always appends `path:line_no` as the trailing right-hand column of `Table.grid(padding=(0, 1))` whenever `self._log_render.show_path` is `True` and `path` is truthy. That right-hand column reserves width equal to the longest path and narrows the `ratio=1` message column.
- `RichHandler.__init__()` constructs `self._log_render = LogRender(..., show_path=show_path, ...)`. Mutating `self._log_render.show_path` per record in `render()` would introduce a data race when multiple threads log concurrently through the same handler.
- `src/arlogi/config.py` already establishes literal type aliases and eager `validate_*()` helpers (`SyslogFormat`, `RotateSchedule`) called from `LoggingConfig.__post_init__`.
- `LoggerFactory.setup()` and `setup_logging()` (`src/arlogi/factory.py:205-272`, `533-586`) already use the `_Unset` / `_UNSET` sentinel pattern to distinguish omitted arguments from explicitly supplied default-equal arguments, and to reject combining `config=` with explicit keyword overrides.
- `is_test_mode()` (`src/arlogi/config.py:258-269`) inspects `"pytest" in sys.modules or "unittest" in sys.modules` exclusively and intentionally ignores `PYTEST_CURRENT_TEST` and other environment variables per `openspec/specs/logging-configuration/spec.md`.

## Goals / Non-Goals

**Goals:**

- Expose `path_position: Literal["right", "above", "below"] = "right"` and `path_style: Literal["relative", "filename"] = "relative"` consistently across `LoggingConfig`, `LoggingConfigBuilder.with_console_format()`, `HandlerFactory.create_console()`, `ColoredConsoleHandler`, `LoggerFactory.setup()`, and `setup_logging()`.
- Eliminate message-column squeezing in `"above"` / `"below"` layouts via `rich.console.Group` while keeping `ColoredConsoleHandler._log_render` immutable after construction and preserving `show_time`, `show_level`, multi-line alignment, and rich tracebacks.
- Support dynamic `ARLOGI_*` environment variable overrides (`ARLOGI_LEVEL`, `ARLOGI_SHOW_TIME`, `ARLOGI_SHOW_LEVEL`, `ARLOGI_SHOW_PATH`, `ARLOGI_PATH_POSITION`, `ARLOGI_PATH_STYLE`) with strict precedence `explicit argument > ARLOGI_* env var > built-in default`, including `get_logger()` auto-initialization via `get_default_level()`.
- Keep cyclomatic complexity (`C901 <= 10`) within `.ruff.toml` bounds across all new and modified functions.

**Non-Goals:**

- Auto-loading `.env` files or adding `python-dotenv` (consumers load `.env` into `os.environ` externally).
- Adding environment overrides for file paths, base directories, rotation schedules, syslog settings, or `module_levels`.
- Changing `is_test_mode()` or allowing `ARLOGI_*` to mutate pre-built `LoggingConfig` / `LoggingConfigBuilder` instances or `setup_logging(config=...)` / `LoggerFactory.apply_config(config)` calls.
- Modifying `arlogi.otel` or adding runtime dependencies.

## Decisions

### 1. Console Path Layout Literals and Shared Eager Validators (`src/arlogi/config.py`)

Follow the exact `SyslogFormat` / `RotateSchedule` pattern in `src/arlogi/config.py`:

- Define:
  - `PathPosition = Literal["right", "above", "below"]`
  - `VALID_PATH_POSITIONS: frozenset[str] = frozenset({"right", "above", "below"})`
  - `PathStyle = Literal["relative", "filename"]`
  - `VALID_PATH_STYLES: frozenset[str] = frozenset({"relative", "filename"})`
- Add `validate_path_position(value: Any) -> PathPosition` and `validate_path_style(value: Any) -> PathStyle`, requiring exact lowercase `str` membership in the corresponding `frozenset` and raising `ValueError` (never `TypeError` for unhashable types) with clear valid values.
- Add `path_position: PathPosition = "right"` and `path_style: PathStyle = "relative"` to `LoggingConfig` after `show_path` and validate both eagerly in `LoggingConfig.__post_init__` (even when `show_path=False` or `json_file_only=True`). Because `LoggingConfig.to_dict()` and `LoggingConfig.from_kwargs()` introspect `dataclasses.fields(cls)`, both methods support the new fields automatically.

*Alternative considered:* Normalizing uppercase values (e.g., `"ABOVE"`) inside `LoggingConfig`. Rejected for consistency with `syslog_format` and `rotate_schedule`, which require exact lowercase literals in Python APIs while env-var parsing handles case-insensitive user strings.

### 2. Thread-Safe Full-Width Rendering with `rich.console.Group` (`src/arlogi/handlers.py`)

Extend `ColoredConsoleHandler.__init__`:

- Add keyword-only parameters `*, path_position: PathPosition = "right", path_style: PathStyle = "relative"` (placed after `*args` or before `**kwargs` as keyword-only parameters so positional callers are unaffected).
- Validate both eagerly via `validate_path_position(path_position)` and `validate_path_style(path_style)` before calling `super().__init__()`.
- Store `self.show_path = show_path`, `self.path_position = validated_position`, and `self.path_style = validated_style`.
- Pass `show_path=(show_path and self.path_position == "right")` to `super().__init__()`. Because `RichHandler.__init__` builds `self._log_render = LogRender(..., show_path=show_path, ...)`, `_log_render.show_path` is fixed at construction time and never mutated per record.

Extract `_resolve_path(self, record: logging.LogRecord) -> str`:

- When `self.path_style == "filename"`, return `Path(record.pathname).name`.
- When `self.path_style == "relative"`, compute `os.path.relpath(record.pathname, self.project_root)`, falling back to `Path(record.pathname).name` on `(ValueError, OSError)`.

Update `ColoredConsoleHandler.render()`:

- Resolve `path = self._resolve_path(record) if self.show_path else None`.
- Invoke `log_renderable = self._log_render(...)` passing `path=path if self.path_position == "right" else None` (with `line_no=record.lineno`, `link_path=None`).
- When `self.show_path` is `True` and `self.path_position in ("above", "below")` and `path`:
  - Format `label = f"{path}:{record.lineno}" if record.lineno else path`.
  - Construct `path_text = Text(label, style="log.path")`. Using `rich.text.Text(label, ...)` directly (never `Text.from_markup`) guarantees Rich markup characters in directory/file names (e.g., `svc[v2]/worker.py`) are rendered literally.
  - Return `Group(path_text, log_renderable)` when `self.path_position == "above"`, or `Group(log_renderable, path_text)` when `self.path_position == "below"`.
- Otherwise (when `path_position == "right"` or `show_path=False`), return `log_renderable` directly.

Because `LogRender` constructs a `Table.grid(padding=(0, 1))` without a path column whenever `self._log_render.show_path` is `False`, the `ratio=1` message column expands across all remaining terminal width, while `show_time`, `show_level`, multi-line message alignment, and `[message_renderable, traceback]` grouping continue to work natively inside `LogRender`.

*Alternative considered:* Modifying `self._log_render.show_path` dynamically inside `render()` or building a custom `Table` duplicating `LogRender`. Rejected: mutating `_log_render.show_path` is not thread-safe, and reimplementing `LogRender` would duplicate Rich's `omit_repeated_times` and column alignment logic.

### 3. Builder, HandlerFactory, and Public Entrypoint Propagation

- **`LoggingConfigBuilder`** (`src/arlogi/config_builder.py`): Track `self._path_position: PathPosition = "right"` and `self._path_style: PathStyle = "relative"` in `__init__`; add trailing optional `path_position: PathPosition = "right"` and `path_style: PathStyle = "relative"` to `with_console_format()`; pass both in `build()`. Default `LoggingConfigBuilder().build() == LoggingConfig()` remains `True`.
- **`HandlerFactory.create_console(config)`** (`src/arlogi/handler_factory.py`): Pass `path_position=config.path_position` and `path_style=config.path_style` to `ColoredConsoleHandler`.
- **`LoggerFactory.setup()` and `setup_logging()`** (`src/arlogi/factory.py`): Add keyword-only `path_position: PathPosition | _Unset = _UNSET` and `path_style: PathStyle | _Unset = _UNSET` after `*` (alongside `json_file_base_dir` and `syslog_format`), and include both in `raw_params` so passing `config=` alongside either keyword (even default-equal `"right"` / `"relative"`) raises `ValueError`.

### 4. Dynamic `ARLOGI_*` Environment Variable Resolution (`src/arlogi/config.py`, `src/arlogi/factory.py`)

Supported environment variables and target config fields:

| Env Var | Target Field | Accepted Values | Built-in Default |
| --- | --- | --- | --- |
| `ARLOGI_LEVEL` | `level` | Case-insensitive level names (`TRACE`, `DEBUG`, `INFO`, `WARNING`, `ERROR`, `CRITICAL`, stdlib names excluding `NOTSET`) or ASCII non-negative integer strings (`"5"`, `"10"`, `"20"`) | `logging.INFO` (`logging.DEBUG` in `get_default_level()` test mode) |
| `ARLOGI_SHOW_TIME` | `show_time` | Case-insensitive `1`/`true`/`yes`/`on` or `0`/`false`/`no`/`off` | `False` |
| `ARLOGI_SHOW_LEVEL` | `show_level` | Case-insensitive `1`/`true`/`yes`/`on` or `0`/`false`/`no`/`off` | `True` |
| `ARLOGI_SHOW_PATH` | `show_path` | Case-insensitive `1`/`true`/`yes`/`on` or `0`/`false`/`no`/`off` | `True` |
| `ARLOGI_PATH_POSITION` | `path_position` | Case-insensitive `"right"`, `"above"`, `"below"` | `"right"` |
| `ARLOGI_PATH_STYLE` | `path_style` | Case-insensitive `"relative"`, `"filename"` | `"relative"` |

Resolution rules:

- Read `os.environ` dynamically at call time (never cached at import time) so `dotenv.load_dotenv()`, `os.environ[...] = ...`, and pytest `monkeypatch.setenv()` work seamlessly.
- Treat missing, empty (`""`), or whitespace-only (`"   "`) values silently as unset. Strip surrounding whitespace before parsing non-empty values.
- For `ARLOGI_LEVEL`, check ASCII digits (`raw.isascii() and raw.isdigit()`) rather than `str.isdigit()` (so Unicode superscripts like `"²"` are rejected cleanly) and pass non-numeric names to `LoggingConfig._parse_level()` (which handles `"TRACE"` and rejects `"NOTSET"` and non-level stdlib attributes).
- Implement small single-purpose helpers in `src/arlogi/config.py` (`_parse_env_level`, `_parse_env_bool`, `_parse_env_choice`, `resolve_env_overrides(exclude: Iterable[str] = ()) -> dict[str, Any]`) to keep every function well under `C901 <= 10`.
- In `LoggerFactory.setup()` (when `config is None`):
  1. Collect `explicit_params = {k: v for k, v in raw_params.items() if v is not _UNSET}`.
  2. Call `env_overrides = resolve_env_overrides(exclude=explicit_params.keys())` so omitted arguments receive `ARLOGI_*` values while explicit arguments (including default-equal ones) bypass env lookup and never trigger unused warnings.
  3. Merge `{**env_overrides, **explicit_params}` into `LoggingConfig.from_kwargs(...)`.
- Direct `LoggingConfig()`, `LoggingConfigBuilder()`, `setup_logging(config=...)`, and `LoggerFactory.apply_config(config)` do NOT consult `resolve_env_overrides()`, preserving deterministic value-object semantics.

### 5. Error Recovery Strategy (Fail-Fast vs. Fail-Open)

- **Explicit Python API calls (Fail-Fast `ValueError`):** Invalid `path_position` or `path_style` passed directly to `LoggingConfig`, `LoggingConfigBuilder.build()`, `ColoredConsoleHandler`, `setup_logging()`, or `LoggerFactory.setup()`, as well as simultaneous `config=` + keyword overrides, raise `ValueError` immediately before modifying or detaching existing handlers.
- **Ambient `ARLOGI_*` environment variables (Fail-Open `UserWarning` + fallback):** Invalid non-empty `ARLOGI_*` values emit `warnings.warn(..., UserWarning, stacklevel=...)` naming the variable, invalid value, valid choices, and fallback default, and omit that key so the built-in default applies. Valid sibling `ARLOGI_*` variables still take effect.
  - *Rationale:* A typo in `.env` or deployment manifest (e.g., `ARLOGI_SHOW_TIME=maybe`) should degrade safely rather than crashing an application at startup or on first lazy `get_logger()` call, while still giving visible diagnostics (and allowing strict environments to promote warnings to errors via `-W error::UserWarning`).

### 6. Auto-Initialization and `is_test_mode()` / `get_default_level()` Interaction

- **`is_test_mode()` unchanged:** Continues to check `"pytest" in sys.modules or "unittest" in sys.modules` exclusively, ignoring `PYTEST_CURRENT_TEST` and all `ARLOGI_*` variables.
- **`get_default_level()` updated:** Resolves `ARLOGI_LEVEL` via `_parse_env_level()` first; when set and valid, returns that integer level even in test mode; when unset or invalid (emitting one `UserWarning`), returns `logging.DEBUG if is_test_mode() else logging.INFO`.
- **`LoggerFactory.get_logger()` auto-initialization:** Resolves `default_level = get_default_level()` and `env_overrides = resolve_env_overrides(exclude=("level",))` **before** acquiring `cls._init_lock`, builds `built_config = LoggingConfig.from_kwargs(level=default_level, **env_overrides)`, and then acquires `cls._init_lock` to call `cls.setup(config=built_config)` under double-checked locking. Because `get_default_level()` and `resolve_env_overrides()` execute lock-free and `cls.setup(config=...)` skips re-reading `os.environ`, no `UserWarning` can ever fire while holding `_init_lock` and an invalid `ARLOGI_LEVEL` emits at most one warning. In test mode (`is_test_mode() == True`), `cls._clear_and_add_handlers()` remains skipped per existing lifecycle contracts.

### 7. Concurrency, Locking, and Optional-Dependency (`no-otel`) Boundary

- **Concurrency & Locking:**
  - `ColoredConsoleHandler._log_render.show_path` is fixed at `__init__` time and never mutated in `render()`, eliminating shared-state races across concurrent emitter threads.
  - In both `LoggerFactory.setup()` and `LoggerFactory.get_logger()` auto-initialization, `get_default_level()` and `resolve_env_overrides()` execute **before** acquiring `cls._init_lock` so warning filters/hooks never execute while `_init_lock` is held. `cls._init_lock` remains a `threading.RLock` supporting reentrant `cls.setup()` inside `get_logger()`.
  - Atomic create-before-detach handler swapping (`HandlerFactory.create_handlers()` + `cls._swap_handlers()`) is preserved unchanged: invalid explicit console options raise before any active handler is detached or closed.
- **Optional-Dependency (`no-otel`) Boundary:**
  - Zero edits to `src/arlogi/otel/` and zero new imports outside Python stdlib (`os`, `warnings`, `pathlib`, `collections.abc`) and existing core dependency `rich` (`rich.console.Group`, `rich.text.Text`). Both `no-otel` and `otel` CI matrix legs remain completely unaffected.

## Risks / Trade-offs

- **Local shell `ARLOGI_*` pollution during test runs** → Unit tests for environment overrides and defaults will explicitly clear all `ARLOGI_*` variables via `monkeypatch.delenv(..., raising=False)` and spawn clean subprocesses where fresh-process auto-init is tested.
- **Difference between explicit `setup_logging()` default (`INFO`) and `get_logger()` auto-init in test mode (`DEBUG`) when `ARLOGI_LEVEL` is unset** → Preserves existing tested behavior in `tests/test_core.py` and is explicitly documented in `CONFIGURATION_GUIDE.md` and `API_REFERENCE.md`.
- **Two-line console density in `"above"` / `"below"` modes** → Intentional trade-off chosen by users who prefer full message width; `"right"` remains the default so existing layouts do not change unless opted in.
