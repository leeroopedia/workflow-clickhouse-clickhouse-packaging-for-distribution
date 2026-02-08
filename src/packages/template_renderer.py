"""Render nfpm YAML templates with version and architecture variables.

The ClickHouse nfpm YAML definitions use environment variable placeholders
(e.g., ${CLICKHOUSE_VERSION_STRING}, ${DEB_ARCH}) that nfpm resolves at
build time. This module can also pre-render templates to produce concrete
YAML files, which is useful for inspection and validation before building.
"""

import logging
import os
import re
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)

# Pattern matching ${VAR_NAME} placeholders in nfpm YAML
ENV_VAR_PATTERN = re.compile(r"\$\{(\w+)\}")


def render_template(
    template_path: str,
    output_path: str,
    variables: Optional[dict[str, str]] = None,
) -> str:
    """Render a single nfpm YAML template by substituting variables.

    Args:
        template_path: Path to the source YAML template.
        output_path: Path where the rendered YAML will be written.
        variables: Dict of variable name -> value. Falls back to
            environment variables for any not provided.

    Returns:
        Path to the rendered output file.
    """
    variables = variables or {}

    content = Path(template_path).read_text()

    def replace_var(match: re.Match) -> str:
        var_name = match.group(1)
        if var_name in variables:
            return variables[var_name]
        env_val = os.environ.get(var_name)
        if env_val is not None:
            return env_val
        logger.warning(
            "Unresolved variable ${%s} in %s", var_name, template_path
        )
        return match.group(0)

    rendered = ENV_VAR_PATTERN.sub(replace_var, content)

    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(rendered)

    logger.info("Rendered template %s -> %s", template_path, output_path)
    return str(out)


def render_all_templates(
    templates_dir: str,
    output_dir: str,
    variables: Optional[dict[str, str]] = None,
) -> list[str]:
    """Render all YAML templates in a directory.

    Args:
        templates_dir: Directory containing .yaml template files.
        output_dir: Directory for rendered output files.
        variables: Variable substitutions to apply.

    Returns:
        List of paths to rendered files.
    """
    rendered = []
    templates = Path(templates_dir)

    for yaml_file in sorted(templates.glob("*.yaml")):
        out_path = Path(output_dir) / yaml_file.name
        render_template(str(yaml_file), str(out_path), variables)
        rendered.append(str(out_path))

    logger.info("Rendered %d template(s)", len(rendered))
    return rendered


def list_template_variables(template_path: str) -> list[str]:
    """Extract all variable names referenced in a template.

    Args:
        template_path: Path to the YAML template.

    Returns:
        Sorted list of unique variable names found.
    """
    content = Path(template_path).read_text()
    variables = sorted(set(ENV_VAR_PATTERN.findall(content)))
    return variables
