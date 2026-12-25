# C4 Component Level: Documentation System

## Overview
- **Name**: Documentation System
- **Description**: MkDocs-based documentation authoring, strict build, and automated deployment system for the arlogi logging library
- **Type**: Documentation Infrastructure
- **Technology**: MkDocs, Material Theme, MkDocstrings, Markdown, GitHub Actions

## Purpose

The Documentation System component is responsible for authoring, building, and publishing comprehensive technical documentation for the arlogi logging library. It renders API documentation from docstrings through mkdocstrings `:::` directives embedded in hand-authored reference pages, provides a modern web-based documentation interface, and publishes the strictly built site to GitHub Pages via `.github/workflows/deploy-docs.yml`.

This component serves as the bridge between the library's source code and its users, ensuring that API documentation stays synchronized with code changes and provides an intuitive, searchable interface for developers exploring the library's capabilities.

The system supports multiple documentation types:
- **API Reference Documentation**: Auto-generated from Python docstrings and type hints
- **User Guides**: Conceptual documentation for library users
- **Developer Guides**: Technical documentation for contributors
- **Configuration Guides**: Setup and customization documentation
- **Architecture Documentation**: C4 architectural diagrams and design documents

## Software Features

### API Documentation Generation
- **Automatic extraction**: Generates API reference documentation from Python source code using MkDocstrings
- **Type hints preservation**: Maintains type information and function signatures in documentation
- **Class and function indexing**: Automatically identifies and documents all public classes and functions
- **Module-level documentation**: Creates dedicated pages for each Python module in the library
- **Cross-referencing**: Supports links between related API elements

### Documentation Build System
- **Static site generation**: Uses MkDocs to build fast, static HTML documentation sites
- **Theme integration**: Leverages Material theme for modern, responsive design
- **Search functionality**: Built-in search plugin for full-text documentation search
- **Syntax highlighting**: PyMdownX extensions for code highlighting and Mermaid diagram support
- **Navigation management**: Automatic generation of hierarchical navigation structures

### Reference Authoring
- **Hand-authored reference pages**: Markdown pages under `docs/reference/arlogi/` embed one mkdocstrings `:::` directive per module
- **Directive rendering**: The mkdocstrings plugin renders classes, functions, signatures, type hints, and docstrings into the page during the build
- **Explicit navigation**: `mkdocs.yml` lists every published page in `nav:`; no generated navigation scripts exist

### Deployment Automation
- **Event-triggered workflow**: `.github/workflows/deploy-docs.yml` runs on pushes to `master` and `v*` tags (plus manual dispatch)
- **Strict build gate**: Deployment proceeds only after `uv run --no-sync mkdocs build --strict` exits warning-free
- **GitHub Pages publishing**: `peaceiris/actions-gh-pages` uploads `site/` using the CI-provided `GITHUB_TOKEN`; no remote host credentials exist anywhere in the pipeline

### Documentation Features
- **Code copy functionality**: GitHub-style code copying for code examples
- **Mobile responsive**: Material theme provides mobile-optimized viewing experience
- **Print-friendly**: Documentation pages are formatted for printing
- **Version-aware**: Structure supports documentation versioning
- **Mermaid diagram support**: Renders architecture diagrams directly in documentation

## Code Elements

This component contains the following code-level elements:

- **[c4-code-docs-reference.md](./c4-code-docs-reference.md)** - API Reference Documentation
  - Documents the mkdocstrings-rendered API reference system
  - Covers MkDocstrings integration and configuration
  - Describes module documentation structure and navigation
  - Details reference documentation for all arlogi modules (config, factory, handlers, levels, types)

## Interfaces

### Command Line Interface (CLI)

#### Documentation Generation & Strict Build
```bash
# Build the complete documentation site with strict link checking
uv run --no-sync mkdocs build --strict

# Serve documentation locally for development
uv run --no-sync mkdocs serve
```

#### Documentation Deployment
- Deployed automatically via `.github/workflows/deploy-docs.yml` to GitHub Pages.

**Parameters**:
- Uses `mkdocs.yml` configuration and `docs` dependency group

**Returns**:
- Build: Creates static HTML site in `site/` directory
- Deployment: Publishes `site/` to GitHub Pages (`https://antragh.github.io/arlogi/`)

### Web Interface

#### Documentation Site
- **Protocol**: HTTPS
- **Access**: `https://antragh.github.io/arlogi/` (when deployed)
- **Features**:
  - Browse API reference by module
  - Search across all documentation
  - Navigate using hierarchical menu
  - View Mermaid architecture diagrams
  - Copy code examples with one click

#### Local Development Server
- **Protocol**: HTTP
- **Access**: `http://localhost:8000` (default MkDocs serve port)
- **Live Reload**: Automatically refreshes on documentation changes
- **Purpose**: Preview documentation changes before deployment

### Configuration Interface

#### MkDocs Configuration File
- **File**: `mkdocs.yml`
- **Format**: YAML
- **Purpose**: Defines documentation structure, theme, plugins, and navigation
- **Key Settings**:
  - Site name and description
  - Theme configuration (Material theme)
  - Plugin settings (MkDocstrings, search)
  - Navigation structure
  - Markdown extensions

## Dependencies

### Components Documented
- **Core Logging Library** (`arlogi`): All Python modules in `src/arlogi/` are documented
  - `arlogi.config` - Configuration management
  - `arlogi.factory` - Logger factory implementations
  - `arlogi.handler_factory` - Handler creation utilities
  - `arlogi.handlers` - Handler classes
  - `arlogi.levels` - Logging levels definitions
  - `arlogi.types` - Type definitions and protocols

### External Systems
- **MkDocs**: Static site generator for building documentation
  - Provides core documentation framework
  - Handles markdown processing and site generation
  - Manages plugins and themes

- **Material Theme for MkDocs**: Modern documentation theme
  - Provides responsive design
  - Implements search functionality
  - Offers navigation components
  - Supports code copying and syntax highlighting

- **MkDocstrings**: Automatic API documentation generation
  - Extracts docstrings from Python code
  - Generates markdown documentation
  - Handles cross-references and type hints
  - Integrates with MkDocs build process

- **PyMdownX Extensions**: Markdown processing extensions
  - Syntax highlighting for code blocks
  - Mermaid diagram rendering
  - Advanced markdown features

### Infrastructure Dependencies
- **GitHub Pages (`.github/workflows/deploy-docs.yml`)**: Public static documentation hosting
  - Builds via `uv run --no-sync mkdocs build --strict`
  - Publishes static HTML site from `site/` to `https://antragh.github.io/arlogi/`

- **Development Tools**:
  - Python 3.13+ and `uv` package manager
  - MkDocs Material and `mkdocstrings-python`

### Data Dependencies
- **Source Code**: Python files in `src/arlogi/` directory
- **Docstrings**: Documentation embedded in source code
- **Type Hints**: Type annotations used for API documentation
- **Configuration Files**: `mkdocs.yml`, `docs/extra.css`

## Component Diagram

```mermaid
C4Component
    title Component Diagram for Documentation System

    Container_Boundary(doc_system, "Documentation System") {
        Component(ref_pages, "Reference Pages", "Markdown with mkdocstrings :::", "Hand-authored pages referencing arlogi modules")
        Component(mkdocs, "MkDocs Builder", "Static Site Generator", "Builds documentation site from markdown")
        Component(api_docs, "API Reference Docs", "Rendered Markdown", "API documentation rendered from directives")
        Component(user_docs, "User Documentation", "Markdown Files", "Manual user guides and tutorials")
        Component(deploy_wf, "Deploy Workflow", "GitHub Actions", "deploy-docs.yml builds and publishes the site")
    }

    ComponentDb(site, "Built Documentation Site", "Static HTML/CSS/JS", "Deployable documentation website")

    Component_Ext(core_lib, "Core Logging Library", "Python Package", "arlogi library being documented")

    System_Ext(gh_pages, "GitHub Pages", "Static documentation hosting")
    System_Ext(developers, "Developers", "Documentation consumers")

    Rel(core_lib, ref_pages, "Provides source code and docstrings")
    Rel(ref_pages, api_docs, "Rendered by mkdocstrings")
    Rel(user_docs, mkdocs, "Input")
    Rel(api_docs, mkdocs, "Input")
    Rel(mkdocs, site, "Builds")
    Rel(deploy_wf, site, "Publishes")
    Rel(deploy_wf, gh_pages, "Deploys to GitHub Pages")
    Rel(gh_pages, developers, "Serves documentation")

    UpdateRelStyle(ref_pages, api_docs, "", "#ff6666", "solid", "2px")
    UpdateRelStyle(mkdocs, site, "", "#ff6666", "solid", "2px")
```

## Component Interactions

### Documentation Authoring Flow
1. **Directive Authoring**: Contributors maintain pages under `docs/reference/arlogi/`, each embedding a `:::` directive for one `src/arlogi/` module
2. **Directive Expansion**: The mkdocstrings plugin resolves the directive against the installed package during the MkDocs build
3. **API Extraction**: MkDocstrings reads docstrings, signatures, and type hints from the Python source
4. **Navigation Creation**: The `nav:` section of `mkdocs.yml` lists every published page explicitly

### Documentation Build Flow
1. **Input Collection**: MkDocs reads markdown files from `docs/` directory
2. **Processing**: Applies theme, plugins, and markdown extensions
3. **API Documentation**: MkDocstrings generates API reference from inline references
4. **Site Generation**: Creates static HTML site in `site/` directory
5. **Asset Optimization**: Bundles CSS, JavaScript, and images

### Documentation Deployment Flow
1. **Trigger**: A push to `master` or a `v*` tag runs `.github/workflows/deploy-docs.yml`
2. **Strict Build**: `uv run --no-sync mkdocs build --strict` fails the workflow on any warning
3. **Jekyll Bypass**: `touch site/.nojekyll` is applied to the built output
4. **Publishing**: `peaceiris/actions-gh-pages` uploads `site/` to the `gh-pages` branch, served by GitHub Pages

### User Access Flow
1. **Browse**: Users access documentation via web browser
2. **Navigation**: Hierarchical menu for exploring documentation
3. **Search**: Full-text search for finding specific information
4. **Reference**: View API documentation with type hints and examples
5. **Copy**: One-click code copying for code examples

## Technology Stack

### Documentation Generation
- **MkDocs** (v1.5+): Static site generator
- **Material Theme**: Modern documentation theme
- **MkDocstrings** (v1.0+): Renders API docs from `:::` directives
- **Markdown**: Documentation authoring format

### Development Tools
- **PyMdown Extensions**: Advanced Markdown features
- **uv**: Lockfile-pinned environment for builds (`uv run --no-sync`)

### Deployment
- **GitHub Actions**: `.github/workflows/deploy-docs.yml` build-and-publish workflow
- **GitHub Pages**: Static documentation hosting at `https://antragh.github.io/arlogi/`

### Documentation Features
- **Mermaid.js**: Diagram rendering
- **Highlight.js**: Code syntax highlighting
- **JavaScript**: Interactive features (search, navigation, code copying)

## Deployment Considerations

### Local Development
- Commands assume execution from the repository root directory
- Requires `uv` and the lockfile-pinned environment (`uv sync --frozen --no-dev --group docs`)
- `uv run --no-sync mkdocs serve` previews changes locally
- Reference pages and guides are committed to version control; only `site/` is generated and gitignored

### Production Deployment
- Publication runs only in `.github/workflows/deploy-docs.yml` on `master`/`v*` pushes
- The workflow authenticates with the CI-provided `GITHUB_TOKEN`; no server credentials exist in the repository
- GitHub Pages serves the published `gh-pages` branch

### Build Artifacts
- `site/` directory contains complete static site
- Can be deployed to any static web hosting service
- Supports deployment to GitHub Pages, Netlify, or custom servers
- No server-side processing required

### Maintenance
- Run `uv run --no-sync mkdocs build --strict` whenever APIs or guides change so issues surface locally
- MkDocs configuration updates require rebuild
- Navigation structure must be manually maintained in `mkdocs.yml`
- Theme customization requires CSS modifications in `docs/extra.css`

## Integration Points

### With Core Library
- **Docstrings**: Source code must have comprehensive docstrings
- **Type Hints**: Type annotations improve documentation quality
- **Module Structure**: Documentation follows Python module organization
- **Examples**: Code examples in docstrings appear in API reference

### With Development Workflow
- **CI/CD Integration**: `ci.yml` runs the docs example tests and `deploy-docs.yml` performs the strict build on every `master`/`v*` push
- **Version Control**: Reference pages and guides are versioned with code
- **Code Review**: Documentation updates are reviewed alongside code

### With External Services
- **Web Hosting**: Can deploy to various static hosting platforms
- **CDN**: Built assets can be distributed via CDN
- **Analytics**: Can integrate web analytics for usage tracking
- **Search**: Can integrate with external search services (Algolia, etc.)

## Quality Assurance

### Documentation Testing
- **Link Checking**: Verify all internal and external links resolve
- **Build Verification**: Ensure documentation builds without errors
- **Content Review**: Technical accuracy of API documentation
- **Accessibility**: Verify documentation meets accessibility standards
- **Browser Compatibility**: Test across different browsers and devices

### Automated Validation
- **MkDocs Build**: Catches markdown syntax errors
- **MkDocstrings Validation**: Validates docstring format and references
- **Docs Example Tests**: `tests/test_docs_examples.py` executes published examples against the runtime
- **Strict Workflow Gate**: `deploy-docs.yml` publishes only after a warning-free `mkdocs build --strict`

### Continuous Improvement
- **User Feedback**: Collect feedback on documentation clarity
- **Usage Analytics**: Track most-accessed documentation pages
- **Search Queries**: Analyze search terms to identify content gaps
- **Error Reporting**: Monitor documentation-related error reports
