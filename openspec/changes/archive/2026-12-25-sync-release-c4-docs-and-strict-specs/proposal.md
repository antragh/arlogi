# Proposal

## Why

The deep audit (`docs/_audit_/2612251020-deep-audit.md`, findings DA-003, DA-004, DA-005, DA-007, DA-008, chain CHAIN-02) confirmed that the published documentation denies the real release credential plane: `docs/DEVELOPER_GUIDE.md` claims `publish.yml` uses Trusted Publishing while it actually uploads to PyPI with the static `PYPI_API_TOKEN` secret, and the published C4 pages still describe a nonexistent `docs/scripts/` + `build_pub.sh` + SSH/rsync-to-nginx + manual `uv publish` pipeline that the `documentation-sync` spec already forbids. At the same time `openspec validate --all --strict` fails with 11 oversized-requirement warnings across four specs, and governance command lists (`openspec/config.yaml`, `README.md`) diverge from `./check`, `AGENTS.md`, and CI. This change closes all of that drift in one documentation/governance wave after the Wave 1 runtime merge.

## What Changes

- `docs/DEVELOPER_GUIDE.md`: replace the false "trusted publishing" claim with the actual mechanism (`pypa/gh-action-pypi-publish` with the `PYPI_API_TOKEN` repository secret, triggered on `v*` tags with a tag-versus-`pyproject.toml` version check); add `--no-sync` to the release-checklist `uv run` commands so they match `./check` and CI.
- `docs/C4-Documentation/` (`c4-container.md`, `c4-component.md`, `c4-component-documentation.md`, `c4-context.md`, `c4-code-src-arlogi.md`): remove every reference to the nonexistent `docs/scripts/build_pub.sh`, `docs/scripts/gen_ref_pages.py`, SSH/rsync-to-nginx deployment, hardcoded remote server config, and manual `uv publish`; document the real pipelines instead (hand-authored `docs/reference/arlogi/` pages, `.github/workflows/deploy-docs.yml` building `mkdocs build --strict` and deploying to GitHub Pages, tag-triggered `.github/workflows/publish.yml`); update stale `_configure_module_levels` references to `_resolve_module_levels` / `_apply_resolved_module_levels` to match `src/arlogi/factory.py` after Wave 1.
- `openspec/config.yaml`: tasks rule ruff commands gain `scripts/` scope and `--no-sync` to match `AGENTS.md` and `ci.yml`.
- `README.md`: add `--no-sync` to all Development-section `uv run` commands so they mirror `./check`, `AGENTS.md`, and CI.
- Fix pre-existing `markdownlint` violations in `CLAUDE.md` and `README.md`; every touched Markdown file passes local `markdownlint` with 0 errors.
- `.gitignore`: add `_tmp/` so gate and scratch artifacts never pollute `git status`.
- Split all 11 requirements whose bodies exceed 500 characters (flagged by `openspec validate --all --strict`) in `documentation-sync`, `json-handlers-and-rotation`, `logging-configuration`, and `otel-lifecycle` into single-behavior requirements, moving examples and edge cases into scenarios with zero loss of normative `SHALL`/`MUST` semantics.
- `./check`, `AGENTS.md`, and the `verification-rails` spec: run `openspec validate --all --strict --no-interactive` (0 warnings tolerated) instead of the non-strict invocation.

## Capabilities

### New Capabilities

None. This change only restructures and tightens existing capabilities.

### Modified Capabilities

- `documentation-sync`: split the two oversized requirements ("Accurate security and configuration documentation", "Complete arlogi.otel documentation and MkDocs reference coverage") into single-behavior requirements; update "Contributor commands match CI gates" so the mirrored command lists include `--no-sync` and the release-credential mechanism (`PYPI_API_TOKEN`, not Trusted Publishing) is pinned by a scenario.
- `json-handlers-and-rotation`: split the five oversized requirements ("Idempotent and synchronized JSON stream closure", "Elapsed-period archive naming on schedule rotation", "Exact-pattern retention pruning and non-fatal rotation error recovery", "JSON file handler parameter validation before filesystem side effects", "Syslog handler socket release on close") into single-behavior requirements with identical normative coverage.
- `logging-configuration`: split the oversized "Non-empty JSON file name validation" requirement into name validation, base-directory validation, and handler-selection requirements.
- `otel-lifecycle`: split the three oversized requirements ("Provider-restart-safe tracer resolution in @traced", "Strict OTLP endpoint validation and thread-leak-free bootstrap rollback", "External global provider safety and attribute checks on reset") into single-behavior requirements with identical normative coverage.
- `verification-rails`: `./check` invokes `openspec validate --all --strict --no-interactive` so oversized requirements and structural warnings fail the offline gate.

## Impact

- Documentation only plus the local `./check` script and OpenSpec governance files: `docs/DEVELOPER_GUIDE.md`, five `docs/C4-Documentation/*.md` pages, `README.md`, `CLAUDE.md`, `.gitignore`, `openspec/config.yaml`, `check`, `AGENTS.md`, and five specs under `openspec/specs/`.
- Zero changes to `src/arlogi/`, `tests/`, or `.github/workflows/` (the DA-010 workflow reuse refactor stays in the backlog; `ci.yml` and `publish.yml` are the untouched truth reference this change documents).
- No public API or behavioral compatibility impact; released packages, CI, and release automation are unchanged. Documentation-only Markdown edits are additive/corrective for readers.
