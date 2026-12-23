"""Command line entry point."""

from __future__ import annotations

import argparse
import importlib.util
import sys
from pathlib import Path
from typing import Any

from planted_fault_harness.harness import Suite, run
from planted_fault_harness.report import format_json, format_table


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="planted-fault-harness",
        description=(
            "Run named gates on a clean baseline, then plant faults "
            "and check that the right gates catch them."
        ),
    )
    parser.add_argument("suite_file", help="Python file that defines a Suite")
    parser.add_argument(
        "--json",
        action="store_true",
        help="print structured JSON instead of a table",
    )
    args = parser.parse_args(argv)

    suite_path = Path(args.suite_file)
    if not suite_path.is_file():
        print(f"suite file not found: {suite_path}", file=sys.stderr)
        return 2

    try:
        suite = load_suite(suite_path)
        result = run(suite)
    except Exception as exc:
        print(f"could not run suite: {exc}", file=sys.stderr)
        return 2

    output = format_json(result) if args.json else format_table(result)
    sys.stdout.write(output)
    return result.exit_code


def load_suite(path: Path) -> Suite:
    module_name = f"planted_fault_suite_{path.stem}"
    spec = importlib.util.spec_from_file_location(module_name, path)
    if spec is None or spec.loader is None:
        raise ValueError(f"could not load {path}")

    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    suite = _suite_from_module(module)
    if not isinstance(suite, Suite):
        raise TypeError(
            "suite file must define suite, SUITE, build_suite(), or get_suite()"
        )
    return suite


def _suite_from_module(module: Any) -> Any:
    for attr in ("suite", "SUITE"):
        if hasattr(module, attr):
            value = getattr(module, attr)
            if callable(value) and not isinstance(value, Suite):
                return value()
            return value
    for attr in ("build_suite", "get_suite"):
        if hasattr(module, attr) and callable(getattr(module, attr)):
            return getattr(module, attr)()
    raise ValueError(
        "suite file must define suite, SUITE, build_suite(), or get_suite()"
    )


if __name__ == "__main__":
    raise SystemExit(main())
