# Tasks

## 1. Governance commands and repo hygiene

- [x] 1.1 Update `openspec/config.yaml` `rules.tasks` to `uv run --no-sync pytest`, `uv run --no-sync ruff check src/ tests/ scripts/`, and `uv run --no-sync ruff format --check src/ tests/ scripts/`, and verify the file parses (`python -c "import yaml,sys; yaml.safe_load(open('openspec/config.yaml'))"`) with no other keys changed
- [x] 1.2 Add `--no-sync` to all six `uv run` commands in the `README.md` Development section so they match `./check` and `AGENTS.md`, and verify `grep -c 'uv run pytest\|uv run ruff\|uv run mypy\|uv run python\|uv run mkdocs' README.md` finds zero occurrences without `--no-sync`
- [x] 1.3 Append `_tmp/` to the Custom ignores block in `.gitignore` and verify `git check-ignore _tmp/gates` exits 0
- [x] 1.4 Fix pre-existing markdownlint violations: add a top-level heading to `CLAUDE.md` (MD041) and a file-scoped `<!-- markdownlint-disable-file MD033 MD041 -->` directive to `README.md` (centered logo header is intentional), and verify `markdownlint AGENTS.md CLAUDE.md README.md docs/adr docs/development` exits 0

## 2. Strict validation rails

- [x] 2.1 Change `check` to run `openspec validate --all --strict --no-interactive` and verify `bash -n check` passes and `grep -F -- '--strict' check` hits exactly the openspec step
- [x] 2.2 Update the Verification Rails section of `AGENTS.md` to `openspec validate --all --strict --no-interactive` (when `openspec` is installed) and verify `diff <(grep -o 'openspec validate [^)]*' check | head -1) <(grep -o 'openspec validate [^`)]*' AGENTS.md | head -1)` reports identical command text

## 3. Release credential plane truth in DEVELOPER_GUIDE (DA-003)

- [x] 3.1 Rewrite the `publish.yml` sentence in the `docs/DEVELOPER_GUIDE.md` release checklist to state publication via `pypa/gh-action-pypi-publish` using the `PYPI_API_TOKEN` repository secret on `v*` tags behind the tag-versus-`pyproject.toml` version check, and verify `grep -ri 'trusted publishing' docs/ README.md --exclude-dir=_audit_` returns zero hits
- [x] 3.2 Add `--no-sync` to the `uv run` commands in the `docs/DEVELOPER_GUIDE.md` release checklist so they match `./check` and `ci.yml`, and verify no bare `uv run` invocation remains in the checklist code block

## 4. C4 documentation pipeline truth (DA-004 + Wave 1 C4 sync)

- [x] 4.1 Rewrite `docs/C4-Documentation/c4-container.md`: replace the `uv publish`/`docs/scripts/build_pub.sh`/`gen_ref_pages.py`/nginx/SSH narrative (lines ~40, 180, 474, 507-509, 524-525, 548-552, 574, 592, 598-600, 684 and the Mermaid `System_Ext`/`Rel` nodes) with hand-authored `docs/reference/arlogi/` pages, `.github/workflows/deploy-docs.yml` (`mkdocs build --strict` -> GitHub Pages), and tag-triggered `.github/workflows/publish.yml` (`pypa/gh-action-pypi-publish` + `PYPI_API_TOKEN`), and verify `grep -n 'build_pub\|gen_ref_pages\|nginx\|rsync\|SSH\|uv publish' docs/C4-Documentation/c4-container.md` returns zero hits
- [x] 4.2 Apply the same real-pipeline rewrite to `docs/C4-Documentation/c4-component.md` (Mermaid web server node, SSH/rsync deployment edges, `build_pub.sh` flow diagram) and verify the same grep returns zero hits
- [x] 4.3 Rewrite the generator/publisher sections of `docs/C4-Documentation/c4-component-documentation.md` (lines ~39, 45-48, 188, 197, 207, 220-222, 247-249, 265-268) to describe hand-authored reference pages, `uv run --no-sync mkdocs build --strict`, and `deploy-docs.yml` GitHub Pages deployment, and verify the fabricated-script grep returns zero hits
- [x] 4.4 Fix `docs/C4-Documentation/c4-context.md`: replace the nginx/`uv publish`/SSH-rsync Mermaid edges (lines ~683-705) with GitHub Pages and workflow-triggered publication, and update `LoggerFactory._configure_module_levels()` (line ~310) to `_resolve_module_levels()` / `_apply_resolved_module_levels()`, verifying with greps for the fabricated terms (zero hits) and for `_resolve_module_levels` (>= 1 hit)
- [x] 4.5 Update `docs/C4-Documentation/c4-code-src-arlogi.md` method listings (lines ~127, 144, 308) from `_configure_module_levels` to `_resolve_module_levels` / `_apply_resolved_module_levels` matching `src/arlogi/factory.py`, and verify `grep -n '_configure_module_levels' docs/C4-Documentation/*.md` returns zero hits while `grep -n 'resolve' docs/C4-Documentation/c4-code-src-arlogi.md` hits both new method names
- [x] 4.6 Verify the C4 set against the documentation-sync scenarios: run `uv run --no-sync mkdocs build --strict` (exit 0) and grep every published Markdown page under `docs/C4-Documentation/` (all twelve pages plus `apis/arlogi-api.yaml`, including `c4-code-docs-reference.md` and `README.md`) for private IPs (`192.168.168.5`), `/opt/c/nginx`, `/opt/Code/`, SSH key paths, `build_pub.sh`, `gen_ref_pages.py`, `rsync`, and `uv publish` (zero hits), and rewrite in place any page that regresses

## 5. Spec requirement splits (DA-007)

- [x] 5.1 Apply the delta requirement-split text into the four specs during archive by re-validating the deltas: run `openspec validate sync-release-c4-docs-and-strict-specs --strict --no-interactive` (exit 0), and verify each split successor requirement body is <= 500 characters with the length-check script over `openspec/changes/sync-release-c4-docs-and-strict-specs/specs/`
- [x] 5.2 Verify zero normative loss mechanically: extract every `SHALL`/`MUST` clause and every `#### Scenario:` body from the pre-split versions of the four specs and confirm each appears exactly once in the delta successors (scripted diff over `git show master:openspec/specs/...` vs the delta files)

## 6. Integration verification

- [x] 6.1 Run `./check` and verify it passes completely, including `openspec validate --all --strict --no-interactive` (0 warnings, 0 failures, after the change is archived) and `markdownlint` with 0 errors
- [x] 6.2 Run `uv run --no-sync pytest` and verify the full suite (including `tests/test_docs_examples.py`) passes with zero failures
- [x] 6.3 Run `uv run --no-sync mkdocs build --strict` and verify exit 0 with zero warnings

## Workflow follow-up

- Run `/openspec-gate design` once after these artifacts land; verify findings against files, fix confirmed issues, re-validate strictly
- Pause for `/compact`, then run `/opsx:apply`, execute tasks 1-6 in order, run `/opsx:archive`, then `/openspec-gate pr` once against `master`; re-run `./check`, `uv run --no-sync pytest`, and `uv run --no-sync mkdocs build --strict`
- Do not run `git commit`, `git push`, `uv run cz bump`, tag creation, or PyPI publishing (human-driven per `AGENTS.md`)
