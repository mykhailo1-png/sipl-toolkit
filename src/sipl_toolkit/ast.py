from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any


@dataclass(frozen=True)
class SourceSpan:
    line: int
    column: int
    end_line: int
    end_column: int


@dataclass(kw_only=True)
class ASTNode:
    span: SourceSpan | None = None

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["node_type"] = self.__class__.__name__
        return data


# --- Arithmetic expressions ---


class ArithExpr(ASTNode):
    pass


@dataclass
class IntLit(ArithExpr):
    value: int


@dataclass
class VarRef(ArithExpr):
    name: str


@dataclass
class UnaryOp(ArithExpr):
    op: str
    operand: ArithExpr


@dataclass
class BinOp(ArithExpr):
    op: str
    left: ArithExpr
    right: ArithExpr


# --- Boolean expressions ---


class BoolExpr(ASTNode):
    pass


@dataclass
class BoolLit(BoolExpr):
    value: bool


@dataclass
class NotOp(BoolExpr):
    operand: BoolExpr


@dataclass
class LogicOp(BoolExpr):
    op: str
    left: BoolExpr
    right: BoolExpr


@dataclass
class CompareOp(BoolExpr):
    op: str
    left: ArithExpr
    right: ArithExpr


# --- Statements ---


class Stmt(ASTNode):
    pass


@dataclass
class SkipStmt(Stmt):
    pass


@dataclass
class AssignStmt(Stmt):
    name: str
    expr: ArithExpr


@dataclass
class SeqStmt(Stmt):
    statements: list[Stmt]


@dataclass
class IfStmt(Stmt):
    condition: BoolExpr
    then_branch: Stmt
    else_branch: Stmt


@dataclass
class WhileStmt(Stmt):
    condition: BoolExpr
    body: Stmt


@dataclass
class BlockStmt(Stmt):
    body: Stmt


@dataclass
class Program(ASTNode):
    body: Stmt