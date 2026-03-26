"""Tests for template resolution {{ node_id.key }}."""

from src.template_resolver import resolve_templates


def test_resolve_simple_string() -> None:
    parent_outputs = {"node_a": {"result": "hello"}}
    result = resolve_templates("Value: {{ node_a.result }}", parent_outputs)
    assert result == "Value: hello"


def test_resolve_nested_key() -> None:
    parent_outputs = {"node_a": {"data": {"nested": 42}}}
    result = resolve_templates("Count: {{ node_a.data.nested }}", parent_outputs)
    assert result == "Count: 42"


def test_resolve_dict() -> None:
    parent_outputs = {"input": {"url": "http://example.com"}}
    config = {"url": "{{ input.url }}/path"}
    result = resolve_templates(config, parent_outputs)
    assert result == {"url": "http://example.com/path"}


def test_unresolved_left_as_is() -> None:
    parent_outputs = {}
    result = resolve_templates("{{ missing.output }}", parent_outputs)
    assert result == "{{ missing.output }}"


def test_no_templates_unchanged() -> None:
    result = resolve_templates("plain text", {})
    assert result == "plain text"
