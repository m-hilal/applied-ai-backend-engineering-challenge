"""Resolve {{ node_name.output_key }} templates in node config/inputs."""

import re
from typing import Any


TEMPLATE_PATTERN = re.compile(r"\{\{\s*([a-zA-Z0-9_]+)\.([a-zA-Z0-9_.]+)\s*\}\}")


def resolve_templates(
    value: Any,
    parent_outputs: dict[str, dict[str, Any]],
) -> Any:
    """
    Recursively resolve {{ node_id.key }} templates in strings, dicts, and lists.

    Args:
        value: Config value (string, dict, list, or primitive)
        parent_outputs: Map of node_id -> { output_key: value }

    Returns:
        Value with templates resolved
    """
    if isinstance(value, str):
        return _resolve_string(value, parent_outputs)
    if isinstance(value, dict):
        return {k: resolve_templates(v, parent_outputs) for k, v in value.items()}
    if isinstance(value, list):
        return [resolve_templates(item, parent_outputs) for item in value]
    return value


def _resolve_string(text: str, parent_outputs: dict[str, dict[str, Any]]) -> str:
    """Replace {{ node_id.key }} with actual values."""

    def replacer(match: re.Match[str]) -> str:
        node_id = match.group(1)
        key_path = match.group(2)
        if node_id not in parent_outputs:
            return match.group(0)  # Leave unresolved if parent not available
        outputs = parent_outputs[node_id]
        try:
            val = _get_nested(outputs, key_path.split("."))
            return str(val) if val is not None else ""
        except (KeyError, TypeError):
            return match.group(0)

    return TEMPLATE_PATTERN.sub(replacer, text)


def _get_nested(d: dict[str, Any], keys: list[str]) -> Any:
    """Get nested value by key path."""
    for k in keys:
        d = d[k]
    return d
