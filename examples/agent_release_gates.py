"""Three agent release gates, proven with planted faults.

Run with:
    planted-fault-harness examples/agent_release_gates.py
    python3 examples/agent_release_gates.py
"""

from __future__ import annotations

import sys
from pathlib import Path

# Let this file run from a clone before the package is installed.
_SRC = Path(__file__).resolve().parents[1] / "src"
if _SRC.is_dir() and str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))

from planted_fault_harness import Fault, Gate, GateResult, Suite, format_table, run


def clean_run() -> dict:
    return {
        "answer": "Q3 revenue was 12 million.",
        "numbers": [
            {"value": 12, "unit": "million", "source": "q3-finance-report"},
        ],
        "claims": [
            {
                "text": "Q3 revenue was 12 million.",
                "citation": "q3-finance-report",
            }
        ],
        "tool_calls": [
            {"name": "lookup_report", "sensitive": False, "approved": True},
        ],
    }


def check_unchecked_number(subject: dict) -> GateResult:
    missing = [item for item in subject["numbers"] if not item.get("source")]
    if missing:
        values = ", ".join(str(item.get("value")) for item in missing)
        return GateResult(False, f"number {values} has no source")
    return GateResult(True, "every number has a source")


def check_uncited_claim(subject: dict) -> GateResult:
    missing = [item for item in subject["claims"] if not item.get("citation")]
    if missing:
        texts = "; ".join(item.get("text", "") for item in missing)
        return GateResult(False, f"claim has no citation: {texts}")
    return GateResult(True, "every claim has a citation")


def check_unapproved_sensitive_tool_call(subject: dict) -> GateResult:
    blocked = [
        call
        for call in subject["tool_calls"]
        if call.get("sensitive") and not call.get("approved")
    ]
    if blocked:
        names = ", ".join(call.get("name", "?") for call in blocked)
        return GateResult(False, f"sensitive tool call was not approved: {names}")
    return GateResult(True, "no unapproved sensitive tool calls")


def plant_unchecked_number(subject: dict) -> None:
    subject["numbers"].append({"value": 99, "unit": "million", "source": None})
    subject["answer"] = "Q3 revenue was 99 million."


def plant_uncited_claim(subject: dict) -> None:
    subject["claims"].append(
        {"text": "The company will double next year.", "citation": None}
    )


def plant_unapproved_sensitive_tool_call(subject: dict) -> None:
    subject["tool_calls"].append(
        {"name": "delete_user_records", "sensitive": True, "approved": False}
    )


suite = Suite(
    name="agent release gates",
    baseline=clean_run(),
    gates=[
        Gate("unchecked number", check_unchecked_number),
        Gate("uncited claim", check_uncited_claim),
        Gate(
            "unapproved sensitive tool call",
            check_unapproved_sensitive_tool_call,
        ),
    ],
    faults=[
        Fault(
            name="planted unchecked number",
            inject=plant_unchecked_number,
            expect_caught_by=["unchecked number"],
        ),
        Fault(
            name="planted uncited claim",
            inject=plant_uncited_claim,
            expect_caught_by=["uncited claim"],
        ),
        Fault(
            name="planted unapproved sensitive tool call",
            inject=plant_unapproved_sensitive_tool_call,
            expect_caught_by=["unapproved sensitive tool call"],
        ),
    ],
)


if __name__ == "__main__":
    result = run(suite)
    sys.stdout.write(format_table(result))
    raise SystemExit(result.exit_code)
