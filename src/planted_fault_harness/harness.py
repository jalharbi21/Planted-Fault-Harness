"""Core types and runner for planted-fault checks."""

from __future__ import annotations

import copy
from dataclasses import dataclass, field
from typing import Any, Callable, Sequence

CheckFn = Callable[[Any], Any]
InjectFn = Callable[[Any], Any]
CopyFn = Callable[[Any], Any]


@dataclass(frozen=True)
class GateResult:
    """Pass or fail, plus a short reason."""

    passed: bool
    reason: str


@dataclass
class Gate:
    """A named check that inspects one subject."""

    name: str
    check: CheckFn

    def run(self, subject: Any) -> GateOutcome:
        try:
            raw = self.check(subject)
            result = _coerce_result(raw)
        except Exception as exc:
            return GateOutcome(
                name=self.name,
                passed=False,
                reason=f"gate raised {type(exc).__name__}: {exc}",
                error=f"{type(exc).__name__}: {exc}",
            )
        return GateOutcome(
            name=self.name,
            passed=result.passed,
            reason=result.reason,
        )


@dataclass
class Fault:
    """A planted problem, plus the gate names that should catch it."""

    name: str
    inject: InjectFn
    expect_caught_by: Sequence[str]


@dataclass
class Suite:
    """Gates, a clean baseline subject, and the faults used to prove the gates."""

    name: str
    baseline: Any
    gates: Sequence[Gate]
    faults: Sequence[Fault]
    copy_subject: CopyFn | None = None


@dataclass(frozen=True)
class GateOutcome:
    name: str
    passed: bool
    reason: str
    error: str | None = None

    @property
    def failed_cleanly(self) -> bool:
        return (not self.passed) and self.error is None


@dataclass
class FaultReport:
    name: str
    expected_gates: list[str]
    caught: bool
    outcomes: list[GateOutcome]
    missed_gates: list[str] = field(default_factory=list)
    error_gates: list[str] = field(default_factory=list)


@dataclass
class GateReport:
    name: str
    proven: bool
    baseline_passed: bool
    assigned_faults: list[str]
    missed_faults: list[str]
    reason: str


@dataclass
class SuiteResult:
    suite: str
    passed: bool
    false_alarm: bool
    baseline: list[GateOutcome]
    faults: list[FaultReport]
    gates: list[GateReport]
    stopped_early: bool = False
    message: str = ""

    @property
    def exit_code(self) -> int:
        return 0 if self.passed else 1


def run(suite: Suite) -> SuiteResult:
    """Run gates on the clean baseline, then on fresh copies with planted faults."""

    _validate_suite(suite)
    copy_subject = suite.copy_subject or copy.deepcopy

    baseline_subject = copy_subject(suite.baseline)
    baseline_outcomes = [gate.run(baseline_subject) for gate in suite.gates]

    baseline_problems = [
        outcome for outcome in baseline_outcomes if outcome.error or not outcome.passed
    ]
    if baseline_problems:
        first = baseline_problems[0]
        if first.error:
            message = (
                f"gate {first.name!r} errored on the clean baseline: {first.reason}"
            )
        else:
            message = (
                f"false alarm: gate {first.name!r} failed on the clean baseline: "
                f"{first.reason}"
            )
        gate_reports = [
            GateReport(
                name=gate.name,
                proven=False,
                baseline_passed=_outcome_passed(baseline_outcomes, gate.name),
                assigned_faults=_assigned_faults(suite, gate.name),
                missed_faults=[],
                reason="not proven: baseline did not pass",
            )
            for gate in suite.gates
        ]
        return SuiteResult(
            suite=suite.name,
            passed=False,
            false_alarm=True,
            baseline=baseline_outcomes,
            faults=[],
            gates=gate_reports,
            stopped_early=True,
            message=message,
        )

    fault_reports: list[FaultReport] = []
    missed_by_gate: dict[str, list[str]] = {gate.name: [] for gate in suite.gates}

    for fault in suite.faults:
        fresh = copy_subject(suite.baseline)
        mutated = fault.inject(fresh)
        subject = fresh if mutated is None else mutated

        outcomes = [gate.run(subject) for gate in suite.gates]
        outcomes_by_name = {outcome.name: outcome for outcome in outcomes}

        missed_gates: list[str] = []
        error_gates: list[str] = []
        for gate_name in fault.expect_caught_by:
            outcome = outcomes_by_name[gate_name]
            if outcome.error:
                error_gates.append(gate_name)
                missed_by_gate[gate_name].append(fault.name)
            elif not outcome.failed_cleanly:
                missed_gates.append(gate_name)
                missed_by_gate[gate_name].append(fault.name)

        caught = not missed_gates and not error_gates
        fault_reports.append(
            FaultReport(
                name=fault.name,
                expected_gates=list(fault.expect_caught_by),
                caught=caught,
                outcomes=outcomes,
                missed_gates=missed_gates,
                error_gates=error_gates,
            )
        )

    gate_reports = []
    for gate in suite.gates:
        assigned = _assigned_faults(suite, gate.name)
        missed = missed_by_gate[gate.name]
        if not assigned:
            proven = False
            reason = "not proven: no planted fault assigned to this gate"
        elif missed:
            proven = False
            reason = "missed fault: " + ", ".join(missed)
        else:
            proven = True
            reason = "passed on the clean baseline and caught every assigned fault"
        gate_reports.append(
            GateReport(
                name=gate.name,
                proven=proven,
                baseline_passed=True,
                assigned_faults=assigned,
                missed_faults=missed,
                reason=reason,
            )
        )

    unproven = [report.name for report in gate_reports if not report.proven]
    missed_faults = [report.name for report in fault_reports if not report.caught]
    passed = not unproven and not missed_faults
    if passed:
        message = "all gates proven"
    elif missed_faults:
        message = "missed fault: " + ", ".join(missed_faults)
    else:
        message = "unproven gate: " + ", ".join(unproven)

    return SuiteResult(
        suite=suite.name,
        passed=passed,
        false_alarm=False,
        baseline=baseline_outcomes,
        faults=fault_reports,
        gates=gate_reports,
        stopped_early=False,
        message=message,
    )


def _validate_suite(suite: Suite) -> None:
    if not suite.gates:
        raise ValueError("suite needs at least one gate")

    gate_names = [gate.name for gate in suite.gates]
    if len(gate_names) != len(set(gate_names)):
        raise ValueError("gate names must be unique")

    fault_names = [fault.name for fault in suite.faults]
    if len(fault_names) != len(set(fault_names)):
        raise ValueError("fault names must be unique")

    known = set(gate_names)
    for fault in suite.faults:
        if not fault.expect_caught_by:
            raise ValueError(
                f"fault {fault.name!r} must name at least one gate that should catch it"
            )
        unknown = [name for name in fault.expect_caught_by if name not in known]
        if unknown:
            raise ValueError(
                f"fault {fault.name!r} expects unknown gate(s): {', '.join(unknown)}"
            )


def _coerce_result(raw: Any) -> GateResult:
    if isinstance(raw, GateResult):
        return raw
    if isinstance(raw, tuple) and len(raw) == 2:
        passed, reason = raw
        return GateResult(bool(passed), str(reason))
    raise TypeError(
        "gate must return GateResult or (passed, reason), "
        f"got {type(raw).__name__}"
    )


def _assigned_faults(suite: Suite, gate_name: str) -> list[str]:
    return [
        fault.name
        for fault in suite.faults
        if gate_name in fault.expect_caught_by
    ]


def _outcome_passed(outcomes: Sequence[GateOutcome], gate_name: str) -> bool:
    for outcome in outcomes:
        if outcome.name == gate_name:
            return outcome.passed and outcome.error is None
    return False
