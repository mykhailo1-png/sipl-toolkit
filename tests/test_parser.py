from __future__ import annotations

from pathlib import Path
import pytest

from sipl_toolkit.ast import (
    AssignStmt,
    BinOp,
    CompareOp,
    IfStmt,
    IntLit,
    LogicOp,
    NotOp,
    Program,
    SeqStmt,
    UnaryOp,
    VarRef,
    WhileStmt,
)
from sipl_toolkit.parser import SIPLSyntaxError, parse_to_ast, parse_to_cst

ROOT_DIR = Path(__file__).resolve().parents[1]
VALID_DIR = ROOT_DIR / "examples" / "valid"
INVALID_DIR = ROOT_DIR / "examples" / "invalid"


@pytest.mark.parametrize("sipl_file", sorted(VALID_DIR.glob("*.sipl")), ids=lambda p: p.name)
def test_valid_examples_parse(sipl_file: Path) -> None:
    source = sipl_file.read_text(encoding="utf-8-sig")
    program = parse_to_ast(source)
    assert isinstance(program, Program)
    assert program.span is not None
    as_dict = program.to_dict()
    assert as_dict["node_type"] == "Program"


@pytest.mark.parametrize("sipl_file", sorted(INVALID_DIR.glob("*.sipl")), ids=lambda p: p.name)
def test_invalid_examples_fail(sipl_file: Path) -> None:
    source = sipl_file.read_text(encoding="utf-8-sig")
    with pytest.raises(SIPLSyntaxError):
        parse_to_ast(source)


def test_arithmetic_precedence_and_associativity() -> None:
    prog = parse_to_ast("begin X := 10 - 3 - 2 + 4 * 5 end")
    assert isinstance(prog.body, AssignStmt)
    expr = prog.body.expr
    # ((10 - 3) - 2) + (4 * 5)
    assert isinstance(expr, BinOp) and expr.op == "+"
    assert isinstance(expr.right, BinOp) and expr.right.op == "*"
    assert isinstance(expr.left, BinOp) and expr.left.op == "-"
    assert isinstance(expr.left.left, BinOp) and expr.left.left.op == "-"
    assert isinstance(expr.left.left.left, IntLit) and expr.left.left.left.value == 10


def test_unicode_and_ascii_boolean_operators() -> None:
    prog = parse_to_ast("begin if ¬(X = 0) ∧ (Y > 1 ∨ Z <> 2) then X := -X else skip end")
    assert isinstance(prog.body, IfStmt)
    cond = prog.body.condition
    assert isinstance(cond, LogicOp) and cond.op == "and"
    assert isinstance(cond.left, NotOp)
    assert isinstance(cond.right, LogicOp) and cond.right.op == "or"
    assert isinstance(cond.right.right, CompareOp) and cond.right.right.op == "!="
    assert isinstance(prog.body.then_branch, AssignStmt)
    assert isinstance(prog.body.then_branch.expr, UnaryOp)


def test_cst_and_sequence_structure() -> None:
    src = "begin A := 1; while A < 3 do A := A + 1 end"
    cst = parse_to_cst(src)
    assert cst.data == "start"
    ast = parse_to_ast(src)
    assert isinstance(ast.body, SeqStmt)
    assert len(ast.body.statements) == 2
    assert isinstance(ast.body.statements[1], WhileStmt)
    assert isinstance(ast.body.statements[1].body, AssignStmt)
    assert isinstance(ast.body.statements[1].body.expr, BinOp)
    assert isinstance(ast.body.statements[1].body.expr.left, VarRef)