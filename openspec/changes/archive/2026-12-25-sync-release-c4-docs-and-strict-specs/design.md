# Design

## Context

See `proposal.md` - Why for motivation. The current state after the Wave 1 merge:

- `.github/workflows/publish.yml` (untouched truth) publishes on `v*` tags via `pypa/gh-action-pypi-publish@v1.14.2` with `password: ${{ secrets.PYPI_API_TOKEN }}`, gated by a tag-versus-`pyproject.toml` version check and a full test matrix; there is no `id-token` permission, so OIDC Trusted Publishing is factually impossible in this workflow (DA-003).
- `.github/workflows/deploy-docs.yml` is the only docs pipeline: `mkdocs build --strict` then `peaceiris/actions-gh-pages` to GitHub Pages. `docs/scripts/`, `gen_ref_pages.py`, `build_pub.sh`, SSH/rsync, and nginx do not exist (gitignored stub `docs/scripts/` is absent; DA-004).
- `src/arlogi/factory.py` (post Wave 1) exposes `_resolve_module_levels` + `_apply_resolved_module_levels`; `_configure_module_levels` no longer exists, yet `c4-context.md` and `c4-code-src-arlogi.md` still name it.
- `openspec validate --all --strict --no-interactive` currently fails with exactly 11 oversized-requirement warnings across `documentation-sync` (2), `json-handlers-and-rotation` (5), `logging-configuration` (1), and `otel-lifecycle` (3) (DA-007).
- The OpenSpec CLI enforces: a `MODIFIED` block replaces the whole requirement block and must retain every scenario the current spec has ("archive refuses to drop them"), and a requirement cannot appear in both `REMOVED` and `ADDED` within one delta.

## Goals / Non-Goals

**Goals:**

- One consistent, true release/docs narrative across `DEVELOPER_GUIDE.md`, the five C4 pages, and `README.md`, pinned by spec scenarios so CHAIN-02 cannot recur silently.
- `openspec validate --all --strict --no-interactive` passes with 0 warnings / 0 failures, and `./check` enforces it.
- Every original normative `SHALL`/`MUST` clause and scenario survives the requirement splits exactly once, with `Reason`/`Migration` lineage recorded.
- Governance commands in `openspec/config.yaml`, `README.md`, `AGENTS.md`, and `./check` are byte-comparable with CI.

**Non-Goals:**

- No changes to `src/arlogi/`, `tests/`, or `.github/workflows/` (DA-010 workflow-reuse refactor stays backlogged).
- No `cz bump`, tags, pushes, or PyPI publishing (per `AGENTS.md`).
- No restructuring of MkDocs nav or `mkdocs.yml` beyond what the docs-sync scenarios already pin.

## Decisions

### D1: Split mechanics use REMOVED + ADDED, not MODIFIED + copied scenarios

To eliminate the >500-character bodies, each oversized requirement is `REMOVED` (with `Reason` + `Migration`) and re-expressed as 2-4 `ADDED` single-behavior successor requirements, each original scenario appearing exactly once under its successor. The alternative - keeping the original requirement as `MODIFIED` with all scenarios and duplicating moved scenarios under `ADDED` requirements - was verified to also pass validation but was rejected: it leaves verbatim scenario duplication in the published main spec forever and reads as validator-gaming. A `REMOVED` plus same-name `ADDED` (keeping one successor's original header) is rejected by the CLI itself, so where the primary successor kept semantic continuity, headers are renamed and lineage is preserved in the `Migration` line; grep confirms no file outside the four specs references the old requirement names. Verified end-to-end (validate + archive + strict re-validate) in a scratch OpenSpec root before adopting.

### D2: C4 pages are corrected in place, diagrams included, rather than deleted

The five pages are MkDocs-nav-published and carry genuine architecture value; the fabricated content is a subset. `System_Ext(web_server/nginx)` nodes become GitHub Pages as the real docs host; `Rel(... "SSH/rsync")` and `Rel(python_package, pypi, "uv publish/hatchling")` edges become the workflow-mediated flows (`mkdocs build --strict` via `deploy-docs.yml`; tag-triggered `publish.yml` via `pypa/gh-action-pypi-publish`). The audit confirmed no real IPs/credentials were disclosed, so rewriting (not deleting) is proportionate and keeps the documentation-sync "SHALL accurately document" clause satisfied with real pipeline names (`docs/reference/arlogi/` hand-authored pages, `.github/workflows/deploy-docs.yml`, `.github/workflows/publish.yml`).

### D3: Release-plane doc truth = what `publish.yml` does today, no OIDC migration

`DEVELOPER_GUIDE.md:417` is rewritten to name `pypa/gh-action-pypi-publish` + `PYPI_API_TOKEN` + `v*` tags + version check. Alternative considered: migrate the workflow to Trusted Publishing to match the old docs - rejected because workflows are the deliberate source of truth (the archived `2026-11-24-harden-ci-packaging-and-docs` design intentionally kept the token), this wave is docs-only, and credential rotation stays a separate human-driven decision. The new documentation-sync scenario pins the mechanism so any future OIDC migration must update docs and spec together.

### D4: `--no-sync` alignment is command-list-only

`openspec/config.yaml` `rules.tasks`, `README.md` Development section, and `DEVELOPER_GUIDE.md` release checklist adopt exactly the `uv run --no-sync ...` invocations from `./check`/`ci.yml`/`AGENTS.md`. The documentation-sync scenario text is updated in the same delta so spec, docs, and CI move atomically (avoids a new self-inflicted drift).

### D5: `./check` upgrades to strict without widening markdownlint scope

Only the `openspec validate` step gains `--strict`; `markdownlint` still runs on `AGENTS.md CLAUDE.md README.md docs/adr docs/development` (widening scope is separate governance drift, and every file this change touches that lives outside those paths is validated manually during apply). `AGENTS.md`'s Verification Rails list and the `verification-rails` scenario gain `--strict` in the same commit.

### D6: markdownlint fixes are structural where cheap, file-scoped where intentional

`CLAUDE.md` gains a real top-level heading (`# Agent Guidance (`arlogi`)`) above its existing H2 sections (fixes MD041 without touching content). `README.md` keeps its centered-logo HTML header (deliberate GitHub landing branding, matches `docs/logo.svg` usage) and gains a file-scoped `<!-- markdownlint-disable-file MD033 MD041 -->` directive; disabling these two rules file-wide in `.markdownlint.yaml` was rejected as global policy dilution, and restructuring the landing page was rejected as unnecessary visual churn. `_tmp/` is appended to the "Custom ignores" block in `.gitignore`.

## Risks and Trade-offs

- [Requirement renames could orphan references] → Verified by grep: old headers appear only inside the four spec files and archived changes; contracts/INV bindings and pytest markers are unaffected.
- [Split scenarios could drift semantically from originals] → Every scenario body is copied verbatim from the pre-split spec; only requirement grouping changes. The apply phase diffs old vs new scenario text mechanically.
- [New lexists scenario pins behavior beyond current tests] → `os.path.lexists` is already the code path (`handlers.py:597,604`); the scenario is observable and testable, and Wave 1 test suite already covers collision suffixes. If a future test gap matters, the Post-Incident Loop adds a regression test then.
- [`--strict` makes `./check` fail if any future spec adds a >500-char body] → That is the intended gate tightening (DA-007 recommendation); contributors get the warning locally instead of in review.
- [Documentation of the `PYPI_API_TOKEN` secret name] → Secret names are repository-internal metadata already visible to anyone with repo access; documenting them is governance-required for rotation (CHAIN-02 mitigation). No values, paths, or hosts are disclosed - the C4 rewrite removes the only (fabricated) infrastructure claims on the published site.
- [Archive reorders requirements (REMOVED + ADDED appends successors at section end)] → Requirement order in OpenSpec carries no normative meaning; `--strict` validation and scenario coverage are order-independent.

## Migration Plan

Documentation, spec, and governance edits only; apply = file edits, archive = CLI merge of deltas into main specs. Rollback = revert the branch (no runtime artifacts, no migrations). Strict validation and both rails (`./check`, `pytest`, `mkdocs build --strict`) run after each phase.

## External Assumptions

Not applicable - this change consumes only files and tools already present in the repository (local `openspec`, `markdownlint`, `uv`, `mkdocs`); no external services, credential changes, or CI behavior is assumed or altered.

## Red-Zone Threat Model

Not applicable - no runtime code, no CI workflow, and no credential handling changes; the change surface is Markdown, OpenSpec governance files, `.gitignore`, and the local `./check` script. The only security-adjacent edit is documentation of the existing `PYPI_API_TOKEN` secret name (already governed by the archived 2026-11-24 hardening decision), which strengthens rotation governance instead of expanding the attack surface.

## Adversarial Checklist

1. **Secret & Credential Hygiene** - No secret values or new identifiers appear in docs. The published site gains one truthful statement that `publish.yml` authenticates with the `PYPI_API_TOKEN` repository secret (name only, required by CHAIN-02 mitigation so rotation inventories cannot miss it) and loses the fabricated SSH key / nginx docroot narrative.
2. **Optional OTel Dependency & Global Provider Isolation** - The `otel-lifecycle` splits move normative text between requirement blocks verbatim; the `opentelemetry-api`-only lazy import boundary and provider-restart guarantees are restated unchanged, and `src/arlogi/otel/` is untouched.
3. **Thread, FD, Rotation & Syslog Fail-Fast Safety** - All rotation/pruning/syslog clauses (lock-held close, non-fatal degradation, period-key ordering, custom-address fail-fast) survive the split with identical wording; no behavior or code changes.
4. **Formatter Framing & Path Containment** - JSON envelope, underscore-reservation (Wave 1), and base-directory containment wording are unchanged; the `logging-configuration` split partitions validation types without altering any type rule.
5. **Downstream PyPI Backward Compatibility & Packaging** - No packaging or workflow changes; released artifacts are unaffected. Docs now match the actual credential plane, so operators no longer risk ungoverned local `uv publish` bypasses.
