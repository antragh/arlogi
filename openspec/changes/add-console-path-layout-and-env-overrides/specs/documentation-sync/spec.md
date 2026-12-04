# Spec Delta: documentation-sync

## ADDED Requirements

### Requirement: Console path layout and ARLOGI_* environment documentation

Published documentation (`README.md`, `docs/CONFIGURATION_GUIDE.md`, `docs/API_REFERENCE.md`, `docs/USER_GUIDE.md`, and `docs/ARCHITECTURE.md`) SHALL document `path_position` (`"right"`, `"above"`, `"below"`), `path_style` (`"relative"`, `"filename"`), and all six `ARLOGI_*` environment variables with `.env` examples, precedence rules (`explicit argument > ARLOGI_* > default`), `config=` isolation, and invalid-value `UserWarning` fallback behavior.

#### Scenario: Guides and API reference document console path layout and ARLOGI_* accurately

- **WHEN** a reader inspects `README.md`, `docs/CONFIGURATION_GUIDE.md`, `docs/API_REFERENCE.md`, `docs/USER_GUIDE.md`, and `docs/ARCHITECTURE.md`
- **THEN** `path_position`, `path_style`, `.env` configuration examples, all six `ARLOGI_*` variables (`ARLOGI_LEVEL`, `ARLOGI_SHOW_TIME`, `ARLOGI_SHOW_LEVEL`, `ARLOGI_SHOW_PATH`, `ARLOGI_PATH_POSITION`, `ARLOGI_PATH_STYLE`), precedence, `config=` isolation, and `is_test_mode()` independence are accurately documented, and `uv run mkdocs build --strict` exits 0
