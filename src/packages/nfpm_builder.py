"""Generate DEB and RPM packages using nfpm.

nfpm (https://nfpm.goreleaser.com/) reads YAML package definitions and
produces distribution packages. This module orchestrates nfpm invocations
for each ClickHouse package component:

- clickhouse-common-static     (core binary)
- clickhouse-server             (server configs, systemd units)
- clickhouse-client             (client tools, bash completions)
- clickhouse-common-static-dbg  (debug symbols for clickhouse)
- clickhouse-keeper-dbg         (debug symbols for keeper)
- clickhouse-keeper             (standalone keeper, optional)
"""

import logging
import os
import subprocess
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)

# The set of packages that can be built and their nfpm YAML definition files
PACKAGE_DEFINITIONS = {
    "common_static": "clickhouse-common-static.yaml",
    "server": "clickhouse-server.yaml",
    "client": "clickhouse-client.yaml",
    "keeper": "clickhouse-keeper.yaml",
    "common_static_dbg": "clickhouse-common-static-dbg.yaml",
    "keeper_dbg": "clickhouse-keeper-dbg.yaml",
}


def build_package(
    nfpm_config: str,
    output_dir: str,
    package_format: str,
    version: str,
    arch: str,
    working_dir: Optional[str] = None,
    nfpm_path: str = "nfpm",
) -> str:
    """Build a single package using nfpm.

    Args:
        nfpm_config: Path to the nfpm YAML definition file.
        output_dir: Directory where the package file will be written.
        package_format: Package format - "deb" or "rpm".
        version: Version string (e.g., "24.8.1.1").
        arch: Target architecture (e.g., "amd64" for deb, "x86_64" for rpm).
        working_dir: Working directory for nfpm. Defaults to the
            directory containing the nfpm config file.
        nfpm_path: Path to the nfpm binary.

    Returns:
        Path to the generated package file.

    Raises:
        FileNotFoundError: If nfpm_config does not exist.
        subprocess.CalledProcessError: If nfpm fails.
        ValueError: If package_format is not "deb" or "rpm".
    """
    if package_format not in ("deb", "rpm"):
        raise ValueError(
            f"Unsupported package format: {package_format}. Use 'deb' or 'rpm'."
        )

    config_path = Path(nfpm_config)
    if not config_path.exists():
        raise FileNotFoundError(f"nfpm config not found: {nfpm_config}")

    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)

    # nfpm uses environment variables for template substitution in YAML
    env = os.environ.copy()
    env["CLICKHOUSE_VERSION_STRING"] = version
    env["DEB_ARCH"] = arch

    cwd = working_dir or str(config_path.parent)

    cmd = [
        nfpm_path,
        "package",
        "--config",
        str(config_path),
        "--packager",
        package_format,
        "--target",
        str(out),
    ]

    logger.info(
        "Building %s package from %s (version=%s, arch=%s)",
        package_format,
        config_path.name,
        version,
        arch,
    )

    result = subprocess.run(
        cmd,
        cwd=cwd,
        env=env,
        capture_output=True,
        text=True,
        check=True,
    )

    if result.stdout.strip():
        logger.debug("nfpm stdout: %s", result.stdout.strip())
    if result.stderr.strip():
        logger.debug("nfpm stderr: %s", result.stderr.strip())

    # Identify the generated package file
    generated = _find_generated_package(out, config_path.stem, package_format)
    logger.info("Generated package: %s", generated)

    return generated


def build_all_packages(
    templates_dir: str,
    output_dir: str,
    formats: list[str],
    version: str,
    arch: str,
    enabled_packages: Optional[dict[str, bool]] = None,
    working_dir: Optional[str] = None,
    nfpm_path: str = "nfpm",
) -> list[str]:
    """Build all enabled ClickHouse packages.

    Args:
        templates_dir: Directory containing nfpm YAML templates.
        output_dir: Directory for generated packages.
        formats: List of formats to build (e.g., ["deb", "rpm"]).
        version: ClickHouse version string.
        arch: Target architecture.
        enabled_packages: Dict of package_key -> bool. If None, all are built.
        working_dir: Working directory for nfpm.
        nfpm_path: Path to the nfpm binary.

    Returns:
        List of paths to all generated package files.
    """
    if enabled_packages is None:
        enabled_packages = {k: True for k in PACKAGE_DEFINITIONS}

    generated_packages = []
    templates = Path(templates_dir)

    for pkg_key, yaml_file in PACKAGE_DEFINITIONS.items():
        if not enabled_packages.get(pkg_key, False):
            logger.info("Skipping disabled package: %s", pkg_key)
            continue

        config = templates / yaml_file
        if not config.exists():
            logger.warning(
                "Template not found for %s: %s (skipping)", pkg_key, config
            )
            continue

        for fmt in formats:
            pkg_path = build_package(
                nfpm_config=str(config),
                output_dir=output_dir,
                package_format=fmt,
                version=version,
                arch=arch,
                working_dir=working_dir,
                nfpm_path=nfpm_path,
            )
            generated_packages.append(pkg_path)

    logger.info(
        "Built %d package(s) across %d format(s)",
        len(generated_packages),
        len(formats),
    )
    return generated_packages


def _find_generated_package(
    output_dir: Path, config_stem: str, package_format: str
) -> str:
    """Find the most recently created package file in the output directory.

    Args:
        output_dir: Directory to search.
        config_stem: Stem of the nfpm config (for filtering).
        package_format: "deb" or "rpm".

    Returns:
        Path to the newest matching package file.
    """
    ext = f".{package_format}"
    candidates = sorted(
        output_dir.glob(f"*{ext}"),
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )

    if candidates:
        return str(candidates[0])

    return str(output_dir / f"{config_stem}{ext}")
