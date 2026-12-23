from __future__ import annotations

from planted_fault_harness import Fault, Gate, GateResult, Suite


def always_pass(reason: str = "looks fine"):
    def check(subject):
        return GateResult(True, reason)

    return check


def fail_if_flag(flag: str, reason: str):
    def check(subject):
        if subject.get(flag):
            return GateResult(False, reason)
        return GateResult(True, f"no {flag}")

    return check


def set_flag(flag: str):
    def inject(subject):
        subject[flag] = True

    return inject


def make_suite(
    *,
    baseline=None,
    gates=None,
    faults=None,
    name="demo",
) -> Suite:
    if baseline is None:
        baseline = {"broken": False, "other": False}
    if gates is None:
        gates = [
            Gate("finds broken", fail_if_flag("broken", "broken flag is set")),
        ]
    if faults is None:
        faults = [
            Fault(
                name="plant broken",
                inject=set_flag("broken"),
                expect_caught_by=["finds broken"],
            )
        ]
    return Suite(name=name, baseline=baseline, gates=gates, faults=faults)
