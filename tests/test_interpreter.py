from __future__ import annotations

from pathlib import Path
import pytest

from sipl_toolkit.interpreter import (
    SIPLDivisionByZeroError,
    SIPLMaxStepsError,
    SIPLUninitializedVarError,
    run_sipl,
)

ROOT_DIR = Path(__file__).resolve().parents[1]
VALID_DIR = ROOT_DIR / "examples" / "valid"


def test_factorial_example() -> None:
    src = (VALID_DIR / "07_factorial.sipl").read_text(encoding="utf-8-sig")
    res = run_sipl(src, initial_state={"N": 5})
    assert res.final_state == {"N": 1, "F": 120}
    assert res.steps_executed == 14
    assert len(res.trace) == 14
    assert res.trace[0].kind == "AssignStmt"
    assert res.trace[0].state_after == {"N": 5, "F": 1}


def test_gcd_example() -> None:
    src = (VALID_DIR / "08_gcd.sipl").read_text(encoding="utf-8-sig")
    res = run_sipl(src, initial_state={"A": 48, "B": 18})
    assert res.final_state["A"] == 6
    assert res.final_state["B"] == 6


def test_fibonacci_example() -> None:
    src = (VALID_DIR / "10_fibonacci.sipl").read_text(encoding="utf-8-sig")
    res = run_sipl(src, initial_state={"N": 7})
    assert res.final_state["A"] == 13
    assert res.final_state["B"] == 21


def test_div_mod_and_unary_ops() -> None:
    res = run_sipl("begin Q := 17 div 5; R := 17 mod 5; Neg := -Q; Pos := +R end")
    assert res.final_state == {"Q": 3, "R": 2, "Neg": -3, "Pos": 2}


def test_if_branches_and_boolean_logic() -> None:
    src = """
    begin
        if (X >= 10 and not false) or (Y <= 0 and true) then
            RES := 1
        else
            RES := 2
    end
    """
    assert run_sipl(src, {"X": 10, "Y": 5}).final_state["RES"] == 1
    assert run_sipl(src, {"X": 3, "Y": 5}).final_state["RES"] == 2


def test_skip_and_trace_serialization() -> None:
    res = run_sipl("begin skip; X := 42 end")
    assert res.final_state == {"X": 42}
    payload = res.to_dict()
    assert payload["steps_executed"] == 2
    assert payload["trace"][0]["kind"] == "SkipStmt"


def test_uninitialized_variable_strict_and_default_zero() -> None:
    src = "begin Y := X + 5 end"
    with pytest.raises(SIPLUninitializedVarError):
        run_sipl(src, strict_vars=True)

    res = run_sipl(src, strict_vars=False)
    assert res.final_state == {"Y": 5}


def test_division_and_modulo_by_zero() -> None:
    with pytest.raises(SIPLDivisionByZeroError):
        run_sipl("begin X := 10 div 0 end")

    with pytest.raises(SIPLDivisionByZeroError):
        run_sipl("begin X := 10 mod 0 end")


def test_infinite_loop_protection() -> None:
    with pytest.raises(SIPLMaxStepsError):
        run_sipl("begin while true do skip end", max_steps=25)