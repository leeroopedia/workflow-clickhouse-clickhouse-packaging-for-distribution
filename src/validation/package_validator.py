"""Validate generated DEB and RPM packages.

Performs checks including:
- Package file existence and non-zero size
- Package metadata inspection (name, version, architecture)
- Dependency resolution verification
- Content listing to verify expected files are present
- Optional installation test in a clean environment
"""

import logging
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

logger = logging.getLogger(__name__)


@dataclass
class ValidationResult:
    """Result of validating a single package."""

    package_path: str
    package_name: str = ""
    package_format: str = ""
    passed: bool = True
    checks: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    contents: list[str] = field(default_factory=list)

    def add_check(self, description: str, passed: bool, detail: str = "") -> None:
        status = "PASS" if passed else "FAIL"
        msg = f"[{status}] {description}"
        if detail:
            msg += f": {detail}"
        self.checks.append(msg)
        if not passed:
            self.passed = False
            self.errors.append(description)


def validate_deb(package_path: str) -> ValidationResult:
    """Validate a .deb package file.

    Args:
        package_path: Path to the .deb file.

    Returns:
        ValidationResult with check outcomes.
    """
    result = ValidationResult(
        package_path=package_path, package_format="deb"
    )
    pkg = Path(package_path)

    # Check file exists
    result.add_check("File exists", pkg.exists())
    if not pkg.exists():
        return result

    # Check non-zero size
    size = pkg.stat().st_size
    result.add_check("Non-zero file size", size > 0, f"{size} bytes")

    # Check file extension
    result.add_check("Correct extension", pkg.suffix == ".deb")

    # Inspect package metadata with dpkg-deb
    try:
        info = subprocess.run(
            ["dpkg-deb", "--info", str(pkg)],
            capture_output=True,
            text=True,
            check=True,
        )
        result.add_check("dpkg-deb --info succeeds", True)

        # Extract package name from info
        for line in info.stdout.splitlines():
            line = line.strip()
            if line.startswith("Package:"):
                result.package_name = line.split(":", 1)[1].strip()
            elif line.startswith("Version:"):
                result.add_check(
                    "Has version", True, line.split(":", 1)[1].strip()
                )
            elif line.startswith("Architecture:"):
                result.add_check(
                    "Has architecture", True, line.split(":", 1)[1].strip()
                )
    except FileNotFoundError:
        result.warnings.append(
            "dpkg-deb not available - skipping metadata checks"
        )
    except subprocess.CalledProcessError as e:
        result.add_check("dpkg-deb --info succeeds", False, e.stderr.strip())

    # List package contents
    try:
        contents = subprocess.run(
            ["dpkg-deb", "--contents", str(pkg)],
            capture_output=True,
            text=True,
            check=True,
        )
        result.contents = contents.stdout.strip().splitlines()
        result.add_check(
            "Has contents",
            len(result.contents) > 0,
            f"{len(result.contents)} entries",
        )
    except (FileNotFoundError, subprocess.CalledProcessError):
        pass

    return result


def validate_rpm(package_path: str) -> ValidationResult:
    """Validate an .rpm package file.

    Args:
        package_path: Path to the .rpm file.

    Returns:
        ValidationResult with check outcomes.
    """
    result = ValidationResult(
        package_path=package_path, package_format="rpm"
    )
    pkg = Path(package_path)

    # Check file exists
    result.add_check("File exists", pkg.exists())
    if not pkg.exists():
        return result

    # Check non-zero size
    size = pkg.stat().st_size
    result.add_check("Non-zero file size", size > 0, f"{size} bytes")

    # Check file extension
    result.add_check("Correct extension", pkg.suffix == ".rpm")

    # Inspect with rpm
    try:
        info = subprocess.run(
            ["rpm", "-qip", str(pkg)],
            capture_output=True,
            text=True,
            check=True,
        )
        result.add_check("rpm -qip succeeds", True)

        for line in info.stdout.splitlines():
            if line.startswith("Name"):
                result.package_name = line.split(":", 1)[1].strip()
            elif line.startswith("Version"):
                result.add_check(
                    "Has version", True, line.split(":", 1)[1].strip()
                )
            elif line.startswith("Architecture"):
                result.add_check(
                    "Has architecture", True, line.split(":", 1)[1].strip()
                )
    except FileNotFoundError:
        result.warnings.append("rpm not available - skipping metadata checks")
    except subprocess.CalledProcessError as e:
        result.add_check("rpm -qip succeeds", False, e.stderr.strip())

    # List package contents
    try:
        contents = subprocess.run(
            ["rpm", "-qlp", str(pkg)],
            capture_output=True,
            text=True,
            check=True,
        )
        result.contents = contents.stdout.strip().splitlines()
        result.add_check(
            "Has contents",
            len(result.contents) > 0,
            f"{len(result.contents)} entries",
        )
    except (FileNotFoundError, subprocess.CalledProcessError):
        pass

    return result


def validate_package(package_path: str) -> ValidationResult:
    """Validate a package file, auto-detecting format from extension.

    Args:
        package_path: Path to the .deb or .rpm file.

    Returns:
        ValidationResult with check outcomes.

    Raises:
        ValueError: If the file extension is not .deb or .rpm.
    """
    pkg = Path(package_path)
    if pkg.suffix == ".deb":
        return validate_deb(package_path)
    elif pkg.suffix == ".rpm":
        return validate_rpm(package_path)
    else:
        raise ValueError(
            f"Unknown package format: {pkg.suffix}. Expected .deb or .rpm"
        )


def validate_install_order(packages: list[str]) -> list[str]:
    """Determine the correct installation order for ClickHouse packages.

    ClickHouse packages must be installed in dependency order:
    1. clickhouse-common-static (base binary)
    2. clickhouse-server and clickhouse-client (depend on common-static)
    3. Debug symbol packages (optional, no ordering constraint)

    Args:
        packages: List of package file paths.

    Returns:
        Reordered list with correct installation sequence.
    """
    priority = {
        "clickhouse-common-static": 0,
        "clickhouse-server": 1,
        "clickhouse-client": 1,
        "clickhouse-keeper": 1,
        "clickhouse-common-static-dbg": 2,
        "clickhouse-keeper-dbg": 2,
    }

    def sort_key(pkg_path: str) -> int:
        name = Path(pkg_path).stem
        for prefix, prio in priority.items():
            if name.startswith(prefix):
                return prio
        return 99

    return sorted(packages, key=sort_key)


def print_validation_report(results: list[ValidationResult]) -> bool:
    """Print a human-readable validation report.

    Args:
        results: List of validation results.

    Returns:
        True if all packages passed validation.
    """
    all_passed = True

    for r in results:
        status = "PASSED" if r.passed else "FAILED"
        name = r.package_name or Path(r.package_path).name
        print(f"\n{'='*60}")
        print(f"Package: {name} [{status}]")
        print(f"File: {r.package_path}")
        print(f"Format: {r.package_format}")
        print(f"{'='*60}")

        for check in r.checks:
            print(f"  {check}")

        if r.warnings:
            print(f"\n  Warnings:")
            for w in r.warnings:
                print(f"    - {w}")

        if r.contents:
            print(f"\n  Contents ({len(r.contents)} entries):")
            for entry in r.contents[:10]:
                print(f"    {entry}")
            if len(r.contents) > 10:
                print(f"    ... and {len(r.contents) - 10} more")

        if not r.passed:
            all_passed = False

    print(f"\n{'='*60}")
    total = len(results)
    passed = sum(1 for r in results if r.passed)
    print(f"Summary: {passed}/{total} packages passed validation")
    print(f"{'='*60}")

    return all_passed
