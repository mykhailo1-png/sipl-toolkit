from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from lark import Lark, Token, Transformer, Tree, v_args
from lark.exceptions import LarkError, UnexpectedInput

from sipl_toolkit.ast import (
    AssignStmt,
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
    Stmt,
    UnaryOp,
    VarRef,
    WhileStmt,
)

GRAMMAR_PATH = Path(__file__).parent / "grammar" / "sipl.lark"


class SIPLSyntaxError(Exception):
    def __init__(self, message: str, line: int | None = None, column: int | None = None) -> None:
        self.message = message
        self.line = line
        self.column = column
        loc = f" (line {line}, column {column})" if line is not None and column is not None else ""
        super().__init__(f"{message}{loc}")


@lru_cache(maxsize=1)
def get_lark_parser() -> Lark:
    grammar_text = GRAMMAR_PATH.read_text(encoding="utf-8-sig")
    return Lark(
        grammar_text,
        start="start",
        parser="earley",
        propagate_positions=True,
    )


def _span_from_meta(meta: object) -> SourceSpan | None:
    if getattr(meta, "empty", True):
        return None
    line = getattr(meta, "line", None)
    column = getattr(meta, "column", None)
    end_line = getattr(meta, "end_line", line)
    end_column = getattr(meta, "end_column", column)
    if line is None or column is None:
        return None
    return SourceSpan(
        line=int(line),
        column=int(column),
        end_line=int(end_line),
        end_column=int(end_column),
    )


@v_args(meta=True)
class _ASTBuilder(Transformer[Token, Program]):
    def start(self, meta: object, children: list[Stmt]) -> Program:
        return Program(body=children[0], span=_span_from_meta(meta))

    def seq_stmt(self, meta: object, children: list[Stmt]) -> Stmt:
        if len(children) == 1:
            return children[0]
        return SeqStmt(statements=list(children), span=_span_from_meta(meta))

    def skip_stmt(self, meta: object, children: list[object]) -> SkipStmt:
        return SkipStmt(span=_span_from_meta(meta))

    def assign_stmt(self, meta: object, children: list[object]) -> AssignStmt:
        name_tok, expr = children
        return AssignStmt(name=str(name_tok), expr=expr, span=_span_from_meta(meta))  # type: ignore[arg-type]

    def if_stmt(self, meta: object, children: list[object]) -> IfStmt:
        cond, then_b, else_b = children
        return IfStmt(
            condition=cond,  # type: ignore[arg-type]
            then_branch=then_b,  # type: ignore[arg-type]
            else_branch=else_b,  # type: ignore[arg-type]
            span=_span_from_meta(meta),
        )

    def while_stmt(self, meta: object, children: list[object]) -> WhileStmt:
        cond, body = children
        return WhileStmt(
            condition=cond,  # type: ignore[arg-type]
            body=body,  # type: ignore[arg-type]
            span=_span_from_meta(meta),
        )

    def block_stmt(self, meta: object, children: list[Stmt]) -> BlockStmt:
        return BlockStmt(body=children[0], span=_span_from_meta(meta))

    def add(self, meta: object, children: list[object]) -> BinOp:
        return BinOp(op="+", left=children[0], right=children[1], span=_span_from_meta(meta))  # type: ignore[arg-type]

    def sub(self, meta: object, children: list[object]) -> BinOp:
        return BinOp(op="-", left=children[0], right=children[1], span=_span_from_meta(meta))  # type: ignore[arg-type]

    def mul(self, meta: object, children: list[object]) -> BinOp:
        return BinOp(op="*", left=children[0], right=children[1], span=_span_from_meta(meta))  # type: ignore[arg-type]

    def div(self, meta: object, children: list[object]) -> BinOp:
        return BinOp(op="div", left=children[0], right=children[1], span=_span_from_meta(meta))  # type: ignore[arg-type]

    def mod(self, meta: object, children: list[object]) -> BinOp:
        return BinOp(op="mod", left=children[0], right=children[1], span=_span_from_meta(meta))  # type: ignore[arg-type]

    def neg(self, meta: object, children: list[object]) -> UnaryOp:
        return UnaryOp(op="-", operand=children[0], span=_span_from_meta(meta))  # type: ignore[arg-type]

    def pos(self, meta: object, children: list[object]) -> UnaryOp:
        return UnaryOp(op="+", operand=children[0], span=_span_from_meta(meta))  # type: ignore[arg-type]

    def int_lit(self, meta: object, children: list[Token]) -> IntLit:
        return IntLit(value=int(str(children[0])), span=_span_from_meta(meta))

    def var_ref(self, meta: object, children: list[Token]) -> VarRef:
        return VarRef(name=str(children[0]), span=_span_from_meta(meta))

    def or_op(self, meta: object, children: list[object]) -> LogicOp:
        return LogicOp(op="or", left=children[0], right=children[1], span=_span_from_meta(meta))  # type: ignore[arg-type]

    def and_op(self, meta: object, children: list[object]) -> LogicOp:
        return LogicOp(op="and", left=children[0], right=children[1], span=_span_from_meta(meta))  # type: ignore[arg-type]

    def not_op(self, meta: object, children: list[object]) -> NotOp:
        return NotOp(operand=children[0], span=_span_from_meta(meta))  # type: ignore[arg-type]

    def true_lit(self, meta: object, children: list[object]) -> BoolLit:
        return BoolLit(value=True, span=_span_from_meta(meta))

    def false_lit(self, meta: object, children: list[object]) -> BoolLit:
        return BoolLit(value=False, span=_span_from_meta(meta))

    def comparison(self, meta: object, children: list[object]) -> CompareOp:
        left, op_tok, right = children
        op = str(op_tok)
        if op == "==":
            op = "="
        elif op == "<>":
            op = "!="
        return CompareOp(op=op, left=left, right=right, span=_span_from_meta(meta))  # type: ignore[arg-type]


def parse_to_cst(source: str) -> Tree[Token]:
    if not source.strip():
        raise SIPLSyntaxError("Empty program: expected at least one statement", line=1, column=1)
    parser = get_lark_parser()
    try:
        return parser.parse(source)
    except UnexpectedInput as exc:
        raise SIPLSyntaxError(
            f"Unexpected syntax near '{exc.get_context(source).strip()}'",
            line=getattr(exc, "line", None),
            column=getattr(exc, "column", None),
        ) from exc
    except LarkError as exc:
        raise SIPLSyntaxError(str(exc)) from exc


def parse_to_ast(source: str) -> Program:
    cst = parse_to_cst(source)
    return _ASTBuilder().transform(cst)