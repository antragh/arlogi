# Spec Delta: json-handlers-and-rotation

## ADDED Requirements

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
