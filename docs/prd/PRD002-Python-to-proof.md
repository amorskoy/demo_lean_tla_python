# PRD002: Verify Python Code Against Fixed TLA+ and Lean 4 Specs

**Source BRD:** [BRD002-Python-to-proof.md](../brd/BRD002-Python-to-proof.md)  
**Builds on:** [PRD001-Lean-TLA-demo.md](PRD001-Lean-TLA-demo.md)

---

## 1. Objective
Verify that changes to the **Python** services (`MS`, `MC`, `C`) still conform to the **fixed, unmodified** TLA+ (`MCSystem.tla`) and Lean 4 (`QueueRouter.lean`, `RetryLogic.lean`) specifications.

### Core Principle (KISS)
- **Fixed Formal Specs:** `tla/MCSystem.tla` and `lean/LeanTlaDemo/*.lean` are **never regenerated or modified** by this workflow.
- **Two Verification Channels:**
  1. **TLA+ Trace Validation (Runtime Behavior -> TLC):** Python emits a lightweight NDJSON execution trace during a short multi-client run; TLC checks that the recorded Python trace is a valid behavior of `MCSystem.tla` (`Init`, `Next`, `TypeInvariant`, `ClientIsolation`, `PerClientFIFO`, `BoundedRetries`).
  2. **Lean 4 Conformance & Contract Checks (Python Logic -> Lean Oracle):** A Python verification suite checks Python's constants, queue routing, and retry behavior against the proven Lean 4 model (`lean-tla-demo` + invariant assertions), catching regressions such as exceeding `MAX_RETRIES`, retrying the same `MS`, or leaking/blocking across clients.

---

## 2. Target Directory & Module Additions

Additions/updates:

```text
.
├── docs/
│   ├── brd/
│   │   └── BRD002-Python-to-proof.md
│   └── prd/
│       └── PRD002-Python-to-proof.md      # This document
├── python/
│   ├── mc_coordinator.py                  # Add optional --trace-file NDJSON state-transition logging
│   ├── trace_to_tla.py                    # Converts Python NDJSON trace -> temp TLA+ trace check & runs TLC
│   ├── verify_conformance.py              # Checks Python logic & runtime behavior against Lean 4 & invariants
│   ├── verify_python.py                   # Single-mode verification runner (Lean 4 conformance + TLA+ trace check)
│   └── verify_all.py                      # Orchestrator running all 4 verification cases with summary table
├── scripts/
│   └── verify_python.sh                   # Thin shell wrapper delegating to python3 -m python.verify_python
└── README.md                              # Updated with "Verify Python Against Fixed Specs" & Break-and-Catch demo
```

*(Note: `MCSystem.tla`, `MCSystem.cfg`, `QueueRouter.lean`, and `RetryLogic.lean` remain untouched.)*

---

## 3. Module Specifications

### 3.1 `mc_coordinator.py` (Optional Trace Hook & Demo Bug-Simulation Flag)
- Add optional CLI flag `--trace-file <path>` (default: disabled/`None`, zero overhead in normal demo runs).
- Add optional CLI flag `--simulate-bug <none|same-server|exceed-retries|shared-queue>` (default: `none`), purely for the "Break & Catch" demo so regressions can be demonstrated without editing or monkey-patching Python source files:
  - `same-server`: `pick_other_server` is allowed to pick `last_server` on retry (violates `MCSystem!WorkerTryFail`/`WorkerTrySuccess` and `RetryLogic.pick_other_ne`).
  - `exceed-retries`: allows `max_retries + 2` retries instead of `max_retries` (violates `MCSystem!BoundedRetries` and `RetryLogic.retries_bounded`).
  - `shared-queue`: routes all clients through one shared `queue.Queue` instead of per-client queues (violates `QueueRouter.enqueue_other_unchanged` / non-blocking isolation).
- When `--trace-file` is enabled, `MessageCoordinator` appends thread-safe NDJSON records for each protocol step matching `MCSystem.tla` actions:
  - `{"event": "ClientSend", "client_id": ..., "seq": ...}`
  - `{"event": "WorkerDequeue", "client_id": ..., "seq": ...}`
  - `{"event": "WorkerTrySuccess", "client_id": ..., "seq": ..., "server": ...}`
  - `{"event": "WorkerTryFail", "client_id": ..., "seq": ..., "server": ..., "attempt": ..., "exhausted": ...}`

### 3.2 `python/trace_to_tla.py`
Uses Python stdlib (`json`, `pathlib`, `subprocess`, `tempfile`) + bundled `deps/tla2tools.jar`:
1. Reads the NDJSON trace produced by `mc_coordinator.py`.
2. Reconstructs the sequence of `MCSystem.tla` states (`sent`, `queues`, `workerState`, `delivered`) and writes a temporary TLA+ trace-check module in `/tmp` that `EXTENDS MCSystem` (leaving `MCSystem.tla` untouched).
3. Invokes TLC (`tla2tools.jar`) to verify that:
   - State 1 satisfies `MCSystem!Init`.
   - Every consecutive transition `(s[i], s[i+1])` satisfies `MCSystem!Next`.
   - Every state `s[i]` satisfies `TypeInvariant`, `ClientIsolation`, `PerClientFIFO`, and `BoundedRetries`.
   - Temporal properties `TraceReachedEnd` and `ConcurrentWorkers` hold (catching `shared-queue` serialization when `Cardinality(Clients) >= 2`).
4. Renders a large-font Mermaid `sequenceDiagram` of the `C` ↔ `MC` ↔ `MS` workload to `docs/samples/tla_traces/mc_trace_<simulate_bug>.md` (configurable via `--mermaid-out` / `--simulate-bug`) and prints the saved path to the console.
5. Exits `0` if TLC accepts the Python trace; exits non-zero with TLC's counterexample (and explanatory notes for `Deadlock reached` / `Temporal properties were violated`) if Python violated the TLA+ spec.

### 3.3 `python/verify_conformance.py` & `Main.lean` Oracle
- `lean/Main.lean` (`lean-tla-demo`) exposes lightweight CLI oracle flags (while `QueueRouter.lean` and `RetryLogic.lean` remain untouched):
  - `--oracle-retries <maxRetries> <outcomes_csv>`: runs Lean 4's verified `RetryLogic.runRetries` and prints `<outcome>,<attempts>`.
  - `--oracle-pick <failed> <servers_csv>`: runs Lean 4's verified `RetryLogic.pickOtherServer` and prints the chosen server.
- `verify_conformance.py` uses Python stdlib (`subprocess` / `json` / `threading`), accepting optional `--simulate-bug <none|same-server|exceed-retries|shared-queue>` (default `none`):
1. **Constant & Structural Alignment:**
   - Asserts `protocol.MAX_RETRIES == 3` (matching `MCSystem.cfg` and `RetryLogic.lean`).
   - Tests `pick_other_server` across server lists and cross-checks against Lean 4 `--oracle-pick`: asserts returned server is strictly `!= last_server` when `len(servers) >= 2` (matching `RetryLogic.pick_other_ne`).
2. **Retry Bound & Outcome Differential Check (vs Live Lean 4 Oracle):**
   - Runs `MessageCoordinator._process_with_retries` against stubbed `MS` responses (immediate-succeed, fail-then-succeed, all-fail) and compares `(outcome, attempts)` directly against `lean-tla-demo --oracle-retries` output:
     - Total attempts always `<= 4` (`MAX_RETRIES + 1`).
     - Immediate `200 OK` stops at `1` attempt.
     - Exhausting `3` retries returns `500` error.
3. **Queue Isolation, FIFO & Non-Blocking Check (vs `QueueRouter.lean`):**
   - Sends concurrent bursts from `c1` (with artificial `MS` delay/errors) and `c2` (fast `MS`):
     - Asserts `c1` and `c2` only receive their own `client_id` responses (`route_isolation`).
     - Asserts responses for each client arrive in exact `seq` FIFO order (`dequeue_fifo`).
     - Asserts `c2` completes before stalled `c1` (`enqueue_other_unchanged` / non-blocking per-client queues).

### 3.4 `python/verify_python.py`, `verify_all.py` & `scripts/verify_python.sh`
- `verify_python.py` (with `scripts/verify_python.sh` as a thin shell wrapper) is the single-mode verification runner (accepts `--simulate-bug <mode>` and forwards it to `verify_conformance.py` and `mc_coordinator.py`):
  1. Runs `verify_conformance.py` (Step 1: Python logic & concurrency vs Lean 4 properties).
  2. Starts a short local test run (`3 MS` with `--delay 0.15`, `1 MC --trace-file /tmp/mc_trace.*.ndjson`, `2 C` sending 3 messages each; uses `--error-rate 0.9` for `same-server` and `1.0` for `exceed-retries` so Step 2 deterministically exercises those paths), stops the services, and runs `trace_to_tla.py` with TLC against `MCSystem.tla` (Step 2).
  3. Always prints the NDJSON trace file path, the Mermaid diagram path (`docs/samples/tla_traces/mc_trace_<simulate_bug>.md`), and a `Verification Summary`:
     - In `none` mode: prints `PASS` and exits `0` only if both Step 1 and Step 2 pass; otherwise exits `1`.
     - In `--simulate-bug` mode: prints `DEMO PASS` and exits `0` when at least one step catches the simulated violation (exits `1` if neither catches it).
- `verify_all.py` orchestrates all 4 cases (`none`, `same-server`, `exceed-retries`, `shared-queue`) sequentially and prints a consolidated summary table.

### 3.5 `README.md` (Update)
Add a **"Verify Python Against Fixed TLA+ and Lean 4 Specs"** section documenting:
- How to run `python3 -m python.verify_python` (or `./scripts/verify_python.sh`) and `python3 -m python.verify_all`.
- A **"Break & Catch" demo** using `--simulate-bug` (zero source file edits required):
  - `--simulate-bug same-server` -> caught by `pick_other_ne` conformance check & TLC `MCSystem!Next` trace validation.
  - `--simulate-bug exceed-retries` -> caught by `retries_bounded` conformance check & TLC `BoundedRetries` trace validation.
  - `--simulate-bug shared-queue` -> caught by non-blocking client isolation conformance check & TLC `ConcurrentWorkers` temporal check.

---

## 4. Acceptance Criteria
1. `MCSystem.tla`, `MCSystem.cfg`, `QueueRouter.lean`, and `RetryLogic.lean` are not modified or regenerated by `verify_python.py` / `verify_python.sh`.
2. Running `python3 -m python.verify_python` (or `./scripts/verify_python.sh`) on the working Python codebase passes both Lean 4 conformance checks and TLC trace validation against `MCSystem.tla`.
3. Running `python3 -m python.verify_python --simulate-bug <mode>` (`same-server`, `exceed-retries`, `shared-queue`) catches the violation in both Lean 4 and TLA+ with a clear report and `DEMO PASS` summary, without modifying any Python source files; `python3 -m python.verify_all` runs all 4 cases cleanly.
4. `README.md` documents the verification workflow, `verify_all.py`, and `--simulate-bug` Break-and-Catch demo.
