"""Tests for nfpm template rendering."""

import tempfile
from pathlib import Path

from src.packages.template_renderer import (
    list_template_variables,
    render_template,
)

SAMPLE_TEMPLATE = """\
name: "clickhouse-test"
version: "${CLICKHOUSE_VERSION_STRING}"
arch: "${DEB_ARCH}"
"""


def test_render_template_substitutes_variables():
    with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
        f.write(SAMPLE_TEMPLATE)
        f.flush()
        template_path = f.name

    with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
        output_path = f.name

    render_template(
        template_path,
        output_path,
        variables={"CLICKHOUSE_VERSION_STRING": "24.8.1.1", "DEB_ARCH": "amd64"},
    )

    rendered = Path(output_path).read_text()
    assert 'version: "24.8.1.1"' in rendered
    assert 'arch: "amd64"' in rendered
    assert "${" not in rendered


def test_list_template_variables():
    with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
        f.write(SAMPLE_TEMPLATE)
        f.flush()
        template_path = f.name

    variables = list_template_variables(template_path)
    assert "CLICKHOUSE_VERSION_STRING" in variables
    assert "DEB_ARCH" in variables
    assert len(variables) == 2
