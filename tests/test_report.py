from __future__ import annotations

import json

from planted_fault_harness import format_json, format_table, run

from tests.helpers import make_suite


def test_table_includes_baseline_faults_and_gate_status():
    text = format_table(run(make_suite()))

    assert "suite: demo" in text
    assert "baseline" in text
    assert "pass" in text
    assert "planted faults" in text
    assert "caught" in text
    assert "gates" in text
    assert "proven" in text
    assert "result: pass" in text


def test_json_round_trip_has_stable_keys():
    payload = json.loads(format_json(run(make_suite())))

    assert set(payload) == {
        "suite",
        "passed",
        "exit_code",
        "false_alarm",
        "stopped_early",
        "message",
        "baseline",
        "faults",
        "gates",
    }
    assert payload["baseline"][0]["reason"]
    assert payload["faults"][0]["results"]
