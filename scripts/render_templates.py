#!/usr/bin/env python3
"""
Render nfpm YAML templates with concrete version and architecture values.

Useful for inspecting what nfpm will see before actually building packages.

Usage:
    python scripts/render_templates.py --version 24.8.1.1 --arch amd64
    python scripts/render_templates.py --version 24.8.1.1 --arch arm64 --output-dir output/rendered
    python scripts/render_templates.py --list-vars
    python scripts/render_templates.py --help
"""

import argparse
import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.packages.template_renderer import (
    list_template_variables,
    render_all_templates,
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
        "--templates-dir",
        default=str(
            Path(__file__).resolve().parent.parent / "templates" / "nfpm"
        ),
        help="Directory containing nfpm YAML templates.",
    )
    parser.add_argument(
        "--output-dir",
        default="output/rendered",
        help="Directory for rendered YAML files (default: output/rendered).",
    )
    parser.add_argument(
        "--version",
        default="24.8.1.1",
        help="ClickHouse version string.",
    )
    parser.add_argument(
        "--arch",
        default="amd64",
        help="Target architecture (default: amd64).",
    )
    parser.add_argument(
        "--list-vars",
        action="store_true",
        help="List all variables used in templates and exit.",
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

    templates_dir = Path(args.templates_dir)
    if not templates_dir.exists():
        logger.error("Templates directory not found: %s", templates_dir)
        return 1

    if args.list_vars:
        print("Variables used in nfpm templates:")
        all_vars: set[str] = set()
        for yaml_file in sorted(templates_dir.glob("*.yaml")):
            variables = list_template_variables(str(yaml_file))
            print(f"\n  {yaml_file.name}:")
            for v in variables:
                print(f"    ${{{v}}}")
                all_vars.add(v)
        print(f"\nAll unique variables: {sorted(all_vars)}")
        return 0

    variables = {
        "CLICKHOUSE_VERSION_STRING": args.version,
        "DEB_ARCH": args.arch,
    }

    rendered = render_all_templates(
        templates_dir=str(templates_dir),
        output_dir=args.output_dir,
        variables=variables,
    )

    print(f"Rendered {len(rendered)} template(s) to {args.output_dir}/")
    for f in rendered:
        print(f"  {Path(f).name}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
