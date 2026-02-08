"""Split debug symbols from the compiled ClickHouse binary.

Replicates the logic from cmake/split_debug_symbols.cmake:
1. Extract debug symbols into a separate .debug file using objcopy
2. Strip the binary (remove debug sections, .comment, .note)
3. Link the stripped binary back to its debug symbols via gnu-debuglink

This produces two outputs:
- A stripped binary suitable for the main distribution package
- A .debug file for the debug symbols package
"""

import logging
import shutil
import subprocess
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)


def find_tool(name: str, configured_path: Optional[str] = None) -> str:
    """Locate a binary tool (objcopy, strip) on the system.

    Args:
        name: Tool name to search for.
        configured_path: Explicit path from configuration. Takes priority.

    Returns:
        Resolved path to the tool.

    Raises:
        FileNotFoundError: If the tool cannot be found.
    """
    if configured_path and Path(configured_path).exists():
        return configured_path

    # Try the configured name/path first (may be on PATH)
    resolved = shutil.which(configured_path or name)
    if resolved:
        return resolved

    # Try common prefixed variants (llvm toolchain)
    for prefix in ("llvm-", ""):
        candidate = shutil.which(f"{prefix}{name}")
        if candidate:
            return candidate

    raise FileNotFoundError(
        f"Could not find '{name}' on PATH. "
        f"Install binutils or llvm and ensure '{name}' is available."
    )


def split_debug_symbols(
    binary_path: str,
    destination_dir: str,
    target_name: str = "clickhouse",
    objcopy_path: Optional[str] = None,
    strip_path: Optional[str] = None,
) -> dict[str, str]:
    """Split debug symbols from a binary into a separate file.

    Mirrors the CMake macro `clickhouse_split_debug_symbols` from
    cmake/split_debug_symbols.cmake.

    Args:
        binary_path: Path to the compiled binary with debug info.
        destination_dir: Root directory for output artifacts.
        target_name: Name for the output files (default: "clickhouse").
        objcopy_path: Path to objcopy tool. Auto-detected if None.
        strip_path: Path to strip tool. Auto-detected if None.

    Returns:
        Dict with keys 'stripped_binary' and 'debug_symbols' pointing
        to the output file paths.

    Raises:
        FileNotFoundError: If binary_path does not exist or tools not found.
        subprocess.CalledProcessError: If any tool invocation fails.
    """
    binary = Path(binary_path)
    if not binary.exists():
        raise FileNotFoundError(f"Binary not found: {binary_path}")

    dest = Path(destination_dir)
    bin_dir = dest / "bin"
    debug_dir = dest / "lib" / "debug" / "bin"

    bin_dir.mkdir(parents=True, exist_ok=True)
    debug_dir.mkdir(parents=True, exist_ok=True)

    objcopy = find_tool("objcopy", objcopy_path)
    strip = find_tool("strip", strip_path)

    stripped_binary = bin_dir / target_name
    debug_file = debug_dir / f"{target_name}.debug"

    logger.info("Extracting debug symbols from %s", binary_path)

    # Step 1: Extract debug symbols into separate file
    subprocess.run(
        [objcopy, "--only-keep-debug", str(binary), str(debug_file)],
        check=True,
    )
    # Set permissions to 0644 for the debug file (matching CMake macro)
    debug_file.chmod(0o644)
    logger.info("Debug symbols written to %s", debug_file)

    # Step 2: Strip the binary
    # Removes debug sections, .comment, and .note per Debian stripping policy
    # Keeps static symbol table for stack traces
    subprocess.run(
        [
            strip,
            "--strip-debug",
            "--remove-section=.comment",
            "--remove-section=.note",
            str(binary),
            "-o",
            str(stripped_binary),
        ],
        check=True,
    )
    logger.info("Stripped binary written to %s", stripped_binary)

    # Step 3: Associate stripped binary with debug symbols via gnu-debuglink
    subprocess.run(
        [
            objcopy,
            "--add-gnu-debuglink",
            str(debug_file),
            str(stripped_binary),
        ],
        check=True,
    )
    logger.info("Debug link added to stripped binary")

    return {
        "stripped_binary": str(stripped_binary),
        "debug_symbols": str(debug_file),
    }


def create_empty_debug_info(
    destination_dir: str,
    binary_name: str = "clickhouse",
) -> str:
    """Create an empty .debug placeholder file for nfpm packaging.

    Mirrors the CMake macro `clickhouse_make_empty_debug_info_for_nfpm`
    from cmake/split_debug_symbols.cmake. Used when debug symbols splitting
    is not enabled but nfpm still expects the file to exist.

    Args:
        destination_dir: Root directory for output artifacts.
        binary_name: Name of the binary (used for the .debug filename).

    Returns:
        Path to the created placeholder .debug file.
    """
    dest = Path(destination_dir)
    debug_dir = dest / "lib" / "debug"
    debug_dir.mkdir(parents=True, exist_ok=True)

    debug_file = debug_dir / f"{binary_name}.debug"
    debug_file.touch()
    logger.info("Created empty debug placeholder at %s", debug_file)

    return str(debug_file)
