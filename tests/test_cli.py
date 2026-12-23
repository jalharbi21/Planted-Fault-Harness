from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

from planted_fault_harness.cli import main

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "examples" / "agent_release_gates.py"


PASSING_SUITE = '''
from planted_fault_harness import Fault, Gate, GateResult, Suite

def check(subject):
    if subject.get("broken"):
        return GateResult(False, "broken flag is set")
    return GateResult(True, "clean")

def inject(subject):
    subject["broken"] = True

suite = Suite(
    name="cli demo",
    baseline={"broken": False},
    gates=[Gate("finds broken", check)],
    faults=[Fault("plant broken", inject, ["finds broken"])],
)
'''

FALSE_ALARM_SUITE = '''
from planted_fault_harness import Fault, Gate, GateResult, Suite

def check(subject):
    return GateResult(False, "always fails")

def inject(subject):
    subject["broken"] = True

suite = Suite(
    name="false alarm demo",
    baseline={"broken": False},
    gates=[Gate("finds broken", check)],
    faults=[Fault("plant broken", inject, ["finds broken"])],
)
'''

MISSED_SUITE = '''
from planted_fault_harness import Fault, Gate, GateResult, Suite

def check(subject):
    return GateResult(True, "never looks")

def inject(subject):
    subject["broken"] = True

suite = Suite(
    name="missed demo",
    baseline={"broken": False},
    gates=[Gate("finds broken", check)],
    faults=[Fault("plant broken", inject, ["finds broken"])],
)
'''


def write_suite(directory: Path, name: str, source: str) -> Path:
    path = directory / name
    path.write_text(source, encoding="utf-8")
    return path


def test_cli_table_output_for_passing_suite(suite_dir, capsys):
    path = write_suite(suite_dir, "passing_suite.py", PASSING_SUITE)
    code = main([str(path)])
    captured = capsys.readouterr()

    assert code == 0
    assert "suite: cli demo" in captured.out
    assert "baseline" in captured.out
    assert "pass" in captured.out
    assert "finds broken" in captured.out
    assert "planted faults" in captured.out
    assert "caught" in captured.out
    assert "proven" in captured.out
    assert "result: pass" in captured.out
    assert captured.err == ""


def test_cli_json_output_for_passing_suite(suite_dir, capsys):
    path = write_suite(suite_dir, "passing_suite.py", PASSING_SUITE)
    code = main([str(path), "--json"])
    captured = capsys.readouterr()
    payload = json.loads(captured.out)

    assert code == 0
    assert payload["suite"] == "cli demo"
    assert payload["passed"] is True
    assert payload["exit_code"] == 0
    assert payload["false_alarm"] is False
    assert payload["baseline"][0]["gate"] == "finds broken"
    assert payload["baseline"][0]["passed"] is True
    assert payload["faults"][0]["caught"] is True
    assert payload["gates"][0]["proven"] is True


def test_cli_false_alarm_exits_nonzero_and_skips_faults(suite_dir, capsys):
    path = write_suite(suite_dir, "false_alarm_suite.py", FALSE_ALARM_SUITE)
    code = main([str(path)])
    captured = capsys.readouterr()

    assert code == 1
    assert "false alarm" in captured.out
    assert "planted faults were not run" in captured.out
    assert "result: fail" in captured.out


def test_cli_json_false_alarm(suite_dir, capsys):
    path = write_suite(suite_dir, "false_alarm_suite.py", FALSE_ALARM_SUITE)
    code = main([str(path), "--json"])
    payload = json.loads(capsys.readouterr().out)

    assert code == 1
    assert payload["passed"] is False
    assert payload["false_alarm"] is True
    assert payload["stopped_early"] is True
    assert payload["faults"] == []
    assert payload["exit_code"] == 1


def test_cli_missed_fault_exits_nonzero(suite_dir, capsys):
    path = write_suite(suite_dir, "missed_suite.py", MISSED_SUITE)
    code = main([str(path)])
    captured = capsys.readouterr()

    assert code == 1
    assert "missed" in captured.out
    assert "unproven" in captured.out
    assert "result: fail" in captured.out


def test_cli_missing_file_exits_2(capsys):
    code = main(["/no/such/suite.py"])
    captured = capsys.readouterr()

    assert code == 2
    assert "suite file not found" in captured.err


def test_cli_suite_file_without_suite_exits_2(suite_dir, capsys):
    path = write_suite(suite_dir, "empty_suite.py", "x = 1\n")
    code = main([str(path)])
    captured = capsys.readouterr()

    assert code == 2
    assert "could not run suite" in captured.err


def test_example_cli_table_and_json():
    env = os.environ.copy()
    src = str(ROOT / "src")
    env["PYTHONPATH"] = src + os.pathsep + env.get("PYTHONPATH", "")

    table = subprocess.run(
        [sys.executable, "-m", "planted_fault_harness", str(EXAMPLE)],
        check=False,
        capture_output=True,
        text=True,
        env=env,
        cwd=str(ROOT),
    )
    assert table.returncode == 0, table.stderr
    assert "suite: agent release gates" in table.stdout
    assert "unchecked number" in table.stdout
    assert "uncited claim" in table.stdout
    assert "unapproved sensitive tool call" in table.stdout
    assert "result: pass" in table.stdout

    json_run = subprocess.run(
        [sys.executable, "-m", "planted_fault_harness", str(EXAMPLE), "--json"],
        check=False,
        capture_output=True,
        text=True,
        env=env,
        cwd=str(ROOT),
    )
    assert json_run.returncode == 0, json_run.stderr
    payload = json.loads(json_run.stdout)
    assert payload["passed"] is True
    assert payload["exit_code"] == 0
    assert len(payload["gates"]) == 3
    assert all(gate["proven"] for gate in payload["gates"])
    assert all(fault["caught"] for fault in payload["faults"])


def test_example_runs_as_script():
    result = subprocess.run(
        [sys.executable, str(EXAMPLE)],
        check=False,
        capture_output=True,
        text=True,
        cwd=str(ROOT),
    )
    assert result.returncode == 0, result.stderr
    assert "result: pass" in result.stdout
    assert "all gates proven" in result.stdout
