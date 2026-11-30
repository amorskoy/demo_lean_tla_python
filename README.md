# Lean 4 + TLA+ Pragmatic Demo

A minimal, self-contained demo for Python engineers showing how **TLA+** and **Lean 4** complement each other when designing and verifying a concurrent messaging system.

- **Business Requirements:** [BRD001-Lean-TLA-demo.md](docs/brd/BRD001-Lean-TLA-demo.md)
- **Product Requirements:** [PRD001-Lean-TLA-demo.md](docs/prd/PRD001-Lean-TLA-demo.md)

---

## Architecture

```text
MS1 (127.0.0.1:8001) <---+
MS2 (127.0.0.1:8002) <---+---> MC1 (127.0.0.1:8000) <---+---> C1 (client_id="c1")
MS3 (127.0.0.1:8003) <---+                              +---> C2 (client_id="c2")
```

- **MS (`ms_server.py`):** Message Server (`MS1`, `MS2`, `MS3`). Echoes messages as JSON (`message`, `response_code`) and simulates configurable delays and internal `500` errors.
- **MC (`mc_coordinator.py`):** Message Coordinator (`MC1`). Maintains a dedicated FIFO `queue.Queue` and worker thread per `client_id`, and retries `MS` errors up to 3 times on other random `MS` instances.
- **C (`client.py`):** Clients (`C1`, `C2`). Send numbered random messages (`f"{client_id}_{seq} ..."`) and verify response ownership and FIFO order.

---

## How TLA+ and Lean 4 Complement Each Other

| Property (from BRD) | TLA+ (`MCSystem.tla`) | Lean 4 (`QueueRouter.lean` / `RetryLogic.lean`) |
|---|---|---|
| Every `C` receives a response to every message | `EventualDelivery` (temporal liveness under fairness) | `retries_bounded` (guaranteed termination in ≤ 4 attempts) |
| Clients never receive other clients' messages | `ClientIsolation` (invariant over concurrent interleavings) | `route_isolation` & `enqueue_preserves_owned` (for all inputs) |
| Per-client FIFO order | `PerClientFIFO` (invariant across async queues) | `dequeue_fifo` (head-of-list FIFO theorem) |
| Separate queues per client (non-blocking) | `NonBlockingClients` (progress of `c2` while `c1` retries) | `enqueue_other_unchanged` & `dequeue_other_unchanged` |
| Up to 3 retries to other random `MS` on error | `BoundedRetries` & `s /= lastServer` | `retries_bounded`, `all_fail_returns_err`, `pick_other_ne` |

---

## Prerequisites

- **Python demo:** Python 3.10+ (stdlib-only; `pip install -r requirements.txt`) and GNU `screen`.
- **TLA+ verification:** Java 11+ (`tla2tools.jar` is included under `deps/tla2tools.jar`; override with `TLA2TOOLS_JAR` if needed).
- **Lean 4 proofs:** Lean 4 / `lake` (via `elan`).

---

## Running the Demo & Proofs

### 1. Live Python Demo (`screen` orchestrator)
Starts `MS1`, `MS2`, `MS3`, `MC1`, `C1`, and `C2` in 3 vertical `screen` regions (`MS` x3, `MC` x1, `C` x2):
```bash
./scripts/run_demo.sh
```
Useful flags:
- `./scripts/run_demo.sh --detached` — start in background (`screen -r lean_tla_demo` to attach)
- `./scripts/run_demo.sh --stop` — stop the demo session

### 2. TLA+ Model Checking (TLC)
Uses `deps/tla2tools.jar` automatically:
```bash
./scripts/run_tla.sh
```

### 3. Lean 4 Formal Proofs
```bash
./scripts/run_lean.sh
```

### 4. Verify Python Against Fixed TLA+ and Lean 4 Specs
Checks the Python implementation against the **unmodified** `MCSystem.tla` and `LeanTlaDemo/*.lean` specs (via Lean 4 conformance checks + TLC runtime trace validation):
```bash
python3 -m python.verify_python
# or via the shell wrapper:
./scripts/verify_python.sh
```

Run the full 4-case verification suite (`none` + all 3 Break & Catch simulations) with a summary table:
```bash
python3 -m python.verify_all
```

#### "Break & Catch" Demo (no source edits required)
Simulate regressions via `--simulate-bug` and watch both Lean 4 and TLA+ catch them (exits `0` with `DEMO PASS` when the simulated violation is caught):
```bash
# 1. Retry picks the same failed MS server (violates RetryLogic.pick_other_ne & MCSystem!Next)
python3 -m python.verify_python --simulate-bug same-server

# 2. Retry count exceeds MAX_RETRIES=3 (violates RetryLogic.retries_bounded & MCSystem!BoundedRetries)
python3 -m python.verify_python --simulate-bug exceed-retries

# 3. Clients share one queue so slow c1 blocks fast c2 (violates QueueRouter.enqueue_other_unchanged & ConcurrentWorkers)
python3 -m python.verify_python --simulate-bug shared-queue
```

#### Trace Visualization (Mermaid Sequence Diagrams)
Each Step 2 TLA+ trace validation run automatically renders the recorded `C` ↔ `MC` ↔ `MS` message workload as a large-font Mermaid `sequenceDiagram` in `docs/samples/tla_traces/` (named by case) and prints the path to the console:
- `docs/samples/tla_traces/mc_trace_none.md`
- `docs/samples/tla_traces/mc_trace_same-server.md`
- `docs/samples/tla_traces/mc_trace_exceed-retries.md`
- `docs/samples/tla_traces/mc_trace_shared-queue.md`
