from __future__ import annotations

import copy

from planted_fault_harness import Fault, Gate, GateResult, Suite, run

from tests.helpers import always_pass, fail_if_flag, make_suite, set_flag


def test_clean_baseline_and_caught_fault_proves_gate():
    result = run(make_suite())

    assert result.passed is True
    assert result.exit_code == 0
    assert result.false_alarm is False
    assert result.stopped_early is False
    assert result.baseline[0].passed is True
    assert result.faults[0].caught is True
    assert result.gates[0].proven is True
    assert result.message == "all gates proven"


def test_false_alarm_stops_before_planting_faults():
    planted = {"count": 0}

    def inject(subject):
        planted["count"] += 1
        subject["broken"] = True

    suite = make_suite(
        baseline={"broken": True},
        faults=[
            Fault(
                name="plant broken",
                inject=inject,
                expect_caught_by=["finds broken"],
            )
        ],
    )
    result = run(suite)

    assert result.passed is False
    assert result.exit_code == 1
    assert result.false_alarm is True
    assert result.stopped_early is True
    assert result.faults == []
    assert planted["count"] == 0
    assert result.gates[0].proven is False
    assert "false alarm" in result.message
    assert "finds broken" in result.message


def test_missed_fault_leaves_gate_unproven():
    suite = make_suite(
        gates=[Gate("finds broken", always_pass("I never look"))],
    )
    result = run(suite)

    assert result.passed is False
    assert result.exit_code == 1
    assert result.false_alarm is False
    assert result.faults[0].caught is False
    assert result.faults[0].missed_gates == ["finds broken"]
    assert result.gates[0].proven is False
    assert result.gates[0].missed_faults == ["plant broken"]
    assert "missed fault" in result.message


def test_gate_error_on_baseline_is_treated_as_false_alarm():
    def boom(subject):
        raise RuntimeError("checker crashed")

    suite = make_suite(gates=[Gate("finds broken", boom)])
    result = run(suite)

    assert result.passed is False
    assert result.false_alarm is True
    assert result.stopped_early is True
    assert result.baseline[0].error is not None
    assert "RuntimeError" in result.baseline[0].reason
    assert result.faults == []
    assert "errored on the clean baseline" in result.message


def test_gate_error_on_planted_fault_is_not_a_catch():
    def check(subject):
        if subject.get("broken"):
            raise ValueError("bad input")
        return GateResult(True, "clean")

    suite = make_suite(gates=[Gate("finds broken", check)])
    result = run(suite)

    assert result.passed is False
    assert result.faults[0].caught is False
    assert result.faults[0].error_gates == ["finds broken"]
    assert result.gates[0].proven is False


def test_gate_returning_wrong_type_is_an_error():
    suite = make_suite(gates=[Gate("finds broken", lambda subject: "nope")])
    result = run(suite)

    assert result.passed is False
    assert result.baseline[0].error is not None
    assert "TypeError" in result.baseline[0].reason


def test_tuple_return_is_accepted():
    def check(subject):
        if subject.get("broken"):
            return False, "broken flag is set"
        return True, "no broken flag"

    suite = make_suite(gates=[Gate("finds broken", check)])
    result = run(suite)

    assert result.passed is True
    assert result.gates[0].proven is True


def test_mutation_isolation_uses_fresh_copies():
    seen = []

    def inject_broken(subject):
        seen.append(("broken", copy.deepcopy(subject), id(subject)))
        subject["broken"] = True
        subject["trail"].append("broken")

    def inject_other(subject):
        seen.append(("other", copy.deepcopy(subject), id(subject)))
        subject["other"] = True
        subject["trail"].append("other")

    baseline = {"broken": False, "other": False, "trail": []}
    suite = Suite(
        name="isolation",
        baseline=baseline,
        gates=[
            Gate("finds broken", fail_if_flag("broken", "broken flag is set")),
            Gate("finds other", fail_if_flag("other", "other flag is set")),
        ],
        faults=[
            Fault("plant broken", inject_broken, ["finds broken"]),
            Fault("plant other", inject_other, ["finds other"]),
        ],
    )

    result = run(suite)

    assert result.passed is True
    assert baseline == {"broken": False, "other": False, "trail": []}
    assert seen[0][1] == {"broken": False, "other": False, "trail": []}
    assert seen[1][1] == {"broken": False, "other": False, "trail": []}
    assert seen[0][2] != seen[1][2]
    assert seen[0][2] != id(baseline)


def test_inject_can_return_a_new_subject():
    def inject(subject):
        mutated = copy.deepcopy(subject)
        mutated["broken"] = True
        return mutated

    suite = make_suite(
        faults=[
            Fault("plant broken", inject, ["finds broken"]),
        ]
    )
    result = run(suite)
    assert result.passed is True


def test_one_fault_can_require_two_gates():
    def inject(subject):
        subject["broken"] = True
        subject["other"] = True

    suite = Suite(
        name="two gates",
        baseline={"broken": False, "other": False},
        gates=[
            Gate("finds broken", fail_if_flag("broken", "broken flag is set")),
            Gate("finds other", fail_if_flag("other", "other flag is set")),
        ],
        faults=[
            Fault("plant both", inject, ["finds broken", "finds other"]),
        ],
    )
    result = run(suite)

    assert result.passed is True
    assert result.faults[0].caught is True
    assert all(gate.proven for gate in result.gates)


def test_fault_is_missed_if_only_one_of_two_expected_gates_catches_it():
    def inject(subject):
        subject["broken"] = True
        subject["other"] = True

    suite = Suite(
        name="partial catch",
        baseline={"broken": False, "other": False},
        gates=[
            Gate("finds broken", fail_if_flag("broken", "broken flag is set")),
            Gate("finds other", always_pass("skipped")),
        ],
        faults=[
            Fault("plant both", inject, ["finds broken", "finds other"]),
        ],
    )
    result = run(suite)

    assert result.passed is False
    assert result.faults[0].caught is False
    assert result.faults[0].missed_gates == ["finds other"]
    proven = {gate.name: gate.proven for gate in result.gates}
    assert proven["finds broken"] is True
    assert proven["finds other"] is False


def test_gate_with_no_assigned_fault_is_unproven():
    suite = Suite(
        name="idle gate",
        baseline={"broken": False},
        gates=[
            Gate("finds broken", fail_if_flag("broken", "broken flag is set")),
            Gate("never tested", always_pass()),
        ],
        faults=[
            Fault("plant broken", set_flag("broken"), ["finds broken"]),
        ],
    )
    result = run(suite)

    assert result.passed is False
    reports = {gate.name: gate for gate in result.gates}
    assert reports["finds broken"].proven is True
    assert reports["never tested"].proven is False
    assert "no planted fault assigned" in reports["never tested"].reason


def test_unknown_expected_gate_is_rejected():
    suite = make_suite(
        faults=[
            Fault("plant broken", set_flag("broken"), ["missing gate"]),
        ]
    )
    try:
        run(suite)
    except ValueError as exc:
        assert "unknown gate" in str(exc)
    else:
        raise AssertionError("expected ValueError")


def test_baseline_gate_mutation_does_not_leak_into_faults():
    def check(subject):
        subject["seen_by_gate"] = True
        if subject.get("broken"):
            return GateResult(False, "broken")
        return GateResult(True, "clean")

    baseline = {"broken": False}
    suite = make_suite(
        baseline=baseline,
        gates=[Gate("finds broken", check)],
    )
    result = run(suite)

    assert result.passed is True
    assert baseline == {"broken": False}
