"""Assemble the staging directory layout expected by nfpm package definitions.

The nfpm YAML files reference files under a `root/` directory relative to the
package definition. This module creates that directory tree from the build
artifacts and source repository, populating:

- root/usr/bin/              - Binaries and symlinks
- root/etc/clickhouse-*/     - Configuration files
- root/usr/share/            - Bash completions, docs
- root/usr/lib/debug/        - Debug symbol files
"""

import logging
import os
import shutil
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)

# Symlinks that the client package creates (all point to the clickhouse binary)
CLIENT_SYMLINKS = [
    "clickhouse-client",
    "clickhouse-local",
    "clickhouse-benchmark",
    "clickhouse-compressor",
    "clickhouse-format",
    "clickhouse-obfuscator",
    "clickhouse-chdig",
    "ch",
    "chc",
    "chl",
    "chdig",
]

# Symlinks that the server package creates
SERVER_SYMLINKS = [
    "clickhouse-server",
]

# Symlinks for keeper components (within server package)
KEEPER_SYMLINKS = [
    "clickhouse-keeper",
    "clickhouse-keeper-client",
    "clickhouse-keeper-converter",
]


def prepare_staging_directory(
    staging_dir: str,
    stripped_binary: str,
    source_repo: str,
    debug_symbols: Optional[str] = None,
    keeper_debug_symbols: Optional[str] = None,
) -> str:
    """Build the complete staging directory for nfpm packaging.

    Args:
        staging_dir: Root of the staging area to create.
        stripped_binary: Path to the stripped clickhouse binary.
        source_repo: Path to the ClickHouse source repository (for configs).
        debug_symbols: Path to clickhouse.debug file (optional).
        keeper_debug_symbols: Path to clickhouse-keeper.debug file (optional).

    Returns:
        Path to the staging directory.
    """
    staging = Path(staging_dir)
    root = staging / "root"

    logger.info("Preparing staging directory at %s", staging)

    # Create directory structure
    dirs = [
        root / "usr" / "bin",
        root / "etc" / "clickhouse-server",
        root / "etc" / "clickhouse-client",
        root / "etc" / "clickhouse-keeper",
        root / "usr" / "share" / "bash-completion" / "completions",
        root / "usr" / "share" / "clickhouse",
    ]
    for d in dirs:
        d.mkdir(parents=True, exist_ok=True)

    # Copy the stripped binary
    binary_dest = root / "usr" / "bin" / "clickhouse"
    shutil.copy2(stripped_binary, binary_dest)
    binary_dest.chmod(0o755)
    logger.info("Installed binary to %s", binary_dest)

    # Create symlinks for all sub-applications
    all_symlinks = CLIENT_SYMLINKS + SERVER_SYMLINKS + KEEPER_SYMLINKS
    for name in all_symlinks:
        link_path = root / "usr" / "bin" / name
        if link_path.exists() or link_path.is_symlink():
            link_path.unlink()
        os.symlink("clickhouse", link_path)

    # Create clickhouse-extract-from-config (also a symlink to clickhouse)
    extract_link = root / "usr" / "bin" / "clickhouse-extract-from-config"
    if extract_link.exists() or extract_link.is_symlink():
        extract_link.unlink()
    os.symlink("clickhouse", extract_link)

    logger.info("Created %d symlinks in usr/bin/", len(all_symlinks) + 1)

    # Copy configuration files from source repo
    _copy_configs(source_repo, root)

    # Copy debug symbols if available
    if debug_symbols:
        debug_dest = root / "usr" / "lib" / "debug" / "usr" / "bin"
        debug_dest.mkdir(parents=True, exist_ok=True)
        shutil.copy2(debug_symbols, debug_dest / "clickhouse.debug")
        logger.info("Installed debug symbols for clickhouse")

    if keeper_debug_symbols:
        debug_dest = root / "usr" / "lib" / "debug" / "usr" / "bin"
        debug_dest.mkdir(parents=True, exist_ok=True)
        shutil.copy2(
            keeper_debug_symbols, debug_dest / "clickhouse-keeper.debug"
        )
        logger.info("Installed debug symbols for clickhouse-keeper")

    return str(staging)


def _copy_configs(source_repo: str, root: Path) -> None:
    """Copy default configuration files from the ClickHouse source tree.

    Args:
        source_repo: Path to the ClickHouse source repository.
        root: Root of the staging directory.
    """
    repo = Path(source_repo)

    # Server config files
    server_configs = {
        "programs/server/config.xml": root
        / "etc"
        / "clickhouse-server"
        / "config.xml",
        "programs/server/users.xml": root
        / "etc"
        / "clickhouse-server"
        / "users.xml",
    }

    # Client config files
    client_configs = {
        "programs/client/config.xml": root
        / "etc"
        / "clickhouse-client"
        / "config.xml",
    }

    # Keeper config files
    keeper_configs = {
        "programs/keeper/keeper_config.xml": root
        / "etc"
        / "clickhouse-keeper"
        / "keeper_config.xml",
    }

    for src_rel, dest in {
        **server_configs,
        **client_configs,
        **keeper_configs,
    }.items():
        src = repo / src_rel
        if src.exists():
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dest)
            logger.info("Copied config %s -> %s", src_rel, dest)
        else:
            logger.warning("Config file not found: %s (skipping)", src)
