"""Prove release gates by planting faults they are supposed to catch."""

from planted_fault_harness.harness import (
    Fault,
    FaultReport,
    Gate,
    GateOutcome,
    GateReport,
    GateResult,
    Suite,
    SuiteResult,
    run,
)
from planted_fault_harness.report import format_json, format_table

__version__ = "0.1.0"

__all__ = [
    "Fault",
    "FaultReport",
    "Gate",
    "GateOutcome",
    "GateReport",
    "GateResult",
    "Suite",
    "SuiteResult",
    "format_json",
    "format_table",
    "run",
]
