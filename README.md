# ClickHouse Packaging for Distribution

> Create installable DEB and RPM packages from a compiled ClickHouse binary using nfpm package definitions.

## Overview

### What is this?

This project automates the creation of standard Linux distribution packages (`.deb` for Debian/Ubuntu, `.rpm` for RHEL/CentOS) from a compiled ClickHouse binary. It handles debug symbol splitting, artifact staging, package generation via [nfpm](https://nfpm.goreleaser.com/), and post-build validation.

### Why use this?

Deploying ClickHouse to production typically involves installing it through the system's package manager. Rather than manually assembling package contents, this pipeline takes a compiled binary and produces properly structured packages with configuration files, systemd service units, init scripts, and symlinks for all ClickHouse sub-applications (server, client, keeper, local, etc.).

### When to use this?

Use this workflow after successfully building ClickHouse from source when you need to:

- Distribute ClickHouse through internal or public package repositories
- Deploy ClickHouse to production servers using `dpkg` or `rpm`
- Create custom builds with specific compile-time options packaged for standard installation

**Example use cases:**
- Packaging a custom ClickHouse build for your organization's apt/yum repository
- Creating release packages as part of a CI/CD pipeline
- Building packages for a specific architecture (amd64, arm64)

---

## Quick Start

### Prerequisites

- Python 3.10+
- [nfpm](https://nfpm.goreleaser.com/install/) (Go-based package builder)
- `binutils` (provides `objcopy` and `strip` for debug symbol splitting)
- A compiled ClickHouse binary (see [Building from Source](https://clickhouse.com/docs/en/development/build))

Optional (for validation):
- `dpkg-deb` (Debian/Ubuntu) for `.deb` inspection
- `rpm` (RHEL/CentOS) for `.rpm` inspection

### Installation

```bash
git clone https://github.com/leeroopedia/workflow-clickhouse-clickhouse-packaging-for-distribution.git
cd workflow-clickhouse-clickhouse-packaging-for-distribution
pip install -r requirements.txt
```

### Basic Usage

```bash
# Build DEB packages from a compiled ClickHouse binary
python scripts/build_packages.py \
    --binary /path/to/build/programs/clickhouse \
    --version 24.8.1.1 \
    --arch amd64 \
    --format deb
```

The generated packages will be in `output/packages/`.

---

## Project Structure

```
workflow-clickhouse-clickhouse-packaging-for-distribution/
├── README.md
├── requirements.txt
├── .gitignore
├── config/
│   └── packaging.yaml          # Default pipeline configuration
├── src/
│   ├── __init__.py
│   ├── artifacts/
│   │   ├── __init__.py
│   │   ├── debug_symbols.py    # Debug symbol splitting (objcopy/strip)
│   │   └── staging.py          # Staging directory assembly
│   ├── packages/
│   │   ├── __init__.py
│   │   ├── nfpm_builder.py     # nfpm package generation
│   │   └── template_renderer.py # YAML template variable substitution
│   └── validation/
│       ├── __init__.py
│       └── package_validator.py # Package inspection and validation
├── scripts/
│   ├── build_packages.py       # Main entry point: end-to-end pipeline
│   ├── validate_packages.py    # Standalone package validation
│   └── render_templates.py     # Preview rendered nfpm YAML templates
├── templates/
│   ├── nfpm/                   # nfpm YAML package definitions
│   │   ├── clickhouse-common-static.yaml
│   │   ├── clickhouse-server.yaml
│   │   ├── clickhouse-client.yaml
│   │   ├── clickhouse-common-static-dbg.yaml
│   │   ├── clickhouse-keeper-dbg.yaml
│   │   └── clickhouse-keeper.yaml
│   ├── services/               # systemd unit files
│   │   ├── clickhouse-server.service
│   │   └── clickhouse-keeper.service
│   └── scripts/                # Post-install shell scripts
│       ├── clickhouse-server.postinstall
│       └── clickhouse-keeper.postinstall
└── tests/
    ├── __init__.py
    ├── test_template_renderer.py
    ├── test_staging.py
    └── test_validation.py
```

**Why this structure?** ClickHouse packaging is a build/DevOps pipeline with three distinct phases: artifact preparation (splitting debug symbols, assembling files), package generation (nfpm invocation), and validation (inspecting outputs). The `src/` directory separates these concerns, `templates/` holds the declarative package definitions that nfpm consumes, and `scripts/` provides CLI entry points for each phase or the full pipeline.

---

## Configuration

### Key Parameters

| Parameter | Description | Default |
|-----------|-------------|---------|
| `--binary` | Path to compiled ClickHouse binary | (required) |
| `--version` | Version string embedded in packages | `24.8.1.1` |
| `--arch` | Target architecture (`amd64`, `arm64`) | `amd64` |
| `--format` | Package format(s): `deb`, `rpm` | `deb` |
| `--output-dir` | Directory for generated packages | `output/packages` |
| `--source-repo` | Path to ClickHouse source (for configs) | `.` |
| `--no-split-debug` | Skip debug symbol splitting | `false` |
| `--no-validate` | Skip post-build validation | `false` |

See `python scripts/build_packages.py --help` for the full list.

### Package Configuration (YAML)

The `config/packaging.yaml` file provides default values for the pipeline. The nfpm YAML templates in `templates/nfpm/` define the actual package contents, dependencies, and metadata. These templates use `${CLICKHOUSE_VERSION_STRING}` and `${DEB_ARCH}` placeholders that are resolved from environment variables at build time.

---

## Detailed Usage

### Step-by-Step Guide

The packaging pipeline follows seven steps, matching the ClickHouse release process:

**1. Build the binary** (prerequisite, outside this pipeline):
```bash
cd /path/to/ClickHouse
cmake -S . -B build -DCMAKE_BUILD_TYPE=RelWithDebInfo -DSPLIT_DEBUG_SYMBOLS=ON
ninja -C build clickhouse
```

**2. Split debug symbols:**
```bash
# Handled automatically by build_packages.py, or manually:
python -c "
from src.artifacts.debug_symbols import split_debug_symbols
split_debug_symbols('build/programs/clickhouse', 'output/staging')
"
```

**3-6. Generate packages** (common-static, server, client, debug):
```bash
python scripts/build_packages.py \
    --binary build/programs/clickhouse \
    --source-repo /path/to/ClickHouse \
    --version 24.8.1.1 \
    --format deb rpm
```

**7. Validate packages:**
```bash
python scripts/validate_packages.py output/packages/*.deb --show-install-order
```

### Advanced Options

**Preview rendered templates** (inspect what nfpm will see):
```bash
python scripts/render_templates.py --version 24.8.1.1 --arch arm64
python scripts/render_templates.py --list-vars
```

**Build only specific packages:**
```bash
python scripts/build_packages.py \
    --binary build/programs/clickhouse \
    --skip-packages keeper keeper_dbg common_static_dbg
```

**Install generated packages** (on a Debian/Ubuntu system):
```bash
# Install order matters: common-static first
sudo dpkg -i output/packages/clickhouse-common-static_*.deb
sudo dpkg -i output/packages/clickhouse-server_*.deb
sudo dpkg -i output/packages/clickhouse-client_*.deb
# Optional: debug symbols
sudo dpkg -i output/packages/clickhouse-common-static-dbg_*.deb
```

---

## Development

### Running Tests

```bash
pip install -r requirements.txt
pytest tests/ -v
```

### Code Style

The project uses standard Python conventions with type hints on all public functions.

---

## References

- [ClickHouse Repository](https://github.com/ClickHouse/ClickHouse) - Source implementation
- [ClickHouse Installation Guide](https://clickhouse.com/docs/en/getting-started/install) - Official install docs
- [nfpm](https://nfpm.goreleaser.com/) - Package builder used for DEB/RPM generation
- [Debian Packaging Policy](https://www.debian.org/doc/debian-policy/) - Standards for .deb packages

---

## License

Apache License 2.0 (matching the ClickHouse project).
