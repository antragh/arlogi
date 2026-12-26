# Spec Delta

## ADDED Requirements

### Requirement: Console path strip prefix documentation

Published documentation (`docs/API_REFERENCE.md`, `docs/USER_GUIDE.md`, and `README.md`) SHALL document `path_strip_prefixes` (strictly literal segment-boundary prefixes, single-pass first-match-wins, `"relative"` mode only) and `ARLOGI_PATH_STRIP_PREFIXES` (comma-separated format, precedence, `UserWarning` fallback, and `config=` isolation).

#### Scenario: Docs accurately describe path_strip_prefixes and ARLOGI_PATH_STRIP_PREFIXES

- **WHEN** a reader inspects `docs/API_REFERENCE.md`, `docs/USER_GUIDE.md`, and `README.md` for console path shortening
- **THEN** literal prefix stripping semantics, `ARLOGI_PATH_STRIP_PREFIXES`, and fallback behavior match the runtime implementation and `uv run mkdocs build --strict` exits 0
