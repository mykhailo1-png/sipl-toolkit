from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from sipl_toolkit.interpreter import SIPLRuntimeError, run_sipl
from sipl_toolkit.parser import SIPLSyntaxError, parse_to_ast, parse_to_cst
from sipl_toolkit.visualizer import visualize_source


def _configure_stdio() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8")


def _read_source(file_path: str) -> str:
    path = Path(file_path)
    if not path.is_file():
        raise FileNotFoundError(f"Source file not found: {path}")
    return path.read_text(encoding="utf-8-sig")


def _parse_state_arg(raw: str | None) -> dict[str, int]:
    if not raw or not raw.strip():
        return {}
    text = raw.strip()
    if text.startswith("{"):
        data = json.loads(text)
        if not isinstance(data, dict):
            raise ValueError("--state JSON must be an object mapping variable names to integers")
        return {str(k): int(v) for k, v in data.items()}

    state: dict[str, int] = {}
    for pair in text.split(","):
        part = pair.strip()
        if not part:
            continue
        if "=" not in part:
            raise ValueError(f"Invalid state entry '{part}'. Expected KEY=INT or JSON object.")
        key, val = part.split("=", 1)
        state[key.strip()] = int(val.strip())
    return state


def _print_output(payload: dict[str, Any], as_json: bool, human_lines: list[str]) -> None:
    if as_json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        for line in human_lines:
            print(line)


def _cmd_check(args: argparse.Namespace) -> int:
    source = _read_source(args.file)
    parse_to_ast(source)
    _print_output(
        {"valid": True, "file": args.file},
        args.json,
        [f"OK: '{args.file}' is syntactically valid SIPL."],
    )
    return 0


def _cmd_parse(args: argparse.Namespace) -> int:
    source = _read_source(args.file)
    if args.cst:
        cst = parse_to_cst(source)
        _print_output(
            {"file": args.file, "tree_type": "CST", "cst": cst.pretty()},
            args.json,
            [cst.pretty().rstrip()],
        )
        return 0

    ast = parse_to_ast(source)
    ast_dict = ast.to_dict()
    _print_output(
        {"file": args.file, "tree_type": "AST", "ast": ast_dict},
        args.json,
        [json.dumps(ast_dict, ensure_ascii=False, indent=2)],
    )
    return 0


def _cmd_run(args: argparse.Namespace) -> int:
    source = _read_source(args.file)
    init_state = _parse_state_arg(args.state)
    result = run_sipl(
        source,
        initial_state=init_state,
        max_steps=args.max_steps,
        strict_vars=not args.default_zero,
        record_trace=False,
    )
    payload = {
        "file": args.file,
        "initial_state": init_state,
        "final_state": result.final_state,
        "steps_executed": result.steps_executed,
    }
    human = [
        f"Steps executed: {result.steps_executed}",
        f"Final state: {json.dumps(result.final_state, ensure_ascii=False)}",
    ]
    _print_output(payload, args.json, human)
    return 0


def _cmd_trace(args: argparse.Namespace) -> int:
    source = _read_source(args.file)
    init_state = _parse_state_arg(args.state)
    result = run_sipl(
        source,
        initial_state=init_state,
        max_steps=args.max_steps,
        strict_vars=not args.default_zero,
        record_trace=True,
    )
    payload = {
        "file": args.file,
        "initial_state": init_state,
        **result.to_dict(),
    }
    human = [f"Trace ({result.steps_executed} steps):"]
    for item in result.trace:
        loc = f"@{item.span.line}:{item.span.column}" if item.span else ""
        human.append(f"  [{item.step}] {item.kind} {loc}: {item.detail} | state={item.state_after}")
    human.append(f"Final state: {json.dumps(result.final_state, ensure_ascii=False)}")
    _print_output(payload, args.json, human)
    return 0


def _cmd_visualize(args: argparse.Namespace) -> int:
    source = _read_source(args.file)
    rendered = visualize_source(source, tree_type=args.tree, fmt=args.format)
    if args.out:
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(rendered, encoding="utf-8")
        _print_output(
            {
                "file": args.file,
                "tree_type": args.tree,
                "format": args.format,
                "output_file": str(out_path),
            },
            args.json,
            [f"Saved {args.tree.upper()} ({args.format}) to '{out_path}'."],
        )
    else:
        if args.json and args.format != "json":
            print(
                json.dumps(
                    {"file": args.file, "tree_type": args.tree, "format": args.format, "content": rendered},
                    ensure_ascii=False,
                    indent=2,
                )
            )
        else:
            print(rendered)
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="sipl",
        description="SIPL Language Toolkit: parser, interpreter, tracer, and visualizer.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_check = sub.add_parser("check", help="Validate syntax of a SIPL source file")
    p_check.add_argument("file", help="Path to .sipl file")
    p_check.add_argument("--json", action="store_true", help="Output result as JSON")
    p_check.set_defaults(func=_cmd_check)

    p_parse = sub.add_parser("parse", help="Parse a SIPL file into AST or CST")
    p_parse.add_argument("file", help="Path to .sipl file")
    p_parse.add_argument("--cst", action="store_true", help="Output concrete syntax tree (CST)")
    p_parse.add_argument("--json", action="store_true", help="Output result as JSON")
    p_parse.set_defaults(func=_cmd_parse)

    for cmd_name, help_text, handler in [
        ("run", "Execute a SIPL program and print final variable state", _cmd_run),
        ("trace", "Execute a SIPL program with step-by-step state trace", _cmd_trace),
    ]:
        p_exec = sub.add_parser(cmd_name, help=help_text)
        p_exec.add_argument("file", help="Path to .sipl file")
        p_exec.add_argument(
            "--state",
            default=None,
            help="Initial variables as JSON ('{\"N\": 5}') or KEY=VAL pairs ('N=5,M=1')",
        )
        p_exec.add_argument(
            "--max-steps",
            type=int,
            default=10_000,
            help="Maximum execution steps before aborting infinite loops (default: 10000)",
        )
        p_exec.add_argument(
            "--default-zero",
            action="store_true",
            help="Treat uninitialized variables as 0 instead of raising an error",
        )
        p_exec.add_argument("--json", action="store_true", help="Output result as JSON")
        p_exec.set_defaults(func=handler)

    p_vis = sub.add_parser("visualize", aliases=["viz"], help="Render AST or CST as text, JSON, DOT, SVG, or HTML")
    p_vis.add_argument("file", help="Path to .sipl file")
    p_vis.add_argument("--tree", choices=["ast", "cst"], default="ast", help="Tree type to render (default: ast)")
    p_vis.add_argument(
        "--format",
        choices=["text", "json", "dot", "svg", "html"],
        default="text",
        help="Output visualization format (default: text)",
    )
    p_vis.add_argument("-o", "--out", default=None, help="Write rendered output to a file path")
    p_vis.add_argument("--json", action="store_true", help="Wrap metadata in JSON")
    p_vis.set_defaults(func=_cmd_visualize)

    return parser


def main(argv: list[str] | None = None) -> int:
    _configure_stdio()
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return int(args.func(args))
    except (FileNotFoundError, ValueError, json.JSONDecodeError, SIPLSyntaxError, SIPLRuntimeError) as exc:
        err_payload = {"error": type(exc).__name__, "message": str(exc)}
        if getattr(args, "json", False):
            print(json.dumps(err_payload, ensure_ascii=False), file=sys.stderr)
        else:
            print(f"Error [{type(exc).__name__}]: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())