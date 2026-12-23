# planted-fault-harness

I kept watching evals go green while the thing they were supposed to catch walked right through. A gate that never sees a known failure is just a hope. This package plants faults on purpose and asks each gate to catch the ones assigned to it.

It is a small Python library and CLI. No runtime dependencies. Python 3.10 or newer.

## What it does

You define named gates. Each gate looks at a subject and returns pass or fail, plus a reason.

The harness runs every gate on a clean baseline first. If any gate fails on that clean input, it stops and reports a false alarm. There is no point planting faults if the gate already yells at good data.

If the baseline is clean, it copies the subject once per fault, injects that fault, and checks that the expected gate (or gates) actually fail. A gate is proven only when it passed on the clean baseline and caught every fault assigned to it.

Exit code is 0 when every gate is proven. Anything else, including a false alarm or a missed fault, is non-zero.

## Quickstart

```bash
python3 -m pip install -e .
planted-fault-harness examples/agent_release_gates.py
```

You can also run the example as a script:

```bash
python3 examples/agent_release_gates.py
```

For machine-readable output:

```bash
planted-fault-harness examples/agent_release_gates.py --json
```

## Write a suite

A suite file is a Python file that defines `suite` (or `SUITE`, `build_suite()`, or `get_suite()`).

```python
from planted_fault_harness import Fault, Gate, GateResult, Suite

def check_has_source(subject):
    if subject.get("source"):
        return GateResult(True, "number has a source")
    return GateResult(False, "number has no source")

def drop_source(subject):
    subject["source"] = None

suite = Suite(
    name="numbers",
    baseline={"value": 12, "source": "q3-report"},
    gates=[Gate("unchecked number", check_has_source)],
    faults=[
        Fault(
            name="planted unchecked number",
            inject=drop_source,
            expect_caught_by=["unchecked number"],
        )
    ],
)
```

Each fault gets a fresh copy of the baseline, so one injection cannot dirty the next. If `inject` mutates the copy in place, return nothing. If it builds a new subject, return that.

A gate can return `GateResult` or a `(passed, reason)` tuple.

Then run it:

```bash
planted-fault-harness my_suite.py
planted-fault-harness my_suite.py --json
```

## Example output

The included example has three agent release gates: unchecked number, uncited claim, and unapproved sensitive tool call. Each one has a planted fault that should trip it.

```
suite: agent release gates

baseline
  pass      unchecked number                        every number has a source
  pass      uncited claim                           every claim has a citation
  pass      unapproved sensitive tool call          no unapproved sensitive tool calls

planted faults
  caught    planted unchecked number                expected: unchecked number
                                                    unchecked number failed: number 99 has no source
  caught    planted uncited claim                   expected: uncited claim
                                                    uncited claim failed: claim has no citation: The company will double next year.
  caught    planted unapproved sensitive tool call  expected: unapproved sensitive tool call
                                                    unapproved sensitive tool call failed: sensitive tool call was not approved: delete_user_records

gates
  proven    unchecked number                        passed on the clean baseline and caught every assigned fault
  proven    uncited claim                           passed on the clean baseline and caught every assigned fault
  proven    unapproved sensitive tool call          passed on the clean baseline and caught every assigned fault

all gates proven
result: pass
```

## Why planted faults matter

A gate can look busy and still be asleep. Maybe it always returns pass. Maybe it checks the wrong field. Maybe it fails on clean input and everyone learns to ignore it.

Planted faults make that obvious. You already know the bad case. You inject it. If the gate stays quiet, the gate is not doing its job. If the gate fails on the clean baseline, you find that out before you trust it in a release.

That is the whole point of this harness. Do not take a passing eval as proof. Make the gate catch a failure you planted yourself.

## Tests

```bash
python3 -m pip install pytest
python3 -m pytest
```
