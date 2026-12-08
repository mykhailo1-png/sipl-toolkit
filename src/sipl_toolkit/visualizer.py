from __future__ import annotations

from dataclasses import dataclass, field
import html
import json
from typing import Any

from lark import Token, Tree

from sipl_toolkit.ast import (
    AssignStmt,
    ASTNode,
    BinOp,
    BlockStmt,
    BoolLit,
    CompareOp,
    IfStmt,
    IntLit,
    LogicOp,
    NotOp,
    Program,
    SeqStmt,
    SkipStmt,
    SourceSpan,
    UnaryOp,
    VarRef,
    WhileStmt,
)
from sipl_toolkit.parser import parse_to_ast, parse_to_cst


@dataclass
class _VisNode:
    node_id: str
    label: str
    subtitle: str = ""
    category: str = "default"
    span: SourceSpan | None = None
    children: list[_VisNode] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.node_id,
            "label": self.label,
            "subtitle": self.subtitle,
            "category": self.category,
            "span": (
                {
                    "line": self.span.line,
                    "column": self.span.column,
                    "end_line": self.span.end_line,
                    "end_column": self.span.end_column,
                }
                if self.span
                else None
            ),
            "children": [c.to_dict() for c in self.children],
        }


class _IDGen:
    def __init__(self) -> None:
        self._counter = 0

    def next(self, prefix: str = "n") -> str:
        self._counter += 1
        return f"{prefix}{self._counter}"


def _build_cst_vis(node: Tree[Token] | Token, ids: _IDGen) -> _VisNode:
    if isinstance(node, Token):
        span = None
        if node.line is not None and node.column is not None:
            span = SourceSpan(
                line=int(node.line),
                column=int(node.column),
                end_line=int(node.end_line or node.line),
                end_column=int(node.end_column or node.column),
            )
        return _VisNode(
            node_id=ids.next("tok"),
            label=str(node.type),
            subtitle=repr(str(node)),
            category="token",
            span=span,
        )

    span = None
    meta = getattr(node, "meta", None)
    if meta is not None and not getattr(meta, "empty", True):
        line = getattr(meta, "line", None)
        col = getattr(meta, "column", None)
        if line is not None and col is not None:
            span = SourceSpan(
                line=int(line),
                column=int(col),
                end_line=int(getattr(meta, "end_line", line)),
                end_column=int(getattr(meta, "end_column", col)),
            )

    children = [_build_cst_vis(child, ids) for child in node.children]
    return _VisNode(
        node_id=ids.next("cst"),
        label=str(node.data),
        subtitle=f"{len(children)} child(ren)",
        category="rule",
        span=span,
        children=children,
    )


def _build_ast_vis(node: ASTNode, ids: _IDGen) -> _VisNode:
    nid = ids.next("ast")

    if isinstance(node, Program):
        return _VisNode(nid, "Program", "root", "program", node.span, [_build_ast_vis(node.body, ids)])
    if isinstance(node, SkipStmt):
        return _VisNode(nid, "SkipStmt", "skip", "stmt", node.span)
    if isinstance(node, AssignStmt):
        return _VisNode(
            nid,
            "AssignStmt",
            f"{node.name} :=",
            "stmt",
            node.span,
            [_build_ast_vis(node.expr, ids)],
        )
    if isinstance(node, SeqStmt):
        return _VisNode(
            nid,
            "SeqStmt",
            f"{len(node.statements)} stmts",
            "stmt",
            node.span,
            [_build_ast_vis(s, ids) for s in node.statements],
        )
    if isinstance(node, IfStmt):
        return _VisNode(
            nid,
            "IfStmt",
            "if / then / else",
            "stmt",
            node.span,
            [
                _build_ast_vis(node.condition, ids),
                _build_ast_vis(node.then_branch, ids),
                _build_ast_vis(node.else_branch, ids),
            ],
        )
    if isinstance(node, WhileStmt):
        return _VisNode(
            nid,
            "WhileStmt",
            "while / do",
            "stmt",
            node.span,
            [_build_ast_vis(node.condition, ids), _build_ast_vis(node.body, ids)],
        )
    if isinstance(node, BlockStmt):
        return _VisNode(nid, "BlockStmt", "begin ... end", "stmt", node.span, [_build_ast_vis(node.body, ids)])
    if isinstance(node, IntLit):
        return _VisNode(nid, "IntLit", str(node.value), "expr", node.span)
    if isinstance(node, VarRef):
        return _VisNode(nid, "VarRef", node.name, "expr", node.span)
    if isinstance(node, UnaryOp):
        return _VisNode(nid, "UnaryOp", f"op: {node.op}", "expr", node.span, [_build_ast_vis(node.operand, ids)])
    if isinstance(node, BinOp):
        return _VisNode(
            nid,
            "BinOp",
            f"op: {node.op}",
            "expr",
            node.span,
            [_build_ast_vis(node.left, ids), _build_ast_vis(node.right, ids)],
        )
    if isinstance(node, BoolLit):
        return _VisNode(nid, "BoolLit", str(node.value).lower(), "bool", node.span)
    if isinstance(node, NotOp):
        return _VisNode(nid, "NotOp", "not", "bool", node.span, [_build_ast_vis(node.operand, ids)])
    if isinstance(node, LogicOp):
        return _VisNode(
            nid,
            "LogicOp",
            f"op: {node.op}",
            "bool",
            node.span,
            [_build_ast_vis(node.left, ids), _build_ast_vis(node.right, ids)],
        )
    if isinstance(node, CompareOp):
        return _VisNode(
            nid,
            "CompareOp",
            f"op: {node.op}",
            "bool",
            node.span,
            [_build_ast_vis(node.left, ids), _build_ast_vis(node.right, ids)],
        )

    return _VisNode(nid, type(node).__name__, "", "default", node.span)


def _render_text(root: _VisNode) -> str:
    lines: list[str] = []

    def walk(node: _VisNode, prefix: str, is_last: bool, is_root: bool) -> None:
        connector = "" if is_root else ("└── " if is_last else "├── ")
        sub = f" [{node.subtitle}]" if node.subtitle else ""
        loc = f" @L{node.span.line}:{node.span.column}" if node.span else ""
        lines.append(f"{prefix}{connector}{node.label}{sub}{loc}")
        child_prefix = "" if is_root else prefix + ("    " if is_last else "│   ")
        for idx, child in enumerate(node.children):
            walk(child, child_prefix, idx == len(node.children) - 1, False)

    walk(root, "", True, True)
    return "\n".join(lines)


def _render_dot(root: _VisNode, graph_name: str) -> str:
    palette = {
        "program": "#DCEBFF",
        "stmt": "#E3F5E1",
        "expr": "#FFF3D6",
        "bool": "#F3E5F5",
        "rule": "#E8EEF5",
        "token": "#FFF8E1",
        "default": "#F5F5F5",
    }
    lines = [
        f"digraph {graph_name} {{",
        '  rankdir=TB;',
        '  node [shape=box, style="rounded,filled", fontname="Segoe UI,Arial", fontsize=11];',
        '  edge [color="#64748B"];',
    ]

    def walk(node: _VisNode) -> None:
        fill = palette.get(node.category, "#F5F5F5")
        lbl = node.label.replace('"', '\\"')
        if node.subtitle:
            sub = node.subtitle.replace('"', '\\"')
            lbl = f"{lbl}\\n{sub}"
        lines.append(f'  {node.node_id} [label="{lbl}", fillcolor="{fill}"];')
        for child in node.children:
            lines.append(f"  {node.node_id} -> {child.node_id};")
            walk(child)

    walk(root)
    lines.append("}")
    return "\n".join(lines)


def _render_svg(root: _VisNode) -> str:
    node_w = 148
    node_h = 48
    h_gap = 20
    v_gap = 46
    margin = 24

    widths: dict[str, int] = {}
    coords: dict[str, tuple[float, float]] = {}

    def measure(node: _VisNode) -> int:
        if not node.children:
            widths[node.node_id] = node_w
            return node_w
        child_total = sum(measure(c) for c in node.children) + h_gap * (len(node.children) - 1)
        w = max(node_w, child_total)
        widths[node.node_id] = w
        return w

    def place(node: _VisNode, left_x: float, depth: int) -> float:
        y = float(margin + depth * (node_h + v_gap))
        if not node.children:
            cx = left_x + node_w / 2.0
            coords[node.node_id] = (cx, y)
            return cx

        child_total = sum(widths[c.node_id] for c in node.children) + h_gap * (len(node.children) - 1)
        cur_x = left_x + (widths[node.node_id] - child_total) / 2.0
        child_centers: list[float] = []
        for child in node.children:
            c_cx = place(child, cur_x, depth + 1)
            child_centers.append(c_cx)
            cur_x += widths[child.node_id] + h_gap

        cx = (child_centers[0] + child_centers[-1]) / 2.0
        coords[node.node_id] = (cx, y)
        return cx

    total_w = measure(root) + margin * 2
    place(root, float(margin), 0)
    max_y = max(y for _, y in coords.values())
    total_h = int(max_y + node_h + margin)

    colors = {
        "program": ("#DBEAFE", "#2563EB"),
        "stmt": ("#DCFCE7", "#16A34A"),
        "expr": ("#FEF3C7", "#D97706"),
        "bool": ("#F3E8FF", "#9333EA"),
        "rule": ("#E2E8F0", "#475569"),
        "token": ("#FEF9C3", "#CA8A04"),
        "default": ("#F1F5F9", "#64748B"),
    }

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{total_w}" height="{total_h}" '
        f'viewBox="0 0 {total_w} {total_h}" style="font-family: Segoe UI, Arial, sans-serif;">',
        "<defs>",
        '  <style>',
        "    .tree-node { cursor: pointer; transition: opacity 0.15s; }",
        "    .tree-node:hover { opacity: 0.85; }",
        "    .node-title { font-size: 12px; font-weight: 700; fill: #0F172A; }",
        "    .node-sub { font-size: 11px; fill: #334155; }",
        "  </style>",
        "</defs>",
    ]

    def draw_edges(node: _VisNode) -> None:
        px, py = coords[node.node_id]
        y1 = py + node_h
        for child in node.children:
            cx, cy = coords[child.node_id]
            mid_y = (y1 + cy) / 2.0
            parts.append(
                f'<path d="M {px:.1f} {y1:.1f} C {px:.1f} {mid_y:.1f}, {cx:.1f} {mid_y:.1f}, {cx:.1f} {cy:.1f}" '
                f'fill="none" stroke="#94A3B8" stroke-width="1.6"/>'
            )
            draw_edges(child)

    def draw_nodes(node: _VisNode) -> None:
        cx, y = coords[node.node_id]
        x = cx - node_w / 2.0
        fill, stroke = colors.get(node.category, ("#F1F5F9", "#64748B"))
        span_str = (
            f"line {node.span.line}:{node.span.column} - {node.span.end_line}:{node.span.end_column}"
            if node.span
            else "n/a"
        )
        title_esc = html.escape(node.label, quote=True)
        sub_display = node.subtitle if len(node.subtitle) <= 20 else node.subtitle[:17] + "..."
        sub_esc = html.escape(sub_display, quote=True)
        full_sub_esc = html.escape(node.subtitle, quote=True)

        parts.append(
            f'<g class="tree-node" data-id="{node.node_id}" data-label="{title_esc}" '
            f'data-sub="{full_sub_esc}" data-span="{html.escape(span_str, quote=True)}">'
        )
        parts.append(
            f'  <rect x="{x:.1f}" y="{y:.1f}" width="{node_w}" height="{node_h}" rx="8" '
            f'fill="{fill}" stroke="{stroke}" stroke-width="1.6"/>'
        )
        if node.subtitle:
            parts.append(
                f'  <text x="{cx:.1f}" y="{y + 20:.1f}" text-anchor="middle" class="node-title">{title_esc}</text>'
            )
            parts.append(
                f'  <text x="{cx:.1f}" y="{y + 37:.1f}" text-anchor="middle" class="node-sub">{sub_esc}</text>'
            )
        else:
            parts.append(
                f'  <text x="{cx:.1f}" y="{y + 28:.1f}" text-anchor="middle" class="node-title">{title_esc}</text>'
            )
        parts.append("</g>")
        for child in node.children:
            draw_nodes(child)

    draw_edges(root)
    draw_nodes(root)
    parts.append("</svg>")
    return "\n".join(parts)


def _render_html(root: _VisNode, tree_kind: str, source: str) -> str:
    svg_markup = _render_svg(root)
    src_escaped = html.escape(source)
    kind_upper = tree_kind.upper()
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8"/>
  <title>SIPL {kind_upper} Visualization</title>
  <style>
    body {{ margin: 0; font-family: Segoe UI, Arial, sans-serif; background: #F8FAFC; color: #0F172A; display: flex; flex-direction: column; height: 100vh; }}
    header {{ background: #0F172A; color: #F8FAFC; padding: 12px 20px; display: flex; justify-content: space-between; align-items: center; }}
    header h1 {{ margin: 0; font-size: 16px; }}
    .controls button {{ background: #1E293B; color: #F8FAFC; border: 1px solid #334155; padding: 5px 12px; border-radius: 6px; cursor: pointer; margin-left: 6px; }}
    .controls button:hover {{ background: #334155; }}
    .main {{ display: flex; flex: 1; overflow: hidden; }}
    .sidebar {{ width: 320px; background: #FFFFFF; border-right: 1px solid #E2E8F0; padding: 16px; display: flex; flex-direction: column; gap: 16px; overflow-y: auto; }}
    .panel {{ background: #F8FAFC; border: 1px solid #E2E8F0; border-radius: 8px; padding: 12px; }}
    .panel h2 {{ margin: 0 0 8px 0; font-size: 13px; text-transform: uppercase; color: #475569; }}
    pre {{ margin: 0; font-family: Consolas, monospace; font-size: 13px; white-space: pre-wrap; }}
    .canvas {{ flex: 1; overflow: auto; padding: 20px; background: #FFFFFF; }}
    #svg-wrap {{ transform-origin: 0 0; transition: transform 0.1s ease-out; display: inline-block; }}
  </style>
</head>
<body>
  <header>
    <h1>SIPL Language Toolkit — {kind_upper} Tree Viewer</h1>
    <div class="controls">
      <button onclick="setZoom(zoom + 0.15)">Zoom +</button>
      <button onclick="setZoom(Math.max(0.3, zoom - 0.15))">Zoom -</button>
      <button onclick="setZoom(1.0)">Reset</button>
    </div>
  </header>
  <div class="main">
    <aside class="sidebar">
      <div class="panel">
        <h2>Selected Node</h2>
        <div id="node-info">Click any node in the diagram to inspect its details and source span.</div>
      </div>
      <div class="panel">
        <h2>SIPL Source</h2>
        <pre>{src_escaped}</pre>
      </div>
    </aside>
    <main class="canvas">
      <div id="svg-wrap">{svg_markup}</div>
    </main>
  </div>
  <script>
    let zoom = 1.0;
    function setZoom(z) {{
      zoom = z;
      document.getElementById('svg-wrap').style.transform = 'scale(' + zoom + ')';
    }}
    document.querySelectorAll('.tree-node').forEach(el => {{
      el.addEventListener('click', () => {{
        const label = el.getAttribute('data-label');
        const sub = el.getAttribute('data-sub') || '(none)';
        const span = el.getAttribute('data-span');
        document.getElementById('node-info').innerHTML =
          '<b>Type:</b> ' + label + '<br/>' +
          '<b>Detail:</b> ' + sub + '<br/>' +
          '<b>Span:</b> ' + span;
      }});
    }});
  </script>
</body>
</html>
"""


def visualize_source(
    source: str,
    tree_type: str = "ast",
    fmt: str = "text",
) -> str:
    kind = tree_type.lower()
    output_fmt = fmt.lower()

    if kind not in {"ast", "cst"}:
        raise ValueError(f"Unsupported tree_type '{tree_type}'. Expected 'ast' or 'cst'.")
    if output_fmt not in {"text", "json", "dot", "svg", "html"}:
        raise ValueError(f"Unsupported format '{fmt}'. Expected text, json, dot, svg, or html.")

    ids = _IDGen()
    if kind == "cst":
        cst = parse_to_cst(source)
        root = _build_cst_vis(cst, ids)
    else:
        ast = parse_to_ast(source)
        root = _build_ast_vis(ast, ids)

    if output_fmt == "text":
        return _render_text(root)
    if output_fmt == "json":
        return json.dumps(root.to_dict(), ensure_ascii=False, indent=2)
    if output_fmt == "dot":
        return _render_dot(root, f"SIPL_{kind.upper()}")
    if output_fmt == "svg":
        return _render_svg(root)
    return _render_html(root, kind, source)