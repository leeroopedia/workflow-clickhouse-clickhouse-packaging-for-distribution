#!/usr/bin/env python3
"""
Validate ClickHouse distribution packages.

Inspects DEB/RPM packages for correctness: metadata, contents,
dependencies, and installation order.

Usage:
    python scripts/validate_packages.py output/packages/*.deb
    python scripts/validate_packages.py output/packages/*.rpm --verbose
    python scripts/validate_packages.py --help
"""

import argparse
import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.validation.package_validator import (
    print_validation_report,
    validate_install_order,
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
        "packages",
        nargs="+",
        help="Paths to .deb or .rpm package files to validate.",
    )
    parser.add_argument(
        "--show-install-order",
        action="store_true",
        help="Print the recommended installation order.",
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

    # Validate each package
    results = []
    for pkg_path in args.packages:
        if not Path(pkg_path).exists():
            logger.error("File not found: %s", pkg_path)
            continue
        try:
            result = validate_package(pkg_path)
            results.append(result)
        except ValueError as e:
            logger.error("%s", e)

    if not results:
        logger.error("No valid packages to validate")
        return 1

    all_ok = print_validation_report(results)

    if args.show_install_order:
        ordered = validate_install_order(args.packages)
        print("\nRecommended installation order:")
        for i, pkg in enumerate(ordered, 1):
            print(f"  {i}. {Path(pkg).name}")

    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())
