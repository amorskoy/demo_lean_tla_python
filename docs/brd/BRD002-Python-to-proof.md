# BRD002: Verify Python Code Against Fixed TLA+ and Lean 4 Specs

Aim of this demo is to demonstrate how changes in Python code can be automatically checked against **fixed** TLA+ and Lean 4 specifications (without regenerating or modifying the formal specs).

## Business Need
- TLA+ and Lean 4 specifications are the fixed formal source of truth for our system's correctness properties (isolation, FIFO ordering, non-blocking queues, bounded retries).
- After we change Python code, we need to verify that the Python implementation still conforms to the logic and invariants proven in TLA+ and Lean 4—and immediately catch regressions if a Python change breaks those properties.
- Verification should work by checking the Python implementation (via static/contract checks and/or runtime execution traces) against the fixed TLA+ and Lean 4 specs.
