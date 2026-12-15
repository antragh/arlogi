# Architecture Decision Records (ADRs)

ADRs record durable architectural decisions in `arlogi` so future contributors and agents understand *why* a boundary or design exists.

## 4-Question ADR Trigger

Write a new ADR under `docs/adr/` if the answer to **any** of the following questions is **Yes**:

1. Does this change alter a public API boundary, core runtime dependency (`rich`-only), or optional-dependency (`arlogi[otel]`) isolation contract?
2. Does it introduce or replace a significant architectural pattern, concurrency/locking model, or security/containment mechanism?
3. Is the decision expensive to reverse for downstream PyPI consumers once released?
4. Does it supersede or contradict an existing ADR?

If all four answers are **No**, record `Not required` and a one-line rationale in the change's `design.md` Adversarial Checklist instead of creating an ADR.

## Numbering & Lifecycle

- File naming: `NNNN-short-kebab-title.md` (for example, `0001-protocol-logger-interface.md`).
- Status values: `Proposed`, `Accepted`, `Deprecated`, `Superseded by ADR-NNNN`.

## Template

```markdown
# ADR-NNNN: <Short Decision Title>

- **Status:** Proposed | Accepted | Deprecated | Superseded by ADR-XXXX
- **Date:** YYYY-MM-DD

## Context

Describe the problem, constraints, and alternatives considered.

## Decision

State the chosen architecture or boundary clearly and concisely.

## Consequences

- **Positive:** ...
- **Negative / Trade-offs:** ...

## Verification

List the contract invariants (`INV-*`), tests, or CI gates that enforce this decision.
```
