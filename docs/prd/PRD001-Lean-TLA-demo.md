# PRD001: Lean 4 and TLA+ Pragmatic Demo

**Source BRD:** [BRD001-Lean-TLA-demo.md](../brd/BRD001-Lean-TLA-demo.md)

## 1. Objective
Build a minimal, self-contained, pragmatic demo for Python engineers showing how **TLA+** and **Lean 4** complement each other when designing and verifying a concurrent messaging system:
- **TLA+** verifies distributed protocol behavior, concurrency interleavings, safety, and liveness properties via finite model checking (TLC).
- **Lean 4** formally proves universal invariants, queue isolation, FIFO preservation, and bounded retry termination for all inputs via theorem proving.
- **Python** implements the runnable services (`MS`, `MC`, `C`) using only the Python standard library (KISS, zero third-party runtime dependencies).

### Terminology Normalization (from BRD)
The BRD uses a few shorthand aliases; this PRD standardizes on:
- **MS** (Message Server) — referred to as `WS` in the BRD's orchestrator/topology sections.
- **MC** (Message Coordinator) — referred to as `WC` in the BRD's orchestrator section, and "other random MC" in the retry bullet means "other random MS".
- **C** (Client).

---

## 2. Architecture & Topology

```
MS1 (127.0.0.1:8001) <---+
MS2 (127.0.0.1:8002) <---+---> MC (127.0.0.1:8000) <---+---> C1 (client_id="c1")
MS3 (127.0.0.1:8003) <---+                             +---> C2 (client_id="c2")
```

- **Transport:** HTTP/1.1 + JSON over `127.0.0.1` using Python standard library (`http.server.ThreadingHTTPServer`, `urllib.request`, `json`).
- **Concurrency & Isolation in MC:** `MC` maintains one dedicated FIFO `queue.Queue` and one dedicated worker thread per `client_id`. Each HTTP request from a client enqueues a `(request, done_event, result_box)` item into that client's queue and waits on `done_event`.

---

## 3. Target Directory & Module Layout

All demo artifacts live at the repository root:

```text
.
├── README.md                          # Demo overview, prerequisites, usage instructions
├── requirements.txt                   # Python dependencies (empty/stdlib-only or minimal pinned tooling)
├── docs/
│   ├── brd/
│   │   └── BRD001-Lean-TLA-demo.md
│   └── prd/
│       └── PRD001-Lean-TLA-demo.md    # This document
├── python/
│   ├── __init__.py
│   ├── protocol.py                    # Shared JSON payload schemas & validation helpers
│   ├── ms_server.py                   # MS: Message Server CLI & HTTP handler
│   ├── mc_coordinator.py              # MC: Message Coordinator with per-client FIFO queues & retries
│   └── client.py                      # C: Client CLI sending numbered random messages
├── tla/
│   ├── MCSystem.tla                   # TLA+ specification of C, MC, MS, queues, and retries
│   └── MCSystem.cfg                   # TLC model configuration (constants, invariants, liveness)
├── lean/
│   ├── lakefile.lean                  # Lean 4 Lake project configuration
│   ├── lean-toolchain                 # Pinned Lean 4 toolchain version
│   └── LeanTlaDemo/
│       ├── QueueRouter.lean           # Pure per-client FIFO queue model & isolation/FIFO theorems
│       └── RetryLogic.lean            # Pure retry state machine & bounded-termination theorems
└── scripts/
    ├── run_demo.sh                    # GNU screen orchestrator (3 MS, 1 MC, 2 C)
    ├── run_tla.sh                     # Runs TLC model checker on MCSystem.tla
    └── run_lean.sh                    # Runs `lake build` to verify all Lean 4 proofs
```

---

## 4. Module Specifications

### 4.1 Python Services (`python/`)

#### `requirements.txt`
- Documents Python runtime requirements for the demo (stdlib-only at runtime, so `requirements.txt` contains a comment noting zero third-party runtime dependencies, keeping `pip install -r requirements.txt` a clean, reproducible step).

#### `protocol.py`
- Defines simple dataclasses / dict builders and validators for:
  - **Request (`C -> MC -> MS`):**
    ```json
    {
      "client_id": "c1",
      "seq": 1,
      "message": "c1_1 <random text>"
    }
    ```
  - **Response (`MS -> MC -> C`):**
    ```json
    {
      "client_id": "c1",
      "seq": 1,
      "server_id": "ms1",
      "response_code": 200,
      "message": "Reply to c1_1 <random text> from ms1: OK"
    }
    ```
- Constants: `MAX_RETRIES = 3`, `HTTP_OK = 200`, `HTTP_ERR = 500`.

#### `ms_server.py` (MS)
- **CLI args:** `--server-id` (e.g. `ms1`), `--host` (default `127.0.0.1`), `--port` (e.g. `8001`), `--error-rate` (float `0.0..1.0`, default `0.25`), `--delay` (float seconds, default `0.1`).
- **Endpoint:** `POST /process`
- **Behavior:**
  1. Sleeps `--delay` seconds (simulates work).
  2. With probability `--error-rate`, returns HTTP `500` with JSON `response_code: 500` and `message: "Error processing {message} on {server_id}"`.
  3. Otherwise returns HTTP `200` with JSON `response_code: 200` and `message: "Reply to {message} from {server_id}: OK"`.
- Logs each request and outcome to stdout.

#### `mc_coordinator.py` (MC)
- **CLI args:** `--host` (default `127.0.0.1`), `--port` (default `8000`), `--servers` (comma-separated MS URLs, default `http://127.0.0.1:8001,http://127.0.0.1:8002,http://127.0.0.1:8003`), `--max-retries` (default `3`).
- **Endpoint:** `POST /send`
- **Behavior:**
  1. Validates `client_id`, `seq`, and `message`.
  2. Looks up (or lazily creates under a lock) the dedicated `(queue.Queue, worker_thread)` for `client_id`.
  3. Enqueues `(payload, done_event, result_box)` into `client_id`'s queue and blocks on `done_event`.
  4. **Worker loop for `client_id`:**
     - Dequeues one item at a time (guarantees per-client FIFO).
     - Picks a random `MS` from `--servers`.
     - Sends `POST /process` to the chosen `MS`.
     - On HTTP `500` / `response_code != 200` / connection error: retries up to `--max-retries` (3) times, each time picking a different random `MS` (`candidate != last_ms` when `len(servers) > 1`).
     - Writes the final response (success or last error) into `result_box` and sets `done_event`.
  5. HTTP handler returns the JSON response with matching `response_code` to `C`.

#### `client.py` (C)
- **CLI args:** `--client-id` (e.g. `c1`), `--mc-url` (default `http://127.0.0.1:8000`), `--interval` (float seconds, default `1.5`), `--count` (int, `0` = run continuously, default `0`).
- **Behavior:**
  1. Increments `seq` starting from `1`.
  2. Generates random words/text and formats `message = f"{client_id}_{seq} {random_text}"`.
  3. Sends `POST /send` to `MC` and waits for response.
  4. Verifies `response["client_id"] == client_id` and `response["seq"] == seq`, then prints a clear status line (`OK` or `ERR` with `server_id` and `message`) to stdout.

---

### 4.2 TLA+ Specification (`tla/`)

#### `MCSystem.tla` & `MCSystem.cfg`
Models the distributed protocol with small finite constants (e.g., `Clients = {"c1", "c2"}`, `Servers = {"ms1", "ms2", "ms3"}`, `MaxSeq = 3`, `MaxRetries = 3`):
- **State variables:**
  - `sent[c]`: sequence of requests sent by client `c`.
  - `queues[c]`: per-client FIFO queue on `MC`.
  - `workerState[c]`: idle or processing `(msg, attempts, lastServer)`.
  - `delivered[c]`: sequence of responses received by client `c`.
- **Properties to verify with TLC:**
  1. **TypeInvariant** (safety): all variables stay within well-typed domains.
  2. **ClientIsolation** (safety): for every `c`, every item in `delivered[c]` has `client_id = c`.
  3. **PerClientFIFO** (safety): for every `c`, `delivered[c]` is a prefix of `sent[c]` in exact `seq` order.
  4. **BoundedRetries** (safety): `attempts <= MaxRetries + 1`, and retries never target `lastServer`.
  5. **EventualDelivery** (liveness, under weak fairness): every sent message is eventually delivered (`<>` all `MaxSeq` messages for each `c` are in `delivered[c]`).
  6. **NonBlockingClients** (liveness): even if one client's worker is retrying, another client's queued messages still make progress.

---

### 4.3 Lean 4 Proofs (`lean/`)

#### `lakefile.lean` & `lean-toolchain`
- Minimal Lake package `LeanTlaDemo` with zero external dependencies (pure Lean 4 stdlib).

#### `LeanTlaDemo/QueueRouter.lean`
- Defines `Msg` (`clientId`, `seq`), `QueueMap := ClientId -> List Msg`, `enqueue`, and `dequeue`.
- **Theorems:**
  - `enqueue_other_unchanged`: enqueueing for `c1` leaves `queues c2` unchanged when `c1 ≠ c2` (proves zero cross-client queue interference).
  - `dequeue_other_unchanged`: dequeueing for `c1` leaves `queues c2` unchanged when `c1 ≠ c2`.
  - `dequeue_fifo`: dequeueing returns the head of `c`'s list (exact FIFO order).
  - `route_isolation`: a message dequeued from `c`'s queue (when all enqueued messages satisfy `m.clientId = c`) always has `m.clientId = c`.

#### `LeanTlaDemo/RetryLogic.lean`
- Defines `Outcome` (`ok` | `err`), `runRetries (maxRetries : Nat) ...`, and `pickOtherServer`.
- **Theorems:**
  - `retries_bounded`: total attempts executed by `runRetries maxRetries` is always `<= maxRetries + 1` (for `maxRetries = 3`, at most 4 attempts).
  - `success_stops_early`: if an attempt returns `ok`, `runRetries` returns `ok` immediately.
  - `all_fail_returns_err`: if all `maxRetries + 1` attempts return `err`, `runRetries` returns `err`.
  - `pick_other_ne`: when at least 2 servers exist, the chosen retry server is strictly different from the failed server.

---

### 4.4 Orchestrator & Proof Scripts (`scripts/`)

#### `run_demo.sh`
- Launches a detached/attached GNU `screen` session (`lean_tla_demo`) using a generated temporary `screenrc` layout, with explicit window/session names following `<ROLE><N>` (`MS1`, `MS2`, `MS3`, `MC1`, `C1`, `C2`):
  - **Vertical region 1 (MS — 3 horizontal panes):**
    - `MS1` (`ms1` on port `8001`)
    - `MS2` (`ms2` on port `8002`)
    - `MS3` (`ms3` on port `8003`)
  - **Vertical region 2 (MC — 1 pane):**
    - `MC1` (`mc` on port `8000`)
  - **Vertical region 3 (C — 2 horizontal panes):**
    - `C1` (`--client-id c1`)
    - `C2` (`--client-id c2`)
- Provides clean startup order (MS -> MC -> C) with short readiness pauses, and instructions for detaching/stopping (`screen -S lean_tla_demo -X quit`).

#### `run_tla.sh`
- Invokes `java -cp <tla2tools.jar> tlc2.TLC -config MCSystem.cfg MCSystem.tla` (with clear error message if `TLA2TOOLS_JAR` / `tla2tools.jar` is not found).

#### `run_lean.sh`
- Runs `lake build` inside `lean/` (with clear error message if `lake` / `lean` is not installed).

---

### 4.5 Documentation (`README.md`)
- Explains the demo's purpose, architecture diagram, how TLA+ and Lean 4 map to the 5 BRD properties, prerequisites (including `pip install -r requirements.txt`), and exact commands to run:
  - Live Python demo (`./scripts/run_demo.sh`)
  - TLA+ verification (`./scripts/run_tla.sh`)
  - Lean 4 proofs (`./scripts/run_lean.sh`)

---

## 5. Acceptance Criteria
1. Running `run_demo.sh` opens a `screen` session with 3 vertical regions (`MS` x3 horizontal, `MC` x1, `C` x2 horizontal) and live message traffic showing both `200 OK` and `500` error/retry recoveries.
2. `MC` never mixes responses between `c1` and `c2`, preserves FIFO order per client, does not block `c2` when `c1` is retrying/delayed, and performs up to 3 retries on `MS` errors.
3. `run_tla.sh` passes TLC model checking with zero invariant or liveness violations.
4. `run_lean.sh` compiles `LeanTlaDemo` with zero errors or `sorry`s.
5. `README.md` accurately documents setup and execution for all three parts.
