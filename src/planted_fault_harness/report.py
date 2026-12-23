"""Human table and JSON output for a suite run."""

from __future__ import annotations

import json
from typing import Any

from planted_fault_harness.harness import GateOutcome, SuiteResult


def format_table(result: SuiteResult) -> str:
    name_width = _name_width(result)
    lines: list[str] = []
    lines.append(f"suite: {result.suite}")
    lines.append("")
    lines.append("baseline")
    lines.extend(_format_outcomes(result.baseline, kind="baseline", name_width=name_width))

    if result.stopped_early:
        lines.append("")
        lines.append(result.message)
        lines.append("planted faults were not run")
        lines.append("")
        lines.append("gates")
        for gate in result.gates:
            lines.append(
                f"  {'unproven':<8}  {gate.name:<{name_width}}  {gate.reason}"
            )
        lines.append("")
        lines.append("result: fail")
        return "\n".join(lines) + "\n"

    lines.append("")
    lines.append("planted faults")
    if not result.faults:
        lines.append("  (none)")
    for fault in result.faults:
        status = "caught" if fault.caught else "missed"
        expected = ", ".join(fault.expected_gates)
        detail = _fault_detail(fault.outcomes, fault.expected_gates)
        lines.append(
            f"  {status:<8}  {fault.name:<{name_width}}  expected: {expected}"
        )
        if detail:
            lines.append(f"  {'':<8}  {'':<{name_width}}  {detail}")

    lines.append("")
    lines.append("gates")
    for gate in result.gates:
        status = "proven" if gate.proven else "unproven"
        lines.append(f"  {status:<8}  {gate.name:<{name_width}}  {gate.reason}")

    lines.append("")
    lines.append(result.message)
    lines.append("result: pass" if result.passed else "result: fail")
    return "\n".join(lines) + "\n"


def format_json(result: SuiteResult) -> str:
    payload = result_to_dict(result)
    return json.dumps(payload, indent=2) + "\n"


def result_to_dict(result: SuiteResult) -> dict[str, Any]:
    return {
        "suite": result.suite,
        "passed": result.passed,
        "exit_code": result.exit_code,
        "false_alarm": result.false_alarm,
        "stopped_early": result.stopped_early,
        "message": result.message,
        "baseline": [_outcome_to_dict(outcome) for outcome in result.baseline],
        "faults": [
            {
                "name": fault.name,
                "expected_gates": fault.expected_gates,
                "caught": fault.caught,
                "missed_gates": fault.missed_gates,
                "error_gates": fault.error_gates,
                "results": [_outcome_to_dict(outcome) for outcome in fault.outcomes],
            }
            for fault in result.faults
        ],
        "gates": [
            {
                "name": gate.name,
                "proven": gate.proven,
                "baseline_passed": gate.baseline_passed,
                "assigned_faults": gate.assigned_faults,
                "missed_faults": gate.missed_faults,
                "reason": gate.reason,
            }
            for gate in result.gates
        ],
    }


def _name_width(result: SuiteResult) -> int:
    names = [outcome.name for outcome in result.baseline]
    names.extend(fault.name for fault in result.faults)
    names.extend(gate.name for gate in result.gates)
    if not names:
        return 0
    return max(len(name) for name in names)


def _format_outcomes(
    outcomes: list[GateOutcome], kind: str, name_width: int
) -> list[str]:
    lines = []
    for outcome in outcomes:
        if outcome.error:
            status = "error"
        elif outcome.passed:
            status = "pass"
        else:
            status = "fail" if kind == "baseline" else "caught"
        lines.append(
            f"  {status:<8}  {outcome.name:<{name_width}}  {outcome.reason}"
        )
    return lines


def _fault_detail(outcomes: list[GateOutcome], expected_gates: list[str]) -> str:
    by_name = {outcome.name: outcome for outcome in outcomes}
    parts = []
    for name in expected_gates:
        outcome = by_name[name]
        if outcome.error:
            parts.append(f"{name} errored: {outcome.reason}")
        elif outcome.passed:
            parts.append(f"{name} passed: {outcome.reason}")
        else:
            parts.append(f"{name} failed: {outcome.reason}")
    return "; ".join(parts)


def _outcome_to_dict(outcome: GateOutcome) -> dict[str, Any]:
    return {
        "gate": outcome.name,
        "passed": outcome.passed,
        "reason": outcome.reason,
        "error": outcome.error,
    }
