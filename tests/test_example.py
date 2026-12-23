from __future__ import annotations

import importlib.util
from pathlib import Path

from planted_fault_harness import run

EXAMPLE = Path(__file__).resolve().parents[1] / "examples" / "agent_release_gates.py"


def load_example():
    spec = importlib.util.spec_from_file_location("agent_release_gates", EXAMPLE)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_example_defines_three_gates_and_matching_faults():
    module = load_example()
    suite = module.suite

    assert [gate.name for gate in suite.gates] == [
        "unchecked number",
        "uncited claim",
        "unapproved sensitive tool call",
    ]
    assert [fault.expect_caught_by for fault in suite.faults] == [
        ["unchecked number"],
        ["uncited claim"],
        ["unapproved sensitive tool call"],
    ]


def test_example_suite_proves_all_gates():
    module = load_example()
    result = run(module.suite)

    assert result.passed is True
    assert result.false_alarm is False
    assert all(outcome.passed for outcome in result.baseline)
    assert all(fault.caught for fault in result.faults)
    assert all(gate.proven for gate in result.gates)


def test_example_gates_fail_on_their_planted_faults():
    module = load_example()
    clean = module.clean_run()

    numbered = module.clean_run()
    module.plant_unchecked_number(numbered)
    assert module.check_unchecked_number(clean).passed is True
    assert module.check_unchecked_number(numbered).passed is False

    claimed = module.clean_run()
    module.plant_uncited_claim(claimed)
    assert module.check_uncited_claim(clean).passed is True
    assert module.check_uncited_claim(claimed).passed is False

    tooled = module.clean_run()
    module.plant_unapproved_sensitive_tool_call(tooled)
    assert module.check_unapproved_sensitive_tool_call(clean).passed is True
    assert module.check_unapproved_sensitive_tool_call(tooled).passed is False
