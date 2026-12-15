# Design: Adopt Pragmatic Lite Verification Rails

## Context

`arlogi` is a lean Python >=3.13 logging library (`rich`-only runtime dependency) with an optional OpenTelemetry subpackage (`arlogi[otel]`). Its core invariants – zero-handler-window atomic swaps, `sys.modules`-only `is_test_mode()`, `base_dir` path containment, Python 3.13.18+ syslog socket liveness fail-fast (commit `2950609`), SDK-free OTel import boundary, and non-hijack of external global OTel providers – are currently verified only by handwritten unit tests and `ruff`. Adding lightweight, machine-checked verification rails (`mypy`, 4 YAML Class/Module Contracts v2 + AST validator, Hypothesis property tests, secret-hygiene canaries + OTLP error redaction, `./check`, `AGENTS.md`, ADR/PR-gate checklists) closes these gaps without bloating runtime dependencies or `sdist`.

## Goals / Non-Goals

**Goals:**
- Introduce static type checking (`mypy src`), 4 Class/Module Contracts v2 (`openspec/contracts/*.yaml`) enforced by `scripts/check_contracts.py`, Hypothesis property tests, and secret-hygiene canaries.
- Sanitize embedded URL credentials, query strings, fragments, `;` params, and control-character tails in `_validate_otlp_endpoint()` `ValueError` messages.
- Provide a unified offline `./check` script, root `AGENTS.md`, `docs/adr/README.md`, and `docs/development/pr-validator-checklist.md`.
- Keep CI `no-otel` isolation, `sdist` leanness, `C901 <= 10`, and `mkdocs build --strict` green.

**Non-Goals:**
- Zero breaking changes to `arlogi`'s public API, exports, signatures (`ArlogiSyslogHandler(..., facility: int | str)` unchanged), or default runtime behavior.
- No `external-assumptions.yaml` or `ApiContractChecker`.
- Do NOT touch or archive `openspec/changes/add-console-path-layout-and-env-overrides/`.
- Do NOT rewrite pre-existing canonical spec requirements to silence `>500 char` warnings.

## Decisions

### 1. Class/Module Contract v2 Schema & Lean AST Validator (`scripts/check_contracts.py`)
- Each contract under `openspec/contracts/<Component>.yaml` follows Class Contract v2 with required top-level keys: `component`, `symbol`, `intent`, `adr` (optional list), `boundaries.forbidden_imports`, `lifecycle` (`states`, `forbidden_transitions`), `concurrency` (`model`, `cleanup`), `invariants` (`id`, `statement`, `check_kind`), and `public_contracts` (`method`, `forbids`, `guarantees`, `enforces`, `fail_mode`).
- `scripts/check_contracts.py` uses only Python stdlib (`ast`, `argparse`, `pathlib`, `re`, `sys`) and `pyyaml` (`yaml.safe_load`). It NEVER imports `src/arlogi/` at runtime, ensuring zero side effects and full compatibility with `no-otel` environments.
- **AST Resolution:**
  - Module symbol (e.g. `arlogi.otel.bootstrap`) resolves `<src_dir>/arlogi/otel/bootstrap.py` (or `__init__.py`) and checks `public_contracts[*].method` against top-level `FunctionDef`/`AsyncFunctionDef` nodes.
  - Class symbol (e.g. `arlogi.factory.LoggerFactory`) resolves parent module `<src_dir>/arlogi/factory.py`, locates top-level `ClassDef(name="LoggerFactory")`, and checks `public_contracts[*].method` against `FunctionDef`/`AsyncFunctionDef` nodes in its body.
- **Forbidden Imports:** Walks all `ast.Import` and `ast.ImportFrom` nodes across the entire target module AST (including inside functions and `if TYPE_CHECKING:` blocks). Relative imports (`node.level > 0`) are resolved against the module's package path (accounting for `__init__.py` vs regular modules) before prefix matching (`imp == forbidden or imp.startswith(forbidden + ".")`). `forbidden_imports` enforces direct imports in the target module AST, while transitive runtime import isolation (`INV-OTEL-003`) is enforced by subprocess tests.
- **Bidirectional Invariant Linkage:** Walks all `tests/**/*.py` ASTs, scanning all `ast.Call` nodes whose callee resolves to `*.mark.invariant` or `mark.invariant` and extracting string literal IDs. This automatically covers `@pytest.mark.invariant("INV-...")` decorators on functions, async functions, and classes, module-level `pytestmark` assignments (single mark or list/tuple), and `pytest.param(..., marks=pytest.mark.invariant(...))`. Fails closed if any declared contract `INV-*` has no matching test OR if any test references an undeclared `INV-*` ID.
- **Complexity:** Decomposed into small helpers (`_validate_schema`, `_resolve_symbol`, `_collect_imports`, `_collect_test_invariants`, `validate_contracts`, `main`) keeping every function `C901 <= 10`.

### 2. The 4 Contracts & 12 `INV-*` Invariants
1. `LoggerFactory.yaml` (`arlogi.factory.LoggerFactory`; forbids `opentelemetry`, `opentelemetry.sdk`, `arlogi.otel`; methods: `setup`, `apply_config`, `get_logger`, `get_json_logger`, `get_syslog_logger`, `cleanup_json_logger`, `cleanup_syslog_logger`, `is_test_mode`):
   - `INV-FACTORY-001` (lifecycle): Thread-safe initialization/reconfiguration, zero-handler-window atomic swap, no FD/socket leaks (`ResourceWarning`).
   - `INV-FACTORY-002` (lifecycle): Atomic create-before-detach rollback preserving active handlers on failure.
   - `INV-FACTORY-003` (property): `sys.modules`-only `is_test_mode()`, `explicit > ARLOGI_* > default` precedence, non-mutating `extra`.
2. `JSONFileHandler.yaml` (`arlogi.handlers.JSONFileHandler`; forbids `opentelemetry`, `opentelemetry.sdk`, `arlogi.otel`; methods: `__init__`, `emit`, `rotate_now`, `close`):
   - `INV-JSON-001` (property): Crash-free single-line JSON formatting & envelope protection (`JSONFormatter`/`SyslogJSONFormatter`) and `ColoredConsoleHandler` `markup=False` default.
   - `INV-JSON-002` (property): Strict `base_dir` containment and pre-FS parameter validation.
   - `INV-JSON-003` (lifecycle): Non-fatal rotation, regular-file-only pruning, closed-handler no-reopen.
3. `ArlogiSyslogHandler.yaml` (`arlogi.handlers.ArlogiSyslogHandler`; forbids `opentelemetry`, `opentelemetry.sdk`, `arlogi.otel`; methods: `__init__`, `emit`, `handleError`, `close`):
   - `INV-SYSLOG-001` (lifecycle): Fail-fast socket liveness barrier for commit `2950609` on Python 3.13.18+ (`socket is not None and socket.fileno() != -1`).
   - `INV-SYSLOG-002` (lifecycle): `OSError` `_failed` latch, idempotent lock-protected `close()`, no post-close socket reopen.
4. `OtelBootstrap.yaml` (`arlogi.otel.bootstrap`; forbids `rich`, `arlogi.factory`, `arlogi.handlers`; methods: `setup_tracing`, `shutdown_tracing`, `setup_metrics`, `shutdown_metrics`, `install_log_correlation`):
   - `INV-OTEL-001` (lifecycle): Non-hijack of foreign global `TracerProvider`/`MeterProvider`.
   - `INV-OTEL-002` (canary): Thread-leak-free OTLP endpoint validation and URL credential/query redaction in `ValueError`.
   - `INV-OTEL-003` (isolation): SDK-free import boundary for core `arlogi`, bare `arlogi.otel`, and `arlogi.otel.decorator`.
   - `INV-OTEL-004` (lifecycle): Restart-safe shutdown and non-caching of `ProxyTracerProvider` in `@traced`.

### 3. OTLP Endpoint Error Redaction (`src/arlogi/otel/bootstrap.py`)
- Add `_sanitize_endpoint_for_error(endpoint: Any) -> str` using a **redact-first, then truncate** pipeline so secrets containing `;`, space, `?`, `#`, `/`, or control characters inside passwords never leak:
  1. If `not isinstance(endpoint, str)`: return `f"<{type(endpoint).__name__}>"`.
  2. **Redact `@` first on the raw string:** if `"://"` is present and the leading scheme matches `r"[A-Za-z][A-Za-z0-9+.-]*"`, keep `scheme://` and if `"@"` is in `rest`, replace everything up to the last `"@"` (`rest.rsplit("@", 1)[1]`) with `"<redacted>@"`; otherwise apply the same last-`@` redaction across the whole raw string.
  3. **Truncate after redaction:** cut at the earliest character matching `ch in "?#;" or ch.isspace() or unicodedata.category(ch) == "Cc"` (covering C0 `0x00–0x1F`, DEL `0x7F`, and C1 `0x80–0x9F`).
- Wrap `urlparse(endpoint)` (`bootstrap.py:64`, catching Python 3.13 NFKC-netloc `ValueError` and malformed IPv6 `ValueError`) and `parsed.port` (`bootstrap.py:40`, changing `from exc` to `from None`) so both re-raise `ValueError(f"Invalid OTLP endpoint: {safe!r}") from None` and neither `str(exc)` nor `__cause__` leaks raw credentials.
- Acceptance/rejection rules for valid vs invalid URLs remain completely unchanged.

### 4. Static Typing (`[tool.mypy]`), Property Tests & Offline `./check`
- Configure `[tool.mypy]` in `pyproject.toml` for Python 3.13 (`python_version = "3.13"`, `warn_redundant_casts = true`, `warn_unused_configs = true`, `check_untyped_defs = true`, `no_implicit_optional = true`) with `[[tool.mypy.overrides]]` for `google.protobuf.*` (`ignore_missing_imports = true`). Reconcile `openspec/config.yaml` line 10 (`ty static type checker` -> `mypy static type checker`), as `ty` was never installed in `pyproject.toml` or CI; establishing a clean `mypy src` baseline may apply annotation-only edits in `src/arlogi/` with zero runtime behavior or signature changes.
- Register `invariant` and `spec` pytest markers under `[tool.pytest.ini_options]`.
- Register a deterministic Hypothesis profile in `tests/conftest.py` (`max_examples=50`, `deadline=None`, `derandomize=True`, `database=None`, guarded with `try: from hypothesis import settings`) and guard `tests/property/test_formatters_hypothesis.py` (and any Hypothesis-decorated test in `tests/property/test_secret_canary.py`) with `pytest.importorskip("hypothesis")` so sdist consumers without `hypothesis` skip gracefully; avoid lone surrogates (`blacklist_categories=("Cs",)`) where UTF-8 encoding is exercised while still testing Unicode, `\r\n`, control chars, circular structures, envelope collisions, and raising `__str__`/`__repr__`.
- In `tests/property/test_secret_canary.py`, place `pytest.importorskip("opentelemetry")` inside OTel-specific test functions only, and in the `pkgutil.walk_packages(arlogi.__path__, prefix="arlogi.")` dataclass canary catch `ImportError` ONLY for `module_name.startswith("arlogi.otel.")` (re-raising core `arlogi.*` `ImportError`) while asserting `LoggingConfig` is discovered.
- `./check` uses `uv run --no-sync` (never triggers network sync), skips `openspec` and local `markdownlint`/`markdownlint-cli` cleanly if absent (never calls `npx`), and lints `AGENTS.md CLAUDE.md README.md docs/adr docs/development` when local `markdownlint` is installed.

## Concurrency, Error-Recovery & Optional-Dependency Boundaries

- **Concurrency & Locking:** No runtime lock-order or synchronization changes are introduced. Existing locks (`LoggerFactory._init_lock`, `_dedicated_lock`, handler locks, OTel `_lock`, and `proxy._lock -> meter._lock`) are codified in the 4 contracts and verified by `@pytest.mark.invariant` tests.
- **Error Recovery (Fail-Fast vs Fail-Open):** `_validate_otlp_endpoint()` remains fail-fast (`ValueError`) with sanitized error messages; `scripts/check_contracts.py` fails closed (exit 1) on any contract violation; formatters, rotation/pruning, and `/dev/log` syslog fallback retain their fail-open / graceful-degradation contracts.
- **Optional-Dependency (`no-otel`) Boundary:** `[project].dependencies` remains `rich` only; `mypy`, `hypothesis`, and `pyyaml` live strictly in `[dependency-groups].test`; `Core Only (no-otel)` CI leg excludes `opentelemetry-sdk`, `dev`, and `docs`; `sdist` remains restricted to `/src`, `/tests`, `/README.md`, `/LICENSE`, `/pyproject.toml`.

## External Assumptions

Not applicable – `arlogi` does not adopt `external-assumptions.yaml` or `ApiContractChecker`; stdlib/OpenTelemetry runtime behaviors (such as Python 3.13.18+ `SysLogHandler` silent socket failure in commit `2950609`) are locked directly via `openspec/contracts/*.yaml` invariants and regression tests.

## Red-Zone Threat Model

- **Assets:** Embedded OTLP endpoint credentials/tokens/query params, `OTEL_EXPORTER_OTLP_HEADERS` env secrets, future secret-bearing config dataclass fields, `base_dir`-contained log file paths, and process-global OpenTelemetry provider slots.
- **Trust Boundaries:** Untrusted log messages/extra dicts entering `JSONFormatter`/`SyslogJSONFormatter`/`ColoredConsoleHandler`; caller-supplied `filename`/`base_dir`/`prefix` entering filesystem writers; caller/env-supplied OTLP URLs/headers entering `arlogi.otel.bootstrap`; optional `[otel]` import boundary vs core `arlogi`.
- **Top 2 Abuse Cases:** (1) Malformed OTLP URL containing `user:pass@` or `?api_key=...` triggers `ValueError` during startup and leaks raw credentials into crash logs – mitigated by pre-parse truncation and authority redaction in `_sanitize_endpoint_for_error()` plus `test_secret_canary.py` (`INV-OTEL-002`). (2) Untrusted multiline, collision, markup, or traversal payloads break JSONL framing, spoof envelope keys, inject Rich markup, or escape `base_dir` – mitigated by Hypothesis property oracles (`INV-JSON-001`, `INV-JSON-002`) and AST contract enforcement (`scripts/check_contracts.py`).

## Adversarial Checklist

| Axis | Answer |
| --- | --- |
| Fail-Closed | `_validate_otlp_endpoint()` rejects empty/non-`str`/whitespace/control/malformed URLs with sanitized `ValueError`; `scripts/check_contracts.py` fails closed (exit 1) on missing contracts dir, invalid YAML, missing AST symbol/method, forbidden imports, or broken bidirectional `INV-*` links; `test_secret_canary.py` asserts at least `LoggingConfig` is discovered so empty `pkgutil` scans fail loudly. |
| Trust / Secret / Auth Boundary | `_sanitize_endpoint_for_error()` redacts up to the last `@` first, then truncates at `?`, `#`, `;`, whitespace, and Unicode `Cc` control chars (C0, DEL, C1), and wraps `urlparse()` (including Python 3.13 NFKC-netloc) and `parsed.port` with `from None`; `OTEL_EXPORTER_OTLP_HEADERS` verified absent from `LoggingConfig`, OTel `Resource`, and JSON logs; `pkgutil` canary enforces `repr=False` on any secret-named dataclass field; `base_dir`/`_validate_prefix` containment and `markup=False` verified by Hypothesis. |
| Concurrency / Cleanup / Idempotency | Zero runtime lock or lifecycle changes; contracts and `@pytest.mark.invariant` tests lock atomic zero-handler-window swaps (`INV-FACTORY-001`, `INV-FACTORY-002`), closed-handler no-reopen (`INV-JSON-003`, `INV-SYSLOG-002`), thread-leak-free OTLP rejection (`INV-OTEL-002`), and restart-safe OTel shutdown (`INV-OTEL-004`). |
| Real Seam Verification | `scripts/check_contracts.py` tested against both the real repository (`openspec/contracts/`, `src/`, `tests/`) and mutated temp fixtures (positive + 7 negative cases); Hypothesis tests exercise real `JSONFormatter`, `SyslogJSONFormatter`, `ColoredConsoleHandler`, `JSONFileHandler._resolve_within_base()`, `_validate_prefix()`, and `TraceLogger._process_params()`; subprocess tests exercise real Python process isolation for `no-otel` (`INV-OTEL-003`) and `ResourceWarning` (`INV-FACTORY-001`). |
| ADR Trigger | `Not required` – evaluated all 4 ADR trigger questions: (1) no public API, runtime dependency, or external contract boundary changes; (2) replacing the unimplemented `ty` mention in `openspec/config.yaml` with `mypy` as the first enforced CI type checker does not overturn an implemented runtime/architectural decision; (3) zero impact on wheel/sdist consumers (easy to reverse); (4) no existing ADR is superseded. |
