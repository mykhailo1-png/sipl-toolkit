from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any

from sipl_toolkit.ast import (
    ArithExpr,
    AssignStmt,
    BinOp,
    BlockStmt,
    BoolExpr,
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
from sipl_toolkit.parser import parse_to_ast


class SIPLRuntimeError(Exception):
    def __init__(self, message: str, span: SourceSpan | None = None) -> None:
        self.message = message
        self.span = span
        loc = f" (line {span.line}, column {span.column})" if span is not None else ""
        super().__init__(f"{message}{loc}")


class SIPLUninitializedVarError(SIPLRuntimeError):
    pass


class SIPLDivisionByZeroError(SIPLRuntimeError):
    pass


class SIPLMaxStepsError(SIPLRuntimeError):
    pass


@dataclass
class TraceStep:
    step: int
    kind: str
    detail: str
    span: SourceSpan | None
    state_before: dict[str, int]
    state_after: dict[str, int]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class ExecutionResult:
    final_state: dict[str, int]
    steps_executed: int
    trace: list[TraceStep]

    def to_dict(self) -> dict[str, Any]:
        return {
            "final_state": dict(self.final_state),
            "steps_executed": self.steps_executed,
            "trace": [item.to_dict() for item in self.trace],
        }


class SIPLInterpreter:
    def __init__(
        self,
        max_steps: int = 10_000,
        strict_vars: bool = True,
        record_trace: bool = True,
    ) -> None:
        if max_steps <= 0:
            raise ValueError("max_steps must be positive")
        self.max_steps = max_steps
        self.strict_vars = strict_vars
        self.record_trace = record_trace
        self._state: dict[str, int] = {}
        self._steps = 0
        self._trace: list[TraceStep] = []

    def execute(
        self,
        program: Program,
        initial_state: dict[str, int] | None = None,
    ) -> ExecutionResult:
        self._state = {k: int(v) for k, v in (initial_state or {}).items()}
        self._steps = 0
        self._trace = []

        self._exec_stmt(program.body)

        return ExecutionResult(
            final_state=dict(self._state),
            steps_executed=self._steps,
            trace=list(self._trace),
        )

    def _record(
        self,
        kind: str,
        detail: str,
        span: SourceSpan | None,
        before: dict[str, int],
        after: dict[str, int],
    ) -> None:
        self._steps += 1
        if self._steps > self.max_steps:
            raise SIPLMaxStepsError(
                f"Execution exceeded maximum allowed steps ({self.max_steps})",
                span=span,
            )
        if self.record_trace:
            self._trace.append(
                TraceStep(
                    step=self._steps,
                    kind=kind,
                    detail=detail,
                    span=span,
                    state_before=before,
                    state_after=after,
                )
            )

    def _exec_stmt(self, stmt: Stmt) -> None:
        if isinstance(stmt, SkipStmt):
            snap = dict(self._state)
            self._record("SkipStmt", "skip", stmt.span, snap, snap)
            return

        if isinstance(stmt, AssignStmt):
            before = dict(self._state)
            value = self._eval_arith(stmt.expr)
            self._state[stmt.name] = value
            after = dict(self._state)
            self._record(
                "AssignStmt",
                f"{stmt.name} := {value}",
                stmt.span,
                before,
                after,
            )
            return

        if isinstance(stmt, SeqStmt):
            for child in stmt.statements:
                self._exec_stmt(child)
            return

        if isinstance(stmt, BlockStmt):
            self._exec_stmt(stmt.body)
            return

        if isinstance(stmt, IfStmt):
            cond_val = self._eval_bool(stmt.condition)
            snap = dict(self._state)
            branch_name = "then" if cond_val else "else"
            self._record(
                "IfCondition",
                f"condition is {cond_val} -> {branch_name}",
                stmt.span,
                snap,
                snap,
            )
            if cond_val:
                self._exec_stmt(stmt.then_branch)
            else:
                self._exec_stmt(stmt.else_branch)
            return

        if isinstance(stmt, WhileStmt):
            while True:
                cond_val = self._eval_bool(stmt.condition)
                snap = dict(self._state)
                action = "enter body" if cond_val else "exit loop"
                self._record(
                    "WhileCondition",
                    f"condition is {cond_val} -> {action}",
                    stmt.span,
                    snap,
                    snap,
                )
                if not cond_val:
                    break
                self._exec_stmt(stmt.body)
            return

        raise SIPLRuntimeError(f"Unsupported statement: {type(stmt).__name__}", span=stmt.span)

    def _eval_arith(self, expr: ArithExpr) -> int:
        if isinstance(expr, IntLit):
            return expr.value

        if isinstance(expr, VarRef):
            if expr.name not in self._state:
                if self.strict_vars:
                    raise SIPLUninitializedVarError(
                        f"Variable '{expr.name}' is read before assignment",
                        span=expr.span,
                    )
                return 0
            return self._state[expr.name]

        if isinstance(expr, UnaryOp):
            val = self._eval_arith(expr.operand)
            if expr.op == "-":
                return -val
            if expr.op == "+":
                return val
            raise SIPLRuntimeError(f"Unknown unary operator '{expr.op}'", span=expr.span)

        if isinstance(expr, BinOp):
            left = self._eval_arith(expr.left)
            right = self._eval_arith(expr.right)
            if expr.op == "+":
                return left + right
            if expr.op == "-":
                return left - right
            if expr.op == "*":
                return left * right
            if expr.op == "div":
                if right == 0:
                    raise SIPLDivisionByZeroError("Integer division by zero", span=expr.span)
                return left // right
            if expr.op == "mod":
                if right == 0:
                    raise SIPLDivisionByZeroError("Modulo by zero", span=expr.span)
                return left % right
            raise SIPLRuntimeError(f"Unknown binary operator '{expr.op}'", span=expr.span)

        raise SIPLRuntimeError(f"Unsupported expression: {type(expr).__name__}", span=expr.span)

    def _eval_bool(self, expr: BoolExpr) -> bool:
        if isinstance(expr, BoolLit):
            return expr.value

        if isinstance(expr, NotOp):
            return not self._eval_bool(expr.operand)

        if isinstance(expr, LogicOp):
            if expr.op == "and":
                return self._eval_bool(expr.left) and self._eval_bool(expr.right)
            if expr.op == "or":
                return self._eval_bool(expr.left) or self._eval_bool(expr.right)
            raise SIPLRuntimeError(f"Unknown logical operator '{expr.op}'", span=expr.span)

        if isinstance(expr, CompareOp):
            left = self._eval_arith(expr.left)
            right = self._eval_arith(expr.right)
            if expr.op == "=":
                return left == right
            if expr.op == "!=":
                return left != right
            if expr.op == "<":
                return left < right
            if expr.op == "<=":
                return left <= right
            if expr.op == ">":
                return left > right
            if expr.op == ">=":
                return left >= right
            raise SIPLRuntimeError(f"Unknown comparison operator '{expr.op}'", span=expr.span)

        raise SIPLRuntimeError(f"Unsupported boolean expression: {type(expr).__name__}", span=expr.span)


def run_sipl(
    source_or_program: str | Program,
    initial_state: dict[str, int] | None = None,
    max_steps: int = 10_000,
    strict_vars: bool = True,
    record_trace: bool = True,
) -> ExecutionResult:
    program = (
        parse_to_ast(source_or_program)
        if isinstance(source_or_program, str)
        else source_or_program
    )
    interpreter = SIPLInterpreter(
        max_steps=max_steps,
        strict_vars=strict_vars,
        record_trace=record_trace,
    )
    return interpreter.execute(program, initial_state=initial_state)