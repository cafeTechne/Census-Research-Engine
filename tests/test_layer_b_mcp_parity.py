# SPDX-License-Identifier: AGPL-3.0-or-later
"""Round 281: Layer B MCP schema, signature, docstring, and isolation parity validator."""
from __future__ import annotations

import ast
import inspect
from pathlib import Path

from layer_b_openscholar import mcp_server


def test_layer_b_mcp_tool_registry_parity_and_docstrings():
    registry = mcp_server._TOOL_REGISTRY
    names = mcp_server.list_tool_names()
    assert len(registry) >= 26
    assert names == [name for name, _ in registry]
    assert len(set(names)) == len(names), "duplicate Layer B MCP tool names detected"

    for name, fn in registry:
        assert callable(fn), f"{name} handler is not callable"
        doc = (inspect.getdoc(fn) or "").strip()
        assert len(doc) >= 15, f"{name} is missing a descriptive docstring"
        sig = inspect.signature(fn)
        assert sig.return_annotation is not inspect.Signature.empty, (
            f"{name} is missing a return type annotation"
        )
        for p_name, param in sig.parameters.items():
            assert param.annotation is not inspect.Parameter.empty, (
                f"{name}.{p_name} is missing a parameter type annotation"
            )


def test_layer_b_mcp_server_instantiates_and_has_zero_census_imports():
    src = Path(mcp_server.__file__).read_text(encoding="utf-8")
    tree = ast.parse(src)
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                assert not alias.name.startswith("census"), f"forbidden import: {alias.name}"
        elif isinstance(node, ast.ImportFrom) and node.module:
            assert not node.module.startswith("census"), f"forbidden import: {node.module}"

    server = mcp_server.create_server()
    assert server is not None
