#!/usr/bin/env python3
"""
Build ClickHouse distribution packages (DEB/RPM).

End-to-end pipeline that:
1. Splits debug symbols from the compiled binary
2. Assembles a staging directory with all package artifacts
3. Generates DEB and/or RPM packages using nfpm
4. Validates the generated packages

Usage:
    python scripts/build_packages.py --binary build/programs/clickhouse
    python scripts/build_packages.py --binary build/programs/clickhouse --format deb --arch amd64
    python scripts/build_packages.py --config config/packaging.yaml
    python scripts/build_packages.py --help
"""

import argparse
import logging
import sys
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.artifacts.debug_symbols import create_empty_debug_info, split_debug_symbols
from src.artifacts.staging import prepare_staging_directory
from src.packages.nfpm_builder import build_all_packages
from src.validation.package_validator import (
    print_validation_report,
    validate_package,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger(__name__)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--binary",
        required=True,
        help="Path to the compiled ClickHouse binary.",
    )
    parser.add_argument(
        "--version",
        default="24.8.1.1",
        help="ClickHouse version string (default: 24.8.1.1).",
    )
    parser.add_argument(
        "--arch",
        default="amd64",
        help="Target architecture: amd64, arm64 (default: amd64).",
    )
    parser.add_argument(
        "--format",
        nargs="+",
        default=["deb"],
        choices=["deb", "rpm"],
        help="Package formats to build (default: deb).",
    )
    parser.add_argument(
        "--output-dir",
        default="output/packages",
        help="Directory for generated packages (default: output/packages).",
    )
    parser.add_argument(
        "--staging-dir",
        default="output/staging",
        help="Staging directory for artifacts (default: output/staging).",
    )
    parser.add_argument(
        "--templates-dir",
        default=str(
            Path(__file__).resolve().parent.parent / "templates" / "nfpm"
        ),
        help="Directory containing nfpm YAML templates.",
    )
    parser.add_argument(
        "--source-repo",
        default=None,
        help="Path to ClickHouse source repo (for config files). "
        "If not provided, config files are not included.",
    )
    parser.add_argument(
        "--no-split-debug",
        action="store_true",
        help="Skip debug symbol splitting (create empty placeholders).",
    )
    parser.add_argument(
        "--no-validate",
        action="store_true",
        help="Skip package validation after building.",
    )
    parser.add_argument(
        "--skip-packages",
        nargs="*",
        default=[],
        help="Package keys to skip (e.g., keeper common_static_dbg).",
    )
    parser.add_argument(
        "--nfpm-path",
        default="nfpm",
        help="Path to the nfpm binary (default: nfpm).",
    )
    parser.add_argument(
        "--objcopy-path",
        default=None,
        help="Path to objcopy (auto-detected if not set).",
    )
    parser.add_argument(
        "--strip-path",
        default=None,
        help="Path to strip (auto-detected if not set).",
    )
    parser.add_argument(
        "--verbose",
        "-v",
        action="store_true",
        help="Enable debug logging.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()

    if args.verbose:
        logging.getLogger().setLevel(logging.DEBUG)

    binary = Path(args.binary)
    if not binary.exists():
        logger.error("Binary not found: %s", args.binary)
        return 1

    # Step 1: Split debug symbols
    logger.info("Step 1/4: Preparing debug symbols")
    staging = Path(args.staging_dir)

    if args.no_split_debug:
        logger.info("Debug symbol splitting disabled, creating placeholders")
        create_empty_debug_info(str(staging), "clickhouse")
        create_empty_debug_info(str(staging), "clickhouse-keeper")
        stripped_binary = str(binary)
        debug_symbols = None
        keeper_debug = None
    else:
        result = split_debug_symbols(
            binary_path=str(binary),
            destination_dir=str(staging),
            target_name="clickhouse",
            objcopy_path=args.objcopy_path,
            strip_path=args.strip_path,
        )
        stripped_binary = result["stripped_binary"]
        debug_symbols = result["debug_symbols"]
        keeper_debug = None  # Keeper shares the clickhouse binary

    # Step 2: Prepare staging directory
    logger.info("Step 2/4: Assembling staging directory")
    prepare_staging_directory(
        staging_dir=str(staging),
        stripped_binary=stripped_binary,
        source_repo=args.source_repo or ".",
        debug_symbols=debug_symbols,
        keeper_debug_symbols=keeper_debug,
    )

    # Step 3: Build packages
    logger.info("Step 3/4: Building packages")
    enabled = {
        "common_static": True,
        "server": True,
        "client": True,
        "keeper": False,
        "common_static_dbg": True,
        "keeper_dbg": True,
    }
    for skip in args.skip_packages:
        if skip in enabled:
            enabled[skip] = False

    packages = build_all_packages(
        templates_dir=args.templates_dir,
        output_dir=args.output_dir,
        formats=args.format,
        version=args.version,
        arch=args.arch,
        enabled_packages=enabled,
        working_dir=str(staging),
        nfpm_path=args.nfpm_path,
    )

    logger.info("Built %d package(s)", len(packages))
    for pkg in packages:
        logger.info("  %s", pkg)

    # Step 4: Validate packages
    if not args.no_validate and packages:
        logger.info("Step 4/4: Validating packages")
        results = [validate_package(p) for p in packages]
        all_ok = print_validation_report(results)
        if not all_ok:
            logger.warning("Some packages failed validation")
            return 1
    else:
        logger.info("Step 4/4: Validation skipped")

    logger.info("Packaging complete. Output: %s", args.output_dir)
    return 0


if __name__ == "__main__":
    sys.exit(main())
