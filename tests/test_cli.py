from __future__ import annotations

import json
from pathlib import Path
import pytest

from sipl_toolkit.cli import main

ROOT_DIR = Path(__file__).resolve().parents[1]
VALID_DIR = ROOT_DIR / "examples" / "valid"
INVALID_DIR = ROOT_DIR / "examples" / "invalid"


def test_cli_check_valid_and_invalid(capsys: pytest.CaptureFixture[str]) -> None:
    code_ok = main(["check", str(VALID_DIR / "01_skip.sipl"), "--json"])
    assert code_ok == 0
    out_ok = json.loads(capsys.readouterr().out)
    assert out_ok["valid"] is True

    code_err = main(["check", str(INVALID_DIR / "04_trailing_semicolon.sipl"), "--json"])
    assert code_err == 1
    err_payload = json.loads(capsys.readouterr().err)
    assert err_payload["error"] == "SIPLSyntaxError"


def test_cli_parse_ast_and_cst(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["parse", str(VALID_DIR / "02_assign_arith.sipl"), "--json"]) == 0
    ast_out = json.loads(capsys.readouterr().out)
    assert ast_out["tree_type"] == "AST"

    assert main(["parse", str(VALID_DIR / "02_assign_arith.sipl"), "--cst"]) == 0
    cst_out = capsys.readouterr().out
    assert "start" in cst_out


def test_cli_run_and_trace(capsys: pytest.CaptureFixture[str]) -> None:
    fact_file = str(VALID_DIR / "07_factorial.sipl")

    assert main(["run", fact_file, "--state", "N=6", "--json"]) == 0
    run_out = json.loads(capsys.readouterr().out)
    assert run_out["final_state"] == {"N": 1, "F": 720}

    assert main(["trace", fact_file, "--state", '{"N": 4}']) == 0
    trace_out = capsys.readouterr().out
    assert "Trace (" in trace_out
    assert '"F": 24' in trace_out


def test_cli_visualize_to_file(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    out_svg = tmp_path / "tree.svg"
    code = main([
        "visualize",
        str(VALID_DIR / "05_if_else.sipl"),
        "--tree",
        "ast",
        "--format",
        "svg",
        "-o",
        str(out_svg),
        "--json",
    ])
    assert code == 0
    meta = json.loads(capsys.readouterr().out)
    assert meta["format"] == "svg"
    assert out_svg.is_file()
    assert "<svg " in out_svg.read_text(encoding="utf-8")


def test_cli_missing_file_returns_nonzero(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["run", "non_existent_file.sipl"]) == 1
    assert "FileNotFoundError" in capsys.readouterr().err