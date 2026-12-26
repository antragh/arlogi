# Spec Delta

## ADDED Requirements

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
