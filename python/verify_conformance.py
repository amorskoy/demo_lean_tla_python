"""Checks Python coordinator behavior against the live Lean 4 oracle and fixed specs."""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import Any

try:
    from . import mc_coordinator, protocol
except ImportError:  # pragma: no cover
    import mc_coordinator  # type: ignore
    import protocol  # type: ignore

LEAN_DIR = Path(__file__).resolve().parent.parent / "lean"
LEAN_BIN = LEAN_DIR / ".lake" / "build" / "bin" / "lean-tla-demo"


def _find_lake() -> str | None:
    lake = shutil.which("lake")
    if lake:
        return lake
    elan_lake = Path.home() / ".elan" / "bin" / "lake"
    if elan_lake.is_file():
        return str(elan_lake)
    return None


def ensure_lean_oracle() -> Path:
    if not LEAN_BIN.is_file():
        lake = _find_lake()
        if not lake:
            raise RuntimeError(
                f"Lean oracle binary not found at {LEAN_BIN} and 'lake' is not on PATH."
            )
        print("[conformance] Building Lean 4 oracle (lake build)...", flush=True)
        env = os.environ.copy()
        env["PATH"] = f"{Path(lake).parent}:{env.get('PATH', '')}"
        subprocess.run([lake, "build"], cwd=LEAN_DIR, env=env, check=True)
    return LEAN_BIN


def lean_oracle_retries(lean_bin: Path, max_retries: int, outcomes: list[str]) -> tuple[str, int]:
    csv = ",".join(outcomes)
    proc = subprocess.run(
        [str(lean_bin), "--oracle-retries", str(max_retries), csv],
        text=True,
        capture_output=True,
        check=True,
    )
    out_str, attempts_str = proc.stdout.strip().split(",", 1)
    return out_str, int(attempts_str)


def lean_oracle_pick(lean_bin: Path, failed: str, servers: list[str]) -> str:
    proc = subprocess.run(
        [str(lean_bin), "--oracle-pick", failed, ",".join(servers)],
        text=True,
        capture_output=True,
        check=True,
    )
    return proc.stdout.strip()


def check_constants() -> None:
    if protocol.MAX_RETRIES != 3:
        raise AssertionError(
            f"Constant mismatch: protocol.MAX_RETRIES={protocol.MAX_RETRIES}, expected 3"
        )
    print("[conformance] PASS: protocol.MAX_RETRIES == 3", flush=True)


def check_pick_other_server(lean_bin: Path, simulate_bug: str) -> None:
    servers = ["http://127.0.0.1:8001", "http://127.0.0.1:8002", "http://127.0.0.1:8003"]
    lean_chosen = lean_oracle_pick(lean_bin, servers[0], servers)
    assert lean_chosen != servers[0] and lean_chosen in servers

    allow_same = simulate_bug == "same-server"
    for _ in range(50):
        chosen = mc_coordinator.pick_other_server(servers, servers[0], allow_same=allow_same)
        if chosen == servers[0]:
            raise AssertionError(
                f"pick_other_ne violated: Python returned failed server {chosen} "
                f"(Lean 4 oracle chose {lean_chosen})"
            )
    print(
        f"[conformance] PASS: pick_other_server != last_server "
        f"(matched Lean 4 oracle RetryLogic.pick_other_ne, e.g. {lean_chosen})",
        flush=True,
    )


def check_retry_bounds(lean_bin: Path, simulate_bug: str) -> None:
    orig_forward = mc_coordinator.forward_to_ms
    servers = ["ms1", "ms2", "ms3"]
    scenarios = [
        ("immediate_ok", ["ok"]),
        ("ok_on_3rd_try", ["err", "err", "ok", "err"]),
        ("all_fail", ["err", "err", "err", "err", "err", "err"]),
    ]

    try:
        for name, script in scenarios:
            lean_out, lean_attempts = lean_oracle_retries(lean_bin, protocol.MAX_RETRIES, script)
            idx = 0

            def fake_ms(ms_url: str, payload: dict[str, Any], timeout: float = 5.0) -> dict[str, Any]:
                nonlocal idx
                step = script[idx] if idx < len(script) else "err"
                idx += 1
                code = 200 if step == "ok" else 500
                return protocol.make_response(
                    payload["client_id"], payload["seq"], ms_url, code, step.upper()
                )

            mc_coordinator.forward_to_ms = fake_ms
            coord = mc_coordinator.MessageCoordinator(servers=servers, simulate_bug=simulate_bug)
            resp = coord._process_with_retries(protocol.make_request("c1", 1, f"c1_1 {name}"))
            py_out = "ok" if resp["response_code"] == 200 else "err"
            py_attempts = idx

            if (py_out, py_attempts) != (lean_out, lean_attempts):
                raise AssertionError(
                    f"Lean 4 oracle mismatch on '{name}': "
                    f"Python=({py_out}, {py_attempts}) != Lean4=({lean_out}, {lean_attempts})"
                )
    finally:
        mc_coordinator.forward_to_ms = orig_forward

    print(
        "[conformance] PASS: Python retry outcomes & attempt counts match live Lean 4 oracle "
        "(RetryLogic.runRetries)",
        flush=True,
    )


def check_isolation_fifo_nonblocking(simulate_bug: str) -> None:
    orig_forward = mc_coordinator.forward_to_ms
    servers = ["ms1", "ms2", "ms3"]
    c1_results: list[dict[str, Any]] = []
    c2_results: list[dict[str, Any]] = []
    finish_order: list[str] = []
    order_lock = threading.Lock()

    try:
        def fake_timed(ms_url: str, payload: dict[str, Any], timeout: float = 5.0) -> dict[str, Any]:
            delay = 0.4 if payload["client_id"] == "c1" else 0.01
            time.sleep(delay)
            return protocol.make_response(
                payload["client_id"], payload["seq"], ms_url, 200, f"Reply {payload['message']}"
            )

        mc_coordinator.forward_to_ms = fake_timed
        coord = mc_coordinator.MessageCoordinator(servers=servers, simulate_bug=simulate_bug)

        def run_c1() -> None:
            for seq in (1, 2):
                r = coord.submit(protocol.make_request("c1", seq, f"c1_{seq} slow"))
                c1_results.append(r)
            with order_lock:
                finish_order.append("c1")

        def run_c2() -> None:
            time.sleep(0.05)  # ensure c1 is already in-flight / queued first
            for seq in (1, 2):
                r = coord.submit(protocol.make_request("c2", seq, f"c2_{seq} fast"))
                c2_results.append(r)
            with order_lock:
                finish_order.append("c2")

        t1 = threading.Thread(target=run_c1)
        t2 = threading.Thread(target=run_c2)
        t1.start()
        t2.start()
        t1.join(timeout=10)
        t2.join(timeout=10)

        assert [r["client_id"] for r in c1_results] == ["c1", "c1"], "route_isolation violated for c1"
        assert [r["client_id"] for r in c2_results] == ["c2", "c2"], "route_isolation violated for c2"
        assert [r["seq"] for r in c1_results] == [1, 2], "dequeue_fifo violated for c1"
        assert [r["seq"] for r in c2_results] == [1, 2], "dequeue_fifo violated for c2"
        if finish_order != ["c2", "c1"]:
            raise AssertionError(
                f"Non-blocking queue isolation violated (enqueue_other_unchanged): "
                f"expected c2 to finish before slow c1, got finish_order={finish_order}"
            )
    finally:
        mc_coordinator.forward_to_ms = orig_forward

    print(
        "[conformance] PASS: per-client isolation, FIFO ordering, and non-blocking queues "
        "match QueueRouter.lean",
        flush=True,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Verify Python logic against live Lean 4 oracle")
    parser.add_argument(
        "--simulate-bug",
        choices=mc_coordinator.SIMULATE_BUG_MODES,
        default="none",
        help="Optional bug simulation mode for Break-and-Catch demo",
    )
    args = parser.parse_args()

    try:
        lean_bin = ensure_lean_oracle()
        check_constants()
        check_pick_other_server(lean_bin, args.simulate_bug)
        check_retry_bounds(lean_bin, args.simulate_bug)
        check_isolation_fifo_nonblocking(args.simulate_bug)
    except (AssertionError, RuntimeError, subprocess.CalledProcessError) as exc:
        print(f"[conformance] FAIL: {exc}", file=sys.stderr)
        sys.exit(1)

    print("[conformance] ALL CHECKS PASSED.", flush=True)


if __name__ == "__main__":
    main()
