from __future__ import annotations

import json
import pytest

from sipl_toolkit.visualizer import visualize_source

SAMPLE_SRC = "begin X := 1; while X < 3 do if X = 1 then X := X + 1 else skip end"


@pytest.mark.parametrize("tree_type", ["ast", "cst"])
def test_visualize_all_formats(tree_type: str) -> None:
    txt = visualize_source(SAMPLE_SRC, tree_type=tree_type, fmt="text")
    assert "└──" in txt or "├──" in txt

    raw_json = visualize_source(SAMPLE_SRC, tree_type=tree_type, fmt="json")
    parsed = json.loads(raw_json)
    assert "id" in parsed and "children" in parsed

    dot = visualize_source(SAMPLE_SRC, tree_type=tree_type, fmt="dot")
    assert dot.startswith("digraph ")
    assert "->" in dot

    svg = visualize_source(SAMPLE_SRC, tree_type=tree_type, fmt="svg")
    assert svg.startswith("<svg ")
    assert "</svg>" in svg

    html_doc = visualize_source(SAMPLE_SRC, tree_type=tree_type, fmt="html")
    assert "<!DOCTYPE html>" in html_doc
    assert "<svg " in html_doc


def test_visualize_invalid_arguments() -> None:
    with pytest.raises(ValueError):
        visualize_source(SAMPLE_SRC, tree_type="unknown", fmt="text")

    with pytest.raises(ValueError):
        visualize_source(SAMPLE_SRC, tree_type="ast", fmt="pdf")