# C4 Container Level: arlogi System Deployment

## Overview

The arlogi system is organized into three main deployment containers that separate concerns between the core library functionality, quality assurance, and documentation. Each container represents a distinct deployable unit with specific technologies, deployment methods, and responsibilities.

## Container Diagram

```mermaid
C4Container
    title Container Diagram for arlogi Logging Library System

    Person(developer, "Application Developer", "Uses the logging library in applications")
    Person(user, "Documentation User", "Reads API documentation and user guides")

    System_Boundary(arlogi_system, "arlogi Logging Library System") {
        Container(python_package, "Python Package", "Python 3.13+, Rich Library", "Deployable Python package providing logging functionality")
        Container(test_suite, "Test Suite", "pytest 9.0.2+, pytest-cov 7.0.0+", "Comprehensive test infrastructure validating library functionality")
        Container(docs_site, "Documentation Site", "MkDocs, Material Theme, MkDocstrings", "Static documentation website with API reference")
    }

    ContainerDb(log_files, "JSON Log Files", "JSONL format", "Structured log output files")

    System_Ext(pypi, "PyPI Package Repository", "Python package index")
    System_Ext(gh_pages, "GitHub Pages", "Static documentation hosting")
    System_Ext(rich, "Rich Library", "Terminal formatting")
    System_Ext(syslog, "Syslog Daemon", "System logging service")

    Rel(developer, python_package, "Installs from", "pip install")
    Rel(developer, test_suite, "Runs", "pytest")
    Rel(developer, docs_site, "Consults", "HTTP/HTTPS")
    Rel(user, docs_site, "Browses", "HTTP/HTTPS")

    Rel(python_package, rich, "Uses", "Python dependency")
    Rel(python_package, syslog, "Writes to", "Unix socket/UDP")
    Rel(python_package, log_files, "Generates", "JSON output")
    Rel(test_suite, python_package, "Tests", "import & validate")
    Rel(docs_site, python_package, "Documents", "Source code analysis")

    Rel(python_package, pypi, "Published via", "publish.yml + gh-action-pypi-publish")
    Rel(docs_site, gh_pages, "Deployed via", "deploy-docs.yml")

    UpdateRelStyle(python_package, pypi, $offsetX="3", $offsetY="2")
    UpdateRelStyle(docs_site, gh_pages, $offsetX="-3", $offsetY="2")
```

## Containers

### 1. Python Package Container

#### Container Information

- **Name**: Python Package (arlogi)
- **Description**: Deployable Python package providing enhanced logging functionality with colored console output, structured JSON logging, syslog integration, and caller attribution
- **Type**: Python Package / Library
- **Technology**: Python 3.13+, Rich 14.2.0+, Python Standard Library
- **Deployment**: PyPI (Python Package Index), via pip or uv package managers
- **Version**: 0.512.28

#### Purpose

The Python Package container is the primary deployment unit of the arlogi system. It contains all the core logging functionality that application developers import and use in their applications. This container is designed to be:

1. **Installable**: Can be installed from PyPI using standard Python package managers
2. **Importable**: Provides a clean Python module API that developers can import
3. **Configurable**: Supports multiple configuration methods (programmatic, environment-based)
4. **Extensible**: Allows custom handlers, formatters, and log levels
5. **Production-Ready**: Includes error handling, graceful fallbacks, and performance optimizations

The container solves the problem of inadequate Python logging by providing a drop-in replacement for the standard logging module with enhanced features for modern application development.

#### Components

This container deploys the following component:

**[Core Logging Library](./c4-component-core-logging.md)** - The complete logging infrastructure

- Configuration Management (LoggingConfig, HandlerFactory)
- Logger Factory (LoggerFactory, TraceLogger)
- Handler Implementations (ColoredConsoleHandler, JSONHandler, JSONFileHandler, ArlogiSyslogHandler)
- Type Definitions (LoggerProtocol, custom TRACE level)
- Public API Functions (get_logger, get_json_logger, get_syslog_logger, setup_logging)

#### Interfaces

##### Python Module API

**Protocol**: Python module-level import interface
**Description**: High-level convenience functions for application developers
**Specification**: [apis/arlogi-api.yaml](./apis/arlogi-api.yaml)

**Endpoints**:

- `arlogi.LoggingConfig` - Configuration dataclass
- `arlogi.LoggingConfigBuilder` - Fluent configuration builder
- `arlogi.LoggerFactory` - Logger factory class
- `arlogi.get_logger(name, level=None)` - Get standard logger
- `arlogi.get_json_logger(name, json_file_name=None, base_dir=None)` - Get JSON-only logger
- `arlogi.get_syslog_logger(name, address="/dev/log", syslog_format="text")` - Get syslog-only logger
- `arlogi.setup_logging(config=None, **kwargs)` - Root logging configuration entrypoint
- `arlogi.HandlerFactory` - Handler factory class
- `arlogi.TRACE` - Custom TRACE log level constant

##### JSON Output Interface

**Protocol**: JSON Lines (JSONL) format
**Description**: Structured log format for log aggregation systems
**Specification**: [API Reference - JSON Output Format](../API_REFERENCE.md#jsonhandler-and-jsonformatter)

**Schema**:

```json
{
  "timestamp": "string (ISO 8601)",
  "level": "string (level name)",
  "logger_name": "string (logger name)",
  "message": "string (log message)",
  "module": "string (module name)",
  "function": "string (function name)",
  "line_number": "number (line number)",
  "exception": "string | null (formatted traceback when present)",
  "trace_id": "string (optional 32-hex OTEL trace ID)",
  "span_id": "string (optional 16-hex OTEL span ID)",
  "extra": "object (colliding custom fields only; non-colliding fields sit at top level)"
}
```

##### Syslog Interface

**Protocol**: Unix Domain Socket or UDP
**Description**: Standard syslog integration for enterprise logging
**Specification**: [API Reference - ArlogiSyslogHandler](../API_REFERENCE.md#arlogisysloghandler)

**Endpoints**:

- `/dev/log` - Unix domain socket (primary)
- `localhost:514` - UDP fallback (secondary)
- Custom host/port tuple - Remote syslog server

#### Dependencies

**Container Dependencies**: None (standalone library)

**External Systems**:

- **Rich Library** (14.2.0+): Terminal formatting and colored console output
  - Used for: ColoredConsoleHandler, Rich rendering
  - License: MIT
  - Website: <https://github.com/Textualize/rich>

- **Python Standard Library**:
  - `logging`: Base logging framework
  - `dataclasses`: Configuration immutability
  - `json`: JSON log formatting
  - `os`, `sys`: System integration
  - `datetime`: Timestamp generation
  - `pathlib`: Path manipulation

- **Syslog Daemon** (optional): System logging service
  - Integration: Unix socket (/dev/log) or UDP
  - Fallback: Graceful degradation when unavailable

#### Infrastructure

**Deployment Configuration**:

- **Package Config**: `pyproject.toml`
- **Build System**: hatchling (Python build backend)
- **Package Manager**: uv (recommended) or pip
- **Source Layout**: `src/arlogi/` directory structure
- **Distribution Format**: Wheel (.whl) and Source (.tar.gz)

**Build Commands**:

```bash
# Build package
uv build

# Publication is tag-triggered: pushing a vX.Y.Z tag runs
# .github/workflows/publish.yml, which uploads to PyPI via
# pypa/gh-action-pypi-publish using the PYPI_API_TOKEN repository secret
git push origin master --tags

# Install from PyPI
uv add arlogi
# or
pip install arlogi

# Install from local source
uv pip install -e .
```

**Scaling**:

- Type: Library package (no scaling required)
- Deployment: Installed into application environment
- Isolation: Application-level import boundaries

**Resource Requirements**:

- **Python**: 3.13+ required
- **Memory**: Minimal (only when logging)
- **Storage**: Configurable for JSON file handlers
- **Network**: Optional (for remote syslog)

---

### 2. Test Suite Container

#### Container Information

- **Name**: Test Suite
- **Description**: Comprehensive pytest-based testing infrastructure ensuring library correctness, reliability, and feature completeness
- **Type**: Test Suite / Quality Assurance
- **Technology**: Python 3.13+, pytest 9.0.2+, pytest-cov 7.0.0+
- **Deployment**: Local development machine, CI/CD pipeline
- **Coverage Target**: > 90%

#### Purpose

The Test Suite container provides quality assurance for the arlogi system by:

1. **Validating Correctness**: Ensures all logging operations work as specified
2. **Preventing Regressions**: Catches breaking changes during development
3. **Demonstrating Usage**: Integration examples serve as practical documentation
4. **Enabling Confidence**: Allows rapid iteration with test-backed safety
5. **Measuring Coverage**: Tracks test coverage to ensure comprehensive validation

This container is essential for maintaining code quality and reliability as the library evolves, providing a safety net for refactoring and new feature development.

#### Components

This container deploys the following component:

**[Test Suite](./c4-component-test-suite.md)** - Quality assurance infrastructure

- Unit Tests (tests/test_core.py, tests/test_features.py)
- Integration Examples (tests/example/example.py, tests/example/worker.py)
- Test Fixtures (pytest caplog, capsys)
- Coverage Reporting (pytest-cov with .coverage and coverage.json output)

#### Interfaces

##### Command Line Interface

**Protocol**: Shell commands
**Description**: Execute tests and generate coverage reports

**Commands**:

```bash
# Run all tests
pytest

# Run with coverage
pytest --cov=arlogi --cov-report=html --cov-report=term

# Run specific test file
pytest tests/test_core.py

# Run with verbose output
pytest -v

# Run integration example
python tests/example/example.py
```

##### Test Result Interface

**Protocol**: Console output + HTML reports
**Description**: Test execution results and coverage metrics

**Outputs**:

- **Console**: Test progress, pass/fail status, assertion details
- **.coverage**: Coverage database (binary format)
- **coverage.json**: Coverage metrics in JSON format
- **htmlcov/**: HTML coverage report (with --cov-report=html)

#### Dependencies

**Container Dependencies**:

- **Python Package Container**: The primary component under test
  - Imports all arlogi modules
  - Tests all public APIs
  - Validates protocol compliance

**External Systems**:

- **pytest 9.0.2+**: Testing framework
  - Test discovery and execution
  - Fixture support (caplog, capsys)
  - Assertion and reporting

- **pytest-cov 7.0.0+**: Coverage plugin
  - Code coverage measurement
  - Multiple report formats (term, html, json)

- **Python Standard Library**:
  - `logging`: For testing logging behavior
  - `json`: For validating JSON log output
  - `os`: For environment variable tests

#### Infrastructure

**Deployment Configuration**:

- **Test Config**: pytest.ini (uses default pytest discovery)
- **Coverage Config**: .coveragerc (or pyproject.toml [tool.coverage] section)
- **Test Files**: `tests/` directory with `test_*.py` pattern
- **CI/CD Integration**: Can be integrated into GitHub Actions, GitLab CI, etc.

**Execution Commands**:

```bash
# Run tests
uv run pytest

# Run with coverage
uv run pytest --cov=arlogi --cov-report=html --cov-report=term

# Generate coverage badge
uv run pytest --cov=arlogi --cov-report=json
```

**Scaling**:

- Type: Test suite (no scaling required)
- Execution: Local or CI/CD pipeline
- Parallelization: pytest-xdist can be added for parallel test execution

**Resource Requirements**:

- **Python**: 3.13+ required
- **Memory**: Minimal (test execution only)
- **Storage**: For coverage reports and HTML output
- **Execution Time**: < 1 second for full suite

**Test Organization**:

```text
tests/
├── test_core.py              # Core functionality tests
├── test_features.py          # Feature implementation tests
├── example/
│   ├── example.py           # Integration demonstration
│   └── worker.py            # Cross-module logging example
└── conftest.py              # Shared pytest fixtures (if needed)
```

---

### 3. Documentation Site Container

#### Container Information

- **Name**: Documentation Site
- **Description**: Automated documentation generation and static website deployment providing API reference, user guides, and architectural documentation
- **Type**: Static Website / Documentation Infrastructure
- **Technology**: MkDocs 1.6+, Material Theme 9.7+, MkDocstrings 1.0+, Python 3.13+
- **Deployment**: GitHub Pages at <https://antragh.github.io/arlogi/> via `.github/workflows/deploy-docs.yml`
- **Build Output**: Static HTML/CSS/JS in `site/` directory

#### Purpose

The Documentation Site container serves as the bridge between the library's source code and its users by:

1. **Auto-Generating API Docs**: Extracts API documentation from Python docstrings using MkDocstrings
2. **Providing User Guides**: Offers conceptual documentation for library users
3. **Documenting Architecture**: Includes C4 diagrams and design documentation
4. **Enabling Search**: Provides full-text search across all documentation
5. **Supporting Offline Use**: Static site can be viewed without internet access
6. **Simplifying Maintenance**: Automated generation keeps docs synchronized with code

This container ensures that users have access to comprehensive, up-to-date documentation that stays synchronized with code changes.

#### Components

This container deploys the following component:

**[Documentation System](./c4-component-documentation.md)** - Documentation infrastructure

- MkDocs Builder (`uv run --no-sync mkdocs build --strict`)
- API Reference Docs (`docs/reference/*.md`)
- User Documentation (`docs/*.md`)
- GitHub Actions Pages Workflow (`.github/workflows/deploy-docs.yml`)

#### Interfaces

##### Command Line Interface

**Protocol**: Shell commands
**Description**: Build and serve documentation

**Commands**:

```bash
# Build documentation site strictly
uv run mkdocs build --strict

# Serve locally for development
uv run mkdocs serve
```

##### Web Interface

**Protocol**: HTTPS
**Description**: User-facing documentation website
**Access**: <https://antragh.github.io/arlogi/> (production) or <http://localhost:8000> (development)

**Features**:

- Browse API reference by module
- Full-text search across all documentation
- Hierarchical navigation menu
- View Mermaid architecture diagrams
- Copy code examples with one click
- Mobile-responsive design

#### Dependencies

**Container Dependencies**:

- **Python Package Container**: Source code being documented
  - All modules in `src/arlogi/` are analyzed
  - Docstrings are extracted for API documentation
  - Type hints are preserved in documentation

**External Systems**:

- **MkDocs 1.5+**: Static site generator
  - Markdown processing
  - Site generation
  - Plugin management

- **Material Theme**: Modern documentation theme
  - Responsive design
  - Search functionality
  - Navigation components

- **MkDocstrings 1.0+**: Automatic API documentation
  - Docstring extraction
  - Type hint handling
  - Cross-referencing

- **PyMdownX Extensions**: Advanced Markdown features
  - Syntax highlighting
  - Mermaid diagram rendering
  - SuperFences for custom blocks

- **GitHub Pages**: Production hosting
  - Static file serving over HTTPS via `.github/workflows/deploy-docs.yml`

#### Infrastructure

**Deployment Configuration**:

- **MkDocs Config**: `mkdocs.yml`
- **Custom CSS**: `extra.css`
- **Source Files**: `docs/` directory with markdown files
- **Build Output**: `site/` directory (static HTML)
- **Deployment Target**: GitHub Pages (`https://antragh.github.io/arlogi/`)

**Build Commands**:

```bash
# Build site strictly
uv run --no-sync mkdocs build --strict

# Serve locally (development)
uv run --no-sync mkdocs serve

# Deploy to GitHub Pages: handled by .github/workflows/deploy-docs.yml,
# which builds with mkdocs build --strict and publishes site/ via
# peaceiris/actions-gh-pages on pushes to master and v* tags
```

**Scaling**:

- Type: Static website (no server-side processing)
- CDN: Can be distributed via CDN for global performance
- Hosting: Can be deployed to any static hosting service (GitHub Pages, Netlify, etc.)

**Resource Requirements**:

- **Build Time**: ~5-10 seconds
- **Site Size**: ~1-2 MB (static files)
- **Server Requirements**: Any web server capable of serving static files
- **Bandwidth**: Minimal (static assets can be cached)

**Documentation Structure**:

```text
docs/
├── index.md                  # Home page
├── USER_GUIDE.md             # User guide
├── DEVELOPER_GUIDE.md        # Developer guide
├── API_REFERENCE.md          # Complete API reference
├── CONFIGURATION_GUIDE.md    # Configuration options
├── ARCHITECTURE.md           # Architecture overview
├── extra.css                 # Custom styling
├── reference/                # API reference pages (hand-authored,
│   └── arlogi/               # mkdocstrings-driven via ::: directives
│       ├── config.md
│       ├── factory.md
│       ├── handlers.md
│       └── ...
└── C4-Documentation/         # C4 architecture docs
    ├── c4-context.md
    ├── c4-container.md
    └── ...
```

**Technology Stack**:

- **MkDocs**: Core static site generator
- **Material for MkDocs**: Theme with search and navigation
- **MkDocstrings**: API documentation rendered into hand-authored reference pages
- **PyMdown Extensions**: Markdown enhancements (syntax highlighting, Mermaid)
- **GitHub Actions**: `.github/workflows/deploy-docs.yml` builds with `mkdocs build --strict` and publishes `site/` to GitHub Pages

---

## Inter-Container Communication

### Python Package → Test Suite

**Protocol**: Python import and function calls
**Description**: Test suite imports and validates all Python Package functionality
**Data Flow**:

1. Test suite imports arlogi modules
2. Tests call public APIs with various parameters
3. Tests validate output via caplog and capsys fixtures
4. Coverage data is collected and reported

### Python Package → Documentation Site

**Protocol**: Static site build with mkdocstrings directive expansion
**Description**: Reference pages reference Python modules and MkDocs builds the API reference
**Data Flow**:

1. Hand-authored pages under `docs/reference/arlogi/` embed `:::` mkdocstrings directives targeting `src/arlogi/` modules
2. MkDocs (with the mkdocstrings plugin) expands the directives into rendered API documentation during the build
3. `.github/workflows/deploy-docs.yml` runs `mkdocs build --strict` and publishes `site/` to GitHub Pages on pushes to `master` and `v*` tags

### Developer → All Containers

**Protocol**: Various (pip, pytest, HTTP)
**Description**: Developers interact with all containers during development workflow
**Workflow**:

1. Install Python Package: `uv add arlogi`
2. Use in application: `from arlogi import get_logger`
3. Run tests: `pytest` (validates Test Suite)
4. Read docs: Browse documentation site for API reference

---

## Deployment Patterns

### Development Workflow

```mermaid
flowchart LR
    Dev[Developer] -->|Write Code| Src[Source Code]
    Dev -->|Author| Ref[Reference Pages with mkdocstrings]
    Src -->|Imported by directives| Ref
    Ref -->|Build| MkDocs[MkDocs Build]
    MkDocs -->|Create| Site[Static Site]

    Src -->|Test| Pytest[pytest]
    Pytest -->|Validate| Tests[Test Results]

    Dev -->|Install| Package[Python Package]
    Dev -->|Browse| Site
```

### Production Deployment

1. **Python Package Deployment**:

   ```bash
   uv build  # Create .whl and .tar.gz locally (verification only)
   # Actual publication: push a vX.Y.Z tag; .github/workflows/publish.yml
   # verifies the tag against pyproject.toml, builds, and uploads via
   # pypa/gh-action-pypi-publish using the PYPI_API_TOKEN repository secret
   ```

2. **Documentation Deployment**:

   ```bash
   uv run --no-sync mkdocs build --strict  # Build static site locally
   # Actual deployment: .github/workflows/deploy-docs.yml runs the same
   # strict build and publishes site/ to GitHub Pages on master/v* pushes
   ```

3. **Test Execution**:
   - Local: `uv run --no-sync pytest`
   - CI/CD: `.github/workflows/ci.yml` no-otel/otel matrix on every push and PR

---

## Technology Choices Rationale

### Python Package Container

**Python 3.13+**: Latest Python version with modern features

- Pattern matching, type hint improvements, better error messages

**Rich 14.2.0+**: Best-in-class terminal formatting

- Beautiful colored output, tables, progress bars
- Wide adoption and active maintenance

**Hatchling**: Modern Python build backend

- Fast, reliable, PEP 517 compliant
- Zero-configuration for simple projects

### Test Suite Container

**pytest 9.0.2+**: De facto standard Python testing framework

- Powerful fixture system, assert introspection, plugin ecosystem
- Superior to unittest for modern Python testing

**pytest-cov 7.0.0+**: Coverage plugin for pytest

- Seamless integration, multiple report formats
- Tracks coverage trends over time

### Documentation Site Container

**MkDocs**: Fast, simple static site generator

- Markdown-based, Python-native, large plugin ecosystem
- Easier to use than Sphinx for documentation-focused sites

**Material Theme**: Most popular MkDocs theme

- Beautiful design, built-in search, responsive
- Extensive customization options

**MkDocstrings**: Automatic API documentation

- Extracts docstrings, handles type hints, supports cross-references
- Better than manual API documentation maintenance

---

## Cross-Cutting Concerns

### Configuration Management

All containers support configuration:

- **Python Package**: LoggingConfig dataclass, environment variables
- **Test Suite**: pytest.ini, command-line arguments
- **Documentation Site**: mkdocs.yml, custom CSS

### Error Handling

- **Python Package**: Graceful syslog fallback, validation errors
- **Test Suite**: pytest assertion handling, fixture cleanup
- **Documentation Site**: Build error reporting, YAML validation

### Versioning

- **Python Package**: Semantic versioning (0.512.28)
- **Test Suite**: Version-locked to Python Package
- **Documentation Site**: Version-specific documentation

### Security

- **Python Package**: No external network calls (except optional syslog)
- **Test Suite**: No security concerns (local execution)
- **Documentation Site**: Static files (no server-side execution); deployment is automated by `.github/workflows/deploy-docs.yml` with the CI-provided `GITHUB_TOKEN`
- **Package Publication**: Upload happens only inside `.github/workflows/publish.yml` using the `PYPI_API_TOKEN` repository secret; no workstation holds publication credentials

---

## Summary

The arlogi system is organized into three containers that each serve distinct purposes:

1. **Python Package**: The core library deployed to PyPI for application developers
2. **Test Suite**: Quality assurance ensuring library correctness and reliability
3. **Documentation Site**: Strictly built documentation deployed to GitHub Pages

Each container uses appropriate technologies for its purpose and has well-defined interfaces for communication with other containers and external systems. The containers support independent development, testing, and deployment while working together to provide a complete, high-quality logging library for Python developers.
