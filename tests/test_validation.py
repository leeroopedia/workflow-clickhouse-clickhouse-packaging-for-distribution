"""Tests for package validation utilities."""

from src.validation.package_validator import validate_install_order


def test_install_order_common_static_first():
    packages = [
        "clickhouse-client_24.8.1.1_amd64.deb",
        "clickhouse-server_24.8.1.1_amd64.deb",
        "clickhouse-common-static_24.8.1.1_amd64.deb",
        "clickhouse-common-static-dbg_24.8.1.1_amd64.deb",
    ]
    ordered = validate_install_order(packages)
    assert ordered[0].startswith("clickhouse-common-static_")
    assert ordered[-1].startswith("clickhouse-common-static-dbg")


def test_install_order_handles_empty_list():
    assert validate_install_order([]) == []


def test_install_order_preserves_same_priority():
    packages = [
        "clickhouse-server_24.8.1.1_amd64.deb",
        "clickhouse-client_24.8.1.1_amd64.deb",
    ]
    ordered = validate_install_order(packages)
    assert len(ordered) == 2
