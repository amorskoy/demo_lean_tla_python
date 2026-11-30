# How to Prove a Python Distributed System Correct Using TLA+ and Lean 4

**GitHub Repository:** https://github.com/amorskoy/demo_lean_tla_python

Most teams test distributed Python services with unit tests and integration tests. That works for common cases - until a rare race condition, a retry storm, or a head-of-line blocking bug hits production.

In our open-source **Lean 4 + TLA+ Pragmatic Demo**, we show a practical way to combine **TLA+** and **Lean 4** to verify a real concurrent Python application - without rewriting the app in a functional language.

---

## The Python System

We built a small messaging pipeline in standard-library Python:
- **Clients (`C1`, `C2`):** Send numbered messages and verify that replies arrive in FIFO order and belong to the right client.
- **Message Coordinator (`MC1`):** Maintains a dedicated FIFO queue and worker thread per client, and retries failed requests up to 3 times on other servers.
- **Message Servers (`MS1`, `MS2`, `MS3`):** Echo requests or simulate `500 ERR` failures and network delays.

*(See the live 3-column terminal demo in `docs/publications/intro/src/demo.png`: `MS1–MS3` on the left, `MC1` in the middle managing per-client queues and retries, and `C1–C2` on the right receiving ordered replies.)*

---

## Why Use Both TLA+ and Lean 4?

They cover two different sides of correctness:

1. **TLA+ (`MCSystem.tla`)** models **concurrency and time**.
   It checks all possible interleavings of clients, queues, and workers - proving safety invariants (`ClientIsolation`, `PerClientFIFO`) and liveness (`EventualDelivery`, `NonBlockingClients`).
2. **Lean 4 (`QueueRouter.lean`, `RetryLogic.lean`)** proves **universal algorithmic properties** for *all* possible inputs (no state-space limit).
   For example, `retries_bounded` proves retries never exceed `maxRetries + 1`, and `pick_other_ne` proves failover never picks the same failed server.

*(Explore the full line-by-line and per-block explanations in `docs/explain/tla/` and `docs/explain/lean/`.)*

---

## How Python Is Verified Against Fixed Specs

We follow the **Fixed-Spec Principle**: TLA+ and Lean 4 specs are the immutable ground truth. TLA+ and Lean engineers can independently add new requirements to the specs, and every Python code change is verified against them in two ways:

- **Step 1 - Static & Oracle Checks:** Lean 4 compiles into a CLI oracle (`lean-tla-demo`). Python's retry and server-selection logic is tested directly against it.
- **Step 2 - Live Trace Validation:** Python records NDJSON runtime events, converts them into a TLA+ trace (`trace_to_tla.py`), and runs the **TLC model checker** to confirm the real execution followed `MCSystem.tla` and exercised concurrent workers.

We even include a **"Break & Catch"** mode (`--simulate-bug`) that injects `same-server`, `exceed-retries`, or `shared-queue` bugs - and both Lean 4 and TLA+ catch them automatically.

---

## Automatic Visual Traces (`docs/samples/tla_traces/`)

Reading raw concurrency logs is hard. Every time Step 2 (`trace_to_tla.py`) validates a Python execution trace with TLC, it also automatically renders the `C ↔ MC ↔ MS` message flow as a **Mermaid sequence diagram** under `docs/samples/tla_traces/`.

*(See the visual trace example in `docs/publications/intro/src/trace_none.jpg`, showing `c1` and `c2` sending requests, `MC` dequeuing them concurrently, and `ms1-ms3` handling retries and responses.)* When a regression is caught, engineers get an instant visual timeline of what went wrong.

---

## Automated in GitHub CI

Both formal checks run on every push and pull request:
- `.github/workflows/lean_action_ci.yml` builds and checks all Lean 4 proofs.
- `.github/workflows/tla_ci.yml` runs the TLC model checker on `MCSystem.tla`.

---

## What About Generating Specs From Python Code?

Newer experimental tools - like extracting contracts from Python code, property-based fuzzing, or using AI to generate formal specs - are helpful for exploration. However, they are still immature for high-reliability systems: if your Python code has a bug, generating a spec from it will only formalize the bug. Keeping **fixed, engineer-reviewed specs** as ground truth remains the safest approach.

---

## Coming Next: Modeling the "External Environment"

In our next publications, we plan to model the **external environment** as explicit contract components so we can verify systems under real-world failures:
- Network failures (packet loss, partitions, timeouts)
- Storage consistency (stale reads, replication lag)
- Rate limitations (throttling and backpressure)
- External API service failures
- Race conditions (clock skew and concurrent writes)

What part of distributed system verification do you find hardest in Python?

#FormalMethods #ComputerScience #DistributedSystems #HighReliability #AI #Python #TLAPlus #Lean4
