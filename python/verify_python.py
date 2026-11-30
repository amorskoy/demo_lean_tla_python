"""Python verification runner: Lean 4 conformance checks + TLA+ trace validation."""

from __future__ import annotations

import argparse
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path

try:
    from . import mc_coordinator
except ImportError:  # pragma: no cover
    import mc_coordinator  # type: ignore

REPO_ROOT = Path(__file__).resolve().parent.parent
MERMAID_DIR = Path(__file__).resolve().parent.parent / "docs" / "samples" / "tla_traces"


@dataclass
class VerificationResult:
    simulate_bug: str
    step1_rc: int
    step2_rc: int
    trace_file: Path
    passed: bool


def _terminate_processes(procs: list[subprocess.Popen[bytes]]) -> None:
    for proc in procs:
        if proc.poll() is None:
            proc.terminate()
    for proc in procs:
        if proc.poll() is None:
            try:
                proc.wait(timeout=3.0)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()


def run_verification(
    simulate_bug: str = "none",
    python_bin: str | None = None,
) -> VerificationResult:
    py = python_bin or sys.executable

    print(
        f"=== Step 1: Lean 4 Conformance & Invariant Checks (simulate_bug={simulate_bug}) ===",
        flush=True,
    )
    step1 = subprocess.run(
        [py, "-m", "python.verify_conformance", "--simulate-bug", simulate_bug],
        cwd=REPO_ROOT,
    )
    step1_rc = step1.returncode

    print("", flush=True)
    print("=== Step 2: TLA+ Runtime Trace Validation against fixed MCSystem.tla ===", flush=True)

    with tempfile.NamedTemporaryFile(
        prefix="mc_trace.", suffix=".ndjson", dir="/tmp", delete=False
    ) as tf:
        trace_file = Path(tf.name)

    error_rate = "0.4"
    if simulate_bug == "exceed-retries":
        # Force retries to exceed MaxRetries=3 deterministically during Step 2 trace validation
        error_rate = "1.0"
    elif simulate_bug == "same-server":
        # Increase retry frequency so Step 2 reliably exercises same-server retries
        error_rate = "0.9"

    bg_procs: list[subprocess.Popen[bytes]] = []
    client_procs: list[subprocess.Popen[bytes]] = []

    try:
        for sid, port in (("ms1", 19001), ("ms2", 19002), ("ms3", 19003)):
            bg_procs.append(
                subprocess.Popen(
                    [
                        py,
                        "-m",
                        "python.ms_server",
                        "--server-id",
                        sid,
                        "--port",
                        str(port),
                        "--error-rate",
                        error_rate,
                        "--delay",
                        "0.15",
                    ],
                    cwd=REPO_ROOT,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
            )
        time.sleep(0.4)

        bg_procs.append(
            subprocess.Popen(
                [
                    py,
                    "-m",
                    "python.mc_coordinator",
                    "--port",
                    "19000",
                    "--servers",
                    "http://127.0.0.1:19001,http://127.0.0.1:19002,http://127.0.0.1:19003",
                    "--trace-file",
                    str(trace_file),
                    "--simulate-bug",
                    simulate_bug,
                ],
                cwd=REPO_ROOT,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        )
        time.sleep(0.4)

        for cid in ("c1", "c2"):
            client_procs.append(
                subprocess.Popen(
                    [
                        py,
                        "-m",
                        "python.client",
                        "--client-id",
                        cid,
                        "--mc-url",
                        "http://127.0.0.1:19000",
                        "--count",
                        "3",
                        "--interval",
                        "0.05",
                    ],
                    cwd=REPO_ROOT,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
            )

        for cp in client_procs:
            cp.wait()
    finally:
        _terminate_processes(client_procs + bg_procs)

    mermaid_file = MERMAID_DIR / f"mc_trace_{simulate_bug}.md"
    step2 = subprocess.run(
        [
            py,
            "-m",
            "python.trace_to_tla",
            "--trace-file",
            str(trace_file),
            "--simulate-bug",
            simulate_bug,
            "--mermaid-out",
            str(mermaid_file),
        ],
        cwd=REPO_ROOT,
    )
    step2_rc = step2.returncode

    print("", flush=True)
    print(f"=== Verification Summary (simulate_bug={simulate_bug}) ===", flush=True)
    print(f"Trace file kept for inspection: {trace_file}", flush=True)
    print(f"Mermaid diagram saved to:       {mermaid_file}", flush=True)
    print(
        f"  Step 1 (Lean 4 conformance): {'PASS' if step1_rc == 0 else f'CAUGHT VIOLATION (exit={step1_rc})'}",
        flush=True,
    )
    print(
        f"  Step 2 (TLA+ trace check):   {'PASS' if step2_rc == 0 else f'CAUGHT VIOLATION (exit={step2_rc})'}",
        flush=True,
    )

    if simulate_bug == "none":
        passed = step1_rc == 0 and step2_rc == 0
        if passed:
            print(
                "=== PASS: Python implementation conforms to fixed TLA+ and Lean 4 specs ===",
                flush=True,
            )
        else:
            print(
                "=== FAIL: Verification failed (see Step 1 / Step 2 errors above) ===",
                file=sys.stderr,
                flush=True,
            )
    else:
        passed = step1_rc != 0 or step2_rc != 0
        if passed:
            print(
                f"  Note: In '--simulate-bug {simulate_bug}' mode, catching a violation is expected.",
                flush=True,
            )
            print(
                f"=== DEMO PASS: Simulated bug '{simulate_bug}' was caught as expected ===",
                flush=True,
            )
        else:
            print(
                f"=== FAIL: Simulated bug '{simulate_bug}' was NOT caught by either Lean 4 or TLA+ ===",
                file=sys.stderr,
                flush=True,
            )

    return VerificationResult(
        simulate_bug=simulate_bug,
        step1_rc=step1_rc,
        step2_rc=step2_rc,
        trace_file=trace_file,
        passed=passed,
    )


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Verify Python implementation against fixed Lean 4 and TLA+ specs"
    )
    parser.add_argument(
        "--simulate-bug",
        choices=mc_coordinator.SIMULATE_BUG_MODES,
        default="none",
        help="Optional bug simulation mode for Break-and-Catch demo",
    )
    args = parser.parse_args()

    result = run_verification(simulate_bug=args.simulate_bug)
    sys.exit(0 if result.passed else 1)


if __name__ == "__main__":
    main()
