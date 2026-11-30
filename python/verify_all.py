"""Orchestrator running all 4 verification cases from README section 4."""

from __future__ import annotations

import sys

try:
    from . import mc_coordinator, verify_python
except ImportError:  # pragma: no cover
    import mc_coordinator  # type: ignore
    import verify_python  # type: ignore


def main() -> None:
    cases = list(mc_coordinator.SIMULATE_BUG_MODES)
    results: list[verify_python.VerificationResult] = []

    for idx, mode in enumerate(cases, start=1):
        print(f"\n==================== Case {idx}/{len(cases)}: simulate_bug={mode} ====================", flush=True)
        res = verify_python.run_verification(simulate_bug=mode)
        results.append(res)

    print("\n==================== Full Verification Suite Summary ====================", flush=True)
    print(f"{'Case':<16} {'Step 1 (Lean 4)':<22} {'Step 2 (TLA+)':<22} {'Result'}", flush=True)
    print("-" * 74, flush=True)

    all_ok = True
    for res in results:
        s1 = "PASS (0)" if res.step1_rc == 0 else f"CAUGHT ({res.step1_rc})"
        s2 = "PASS (0)" if res.step2_rc == 0 else f"CAUGHT ({res.step2_rc})"
        if res.simulate_bug == "none":
            verdict = "PASS" if res.passed else "FAIL"
        else:
            verdict = "DEMO PASS" if res.passed else "FAIL"
        if not res.passed:
            all_ok = False
        print(f"{res.simulate_bug:<16} {s1:<22} {s2:<22} {verdict}", flush=True)

    print("-" * 74, flush=True)
    if all_ok:
        print("=== ALL 4 VERIFICATION CASES PASSED ===", flush=True)
        sys.exit(0)
    print("=== VERIFICATION SUITE FAILED ===", file=sys.stderr, flush=True)
    sys.exit(1)


if __name__ == "__main__":
    main()
