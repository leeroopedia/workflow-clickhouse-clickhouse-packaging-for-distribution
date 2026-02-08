"""Tests for staging directory preparation."""

import tempfile
from pathlib import Path

from src.artifacts.staging import CLIENT_SYMLINKS, KEEPER_SYMLINKS, SERVER_SYMLINKS


def test_symlink_lists_are_non_empty():
    assert len(CLIENT_SYMLINKS) > 0
    assert len(SERVER_SYMLINKS) > 0
    assert len(KEEPER_SYMLINKS) > 0


def test_client_symlinks_contain_expected_names():
    assert "clickhouse-client" in CLIENT_SYMLINKS
    assert "clickhouse-local" in CLIENT_SYMLINKS
    assert "clickhouse-benchmark" in CLIENT_SYMLINKS
    assert "ch" in CLIENT_SYMLINKS


def test_server_symlinks_contain_expected_names():
    assert "clickhouse-server" in SERVER_SYMLINKS


def test_keeper_symlinks_contain_expected_names():
    assert "clickhouse-keeper" in KEEPER_SYMLINKS
    assert "clickhouse-keeper-client" in KEEPER_SYMLINKS
    assert "clickhouse-keeper-converter" in KEEPER_SYMLINKS
