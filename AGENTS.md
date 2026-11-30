# AGENTS.md — `demo_lean_tla_python`

Context and onboarding guide for engineers and AI agents working on the **Lean 4 + TLA+ Pragmatic Demo**.

---

## 1. Motivation & Core Idea

This project demonstrates how **TLA+** and **Lean 4** complement each other for a **Python** distributed-systems codebase:

- **TLA+ (`MCSystem.tla`)** models **concurrent interleavings, state transitions, and temporal liveness** across asynchronous services (`C`, `MC`, `MS`), and validates real Python execution traces via **TLC**.
- **Lean 4 (`QueueRouter.lean`, `RetryLogic.lean`)** proves **universal algebraic & algorithmic properties** (for all inputs, no state-space bound) and acts as a **live CLI oracle** (`Main.lean` / `lean-tla-demo`) for differential testing of Python's retry and routing logic.
- **Fixed-Spec Principle:** `MCSystem.tla`, `MCSystem.cfg`, `QueueRouter.lean`, and `RetryLogic.lean` are **immutable ground-truth specifications**. Python code is verified *against* them—never the other way around.

---

## 2. Glossary

### System Entities (Python Services)
| Term | Module | Role |
|---|---|---|
| **C (Client)** | `python/client.py` | Sends numbered requests (`f"{client_id}_{seq} <words>"`) to `MC` (`c1`, `c2`) and checks response ownership (`client_id`, `seq`). |
| **MC (Message Coordinator)** | `python/mc_coordinator.py` | Receives HTTP `POST /send` requests from `C`, maintains a **dedicated FIFO `queue.Queue` and worker thread per `client_id`**, and forwards to `MS` with up to `MAX_RETRIES = 3` retries on other servers. Optionally logs NDJSON trace events (`--trace-file`). |
| **MS (Message Server)** | `python/ms_server.py` | Stateless HTTP echo server (`ms1`, `ms2`, `ms3`) returning `200 OK` or simulated `500 ERR` (`--error-rate`) with configurable latency (`--delay`). |
| **Protocol** | `python/protocol.py` | Shared constants (`MAX_RETRIES = 3`, `HTTP_OK = 200`, `HTTP_ERR = 500`) and JSON request/response helpers. |

### Formal Specifications & Oracles
| Term | File | Purpose |
|---|---|---|
| **`MCSystem.tla` / `.cfg`** | `tla/MCSystem.tla` | TLA+ state machine (`sent`, `queues`, `workerState`, `delivered`). Safety invariants: `TypeInvariant`, `ClientIsolation`, `PerClientFIFO`, `BoundedRetries`. Liveness: `EventualDelivery`, `NonBlockingClients`. |
| **`QueueRouter.lean`** | `lean/LeanTlaDemo/QueueRouter.lean` | Formal proofs of per-client queue isolation (`route_isolation`, `enqueue_preserves_owned`, `enqueue_other_unchanged`, `dequeue_fifo`). |
| **`RetryLogic.lean`** | `lean/LeanTlaDemo/RetryLogic.lean` | Formal proofs of bounded retries (`retries_bounded`, `all_fail_returns_err`) and server exclusion (`pick_other_ne`). |
| **`Main.lean` Oracle** | `lean/Main.lean` | Compiled binary `lean/.lake/build/bin/lean-tla-demo` exposing `--oracle-retries` and `--oracle-pick` for live differential checks from Python. |

### Verification Artifacts & Concepts
| Term | Description |
|---|---|
| **Step 1 (Lean 4 Conformance)** | `python/verify_conformance.py`: checks `MAX_RETRIES == 3`, `pick_other_server != last_server` vs `--oracle-pick`, retry `(outcome, attempts)` vs `--oracle-retries`, and concurrent slow-`c1`/fast-`c2` non-blocking FIFO isolation. |
| **Step 2 (TLA+ Trace Validation)** | `python/trace_to_tla.py`: converts MC's NDJSON trace into a temporary `MCTraceCheck.tla` (`INSTANCE MCSystem`) and runs **TLC** (`deps/tla2tools.jar`) to verify `Init`, `Next`, invariants, `TraceReachedEnd`, and `ConcurrentWorkers`. |
| **`ConcurrentWorkers`** | Temporal property in `MCTraceCheck.tla` requiring multi-client runs (`Cardinality(Clients) >= 2`) to exhibit at least one state where two clients are `"busy"` simultaneously (catches `shared-queue` serialization). |
| **NDJSON Trace** | `/tmp/mc_trace.*.ndjson` emitted by `mc_coordinator.py --trace-file` with events `ClientSend`, `WorkerDequeue`, `WorkerTryFail`, `WorkerTrySuccess`. |
| **Mermaid Trace Diagram** | `docs/samples/tla_traces/mc_trace_<case>.md`: large-font Mermaid `sequenceDiagram` of `C` ↔ `MC` ↔ `MS` workload generated automatically by Step 2. |
| **`--simulate-bug` ("Break & Catch")** | Zero-edit fault-injection flag on `mc_coordinator.py` / `verify_python.py` to demonstrate formal specs catching regressions: `none`, `same-server`, `exceed-retries`, `shared-queue`. |

---

## 3. Directory Map

```text
.
├── AGENTS.md                       # This file
├── README.md                       # Quickstart & usage guide
├── deps/tla2tools.jar              # Bundled TLC model checker
├── docs/
│   ├── brd/                        # Business requirements (BRD001, BRD002)
│   ├── prd/                        # Product requirements (PRD001, PRD002)
│   └── samples/tla_traces/         # Generated Mermaid sequence diagrams per case
├── lean/                           # Lean 4 project (Lake + Main.lean + LeanTlaDemo/)
├── python/                         # Python services + verification & trace tooling
│   ├── client.py / ms_server.py / mc_coordinator.py / protocol.py
│   ├── verify_conformance.py       # Step 1: Lean 4 oracle & concurrency checks
│   ├── trace_to_tla.py             # Step 2: NDJSON -> TLC trace check + Mermaid export
│   ├── verify_python.py            # Single-case runner (Step 1 + Step 2)
│   └── verify_all.py               # 4-case orchestrator with summary table
├── scripts/
│   ├── run_demo.sh                 # GNU screen 3-column live demo
│   ├── run_lean.sh                 # Build & verify Lean 4 proofs
│   ├── run_tla.sh                  # Run TLC model checker on MCSystem.tla
│   └── verify_python.sh            # Thin shell wrapper -> python/verify_python.py
└── tla/                            # Fixed TLA+ spec (MCSystem.tla, MCSystem.cfg)
```

---

## 4. Rules & Gotchas for Agents / Contributors

1. **Do not modify the fixed specs** (`tla/MCSystem.tla`, `tla/MCSystem.cfg`, `lean/LeanTlaDemo/*.lean`) when changing or verifying Python code.
2. **Run verification commands sequentially, never in parallel:** Step 2 binds local ports `19000` (`MC`) and `19001`–`19003` (`MS`). Parallel runs will collide on ports and produce spurious failures. Use `python3 -m python.verify_all` to run all 4 cases sequentially.
3. **Expected exit codes in `verify_python.py`:**
   - `--simulate-bug none`: exits `0` (`PASS`) only if **both** Step 1 and Step 2 pass.
   - `--simulate-bug <bug>`: exits `0` (`DEMO PASS`) when the simulated bug is **caught** (at least one of Step 1 or Step 2 exits non-zero); exits `1` if neither catches it.
4. **Interpreting TLC errors during Step 2 trace replay:**
   - `Error: Deadlock reached.` (exit `11`) means the Python trace attempted a transition forbidden by `MCSystem!Next` (e.g. `same-server` retrying `s = lastServer`, or `exceed-retries` reaching `attempts = 4`). The last printed state is right before the illegal step.
   - `Error: Temporal properties were violated.` (exit `13`) means `TraceReachedEnd` or `ConcurrentWorkers` failed (e.g. `shared-queue` serialized `c1` and `c2` so two workers were never `"busy"` concurrently).
5. **Step 2 `--error-rate` tuning:** `verify_python.py` sets `ms_server --error-rate` to `0.4` (`none`, `shared-queue`), `0.9` (`same-server`), and `1.0` (`exceed-retries`) so Step 2 deterministically exercises the simulated bug paths.

---

## 5. Common Commands

Run from repository root (using `.venv/bin/python3` or activated virtualenv):

```bash
# Full 4-case verification suite (recommended)
python3 -m python.verify_all

# Single verification run (normal or Break & Catch)
python3 -m python.verify_python
python3 -m python.verify_python --simulate-bug same-server
python3 -m python.verify_python --simulate-bug exceed-retries
python3 -m python.verify_python --simulate-bug shared-queue
# (Wrapper ./scripts/verify_python.sh accepts the same flags)

# Standalone formal spec checks & live demo
./scripts/run_tla.sh
./scripts/run_lean.sh
./scripts/run_demo.sh          # --detached / --stop also supported
```

---

## 6. Further Reading

- [README.md](README.md) — User-facing setup, architecture overview, and demo commands
- [BRD001](docs/brd/BRD001-Lean-TLA-demo.md) / [PRD001](docs/prd/PRD001-Lean-TLA-demo.md) — Initial multi-service demo & formal specs
- [BRD002](docs/brd/BRD002-Python-to-proof.md) / [PRD002](docs/prd/PRD002-Python-to-proof.md) — Python-to-proof conformance & trace validation design
- [docs/samples/tla_traces/](docs/samples/tla_traces/) — Sample Mermaid trace diagrams for all 4 cases
