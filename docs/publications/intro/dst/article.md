# Proving Python Distributed Systems Correct with TLA+ and Lean 4

**Topic tags:** `formal methods` · `computer science` · `distributed systems` · `high reliability` · `AI`
**Repository:** [github.com/amorskoy/demo_lean_tla_python](https://github.com/amorskoy/demo_lean_tla_python)

---

Writing unit tests for a distributed Python service is easy. Proving that your service will never lose messages, mix up clients, or block one user behind another is much harder.

In the **Lean 4 + TLA+ Pragmatic Demo**, we show how **TLA+** and **Lean 4** work together to verify a real, concurrent Python messaging system - without turning your daily workflow into a math PhD.

---

## 1. The Python System Under Test

Our demo is a small distributed messaging pipeline built with standard-library Python:

- **Clients (`C1`, `C2` - `python/client.py`):** Send numbered messages (`c1_1`, `c1_2`, ...) and check that every reply belongs to the right client and arrives in FIFO order.
- **Message Coordinator (`MC1` - `python/mc_coordinator.py`):** Receives requests over HTTP, keeps a **dedicated FIFO queue and worker thread per client**, and forwards messages to backend servers with up to **3 retries** on another server.
- **Message Servers (`MS1`, `MS2`, `MS3` - `python/ms_server.py`):** Stateless echo servers that return `200 OK` or simulated `500 ERR` responses with configurable delay.

![Live 3-column Python demo in GNU screen](../src/demo.png)

In the live demo screenshot above (`./scripts/run_demo.sh`), you can see three vertical regions:
- **Left column (`MS1`, `MS2`, `MS3`):** The three backend servers logging `200 OK` and simulated `500 ERR` responses (`error_rate=0.25`, `delay=0.1s`).
- **Middle column (`MC1`):** The coordinator creating a separate queue and worker per client (`c1`, `c2`) and retrying failed requests on different servers (`attempt 1/4`, `attempt 2/4`).
- **Right column (`C1`, `C2`):** Both clients receiving their own ordered replies without blocking each other.

---

## 2. How TLA+ and Lean 4 Complement Each Other

TLA+ and Lean 4 solve different parts of the correctness problem:

| Dimension | TLA+ (`tla/MCSystem.tla`) | Lean 4 (`lean/LeanTlaDemo/*.lean`) |
|---|---|---|
| **Focus** | Concurrent interleavings, state transitions, and time | Universal algebraic & algorithmic properties for *all* inputs |
| **Strength** | Catches race conditions, deadlocks, and liveness bugs | Proves exact logic (no state-space limit) |
| **What it proves here** | `ClientIsolation`, `PerClientFIFO`, `EventualDelivery`, `NonBlockingClients` | `retries_bounded`, `pick_other_ne`, `route_isolation`, `dequeue_fifo` |
| **How Python is checked** | **Live traces:** Python logs NDJSON events, and TLC replays them against `MCSystem.tla` | **Static / oracle checks:** Python's retry and server-picking logic is compared against a compiled Lean 4 CLI oracle |

### Illustration: TLA+ vs. Lean 4 Specs

From `docs/explain/tla/MCSystem-tla-per-block.md`, TLA+ models safety invariants across concurrent states:

```tla
ClientIsolation ==
    \A c \in Clients : \A i \in 1..Len(delivered[c]) : delivered[c][i].client_id = c

PerClientFIFO ==
    \A c \in Clients :
        /\ Len(delivered[c]) <= Len(sent[c])
        /\ \A i \in 1..Len(delivered[c]) :
            /\ delivered[c][i].client_id = sent[c][i].client_id
            /\ delivered[c][i].seq = sent[c][i].seq
```

From `docs/explain/lean/RetryLogic-per-block.md`, Lean 4 proves that retries never exceed `maxRetries + 1` for *any* function `tryAttempt` and *any* `maxRetries`:

```lean
theorem retries_bounded (tryAttempt : Nat → Outcome) (maxRetries : Nat) :
    (runRetries tryAttempt maxRetries).attempts ≤ maxRetries + 1 := by
  have h := runRetriesAux_attempts_le tryAttempt maxRetries 0
  simpa [runRetries] using h
```

*(Full line-by-line and per-block explanations live in `docs/explain/tla/` and `docs/explain/lean/`.)*

---

## 3. The Verification Workflow (Fixed-Spec Principle)

A key rule of this project is the **Fixed-Spec Principle**: `MCSystem.tla`, `QueueRouter.lean`, and `RetryLogic.lean` are the immutable ground truth. When Python code evolves, we verify Python *against* the specs - never the other way around.

![Verification Workflow: Fixed Formal Specifications and Automated Python Checks](../src/ci_cycle.png)

You can even watch this work with zero code edits using `--simulate-bug` ("Break & Catch"):
- `same-server` - retries the same failed server (caught by Lean `pick_other_ne` and TLA+ `MCSystem!Next`).
- `exceed-retries` - retries 4+ times (caught by Lean `retries_bounded` and TLA+ `BoundedRetries`).
- `shared-queue` - puts `c1` and `c2` in one queue (caught by TLA+ `ConcurrentWorkers` temporal check).

---

## 4. Automatic Visual Traces (`docs/samples/tla_traces/`)

Debugging concurrent distributed systems from raw log lines is painful. To make verification results easy to inspect, Step 2 (`python/trace_to_tla.py`) automatically converts each Python NDJSON runtime trace into a **Mermaid sequence diagram** under `docs/samples/tla_traces/` - complete with event counts and the TLC model checker result (`mc_trace_none.md`, `mc_trace_same-server.md`, `mc_trace_exceed-retries.md`, `mc_trace_shared-queue.md`).

Here is a visual trace from `docs/publications/intro/src/trace_none.jpg` showing the `C <-> MC <-> MS` interaction sequence:

![Service Interaction Sequence Trace](../src/trace_none.jpg)

Whenever a test fails or a simulated bug is caught, engineers can immediately see *which* client, server, and retry attempt broke the specification - turning formal trace validation into a visual debugging tool.

---

## 5. GitHub CI Workflows Included

Both formal specifications are checked automatically on every push and pull request:
- **Lean 4 CI (`.github/workflows/lean_action_ci.yml`):** Uses `leanprover/lean-action@v1` to build `lean/` and verify all Lean 4 proofs.
- **TLA+ CI (`.github/workflows/tla_ci.yml`):** Sets up Java 17 and runs `./scripts/run_tla.sh` to execute the TLC model checker on `MCSystem.tla`.

---

## 6. Experimental Approaches (and Why Fixed Specs Win Today)

There are newer, more experimental ways to apply formal methods to Python:
- **Generating contracts or models directly from Python code** (or using AI/LLMs to translate Python into TLA+ or Lean).
- **Runtime contract decorators and property-based testing** (e.g., Hypothesis) to fuzz edge cases.

These tools are promising, especially for onboarding, but they are still immature for critical systems. If you generate a specification from buggy Python code, the spec will simply formalize your bug. Keeping **independent, engineer-reviewed TLA+ and Lean 4 specs** as the source of truth gives you a much stronger safety net.

---

## 7. Next Steps: Modeling the "External Environment"

In future articles, we plan to extend these contracts by adding an explicit **"external environment"** layer to simulate messy real-world production conditions:
- **Network failures:** packet loss, timeouts, and network partitions.
- **Storage consistency:** stale reads, replication lag, and crash recovery.
- **Rate limitations:** `429` throttling and backpressure propagation.
- **External API failures:** partial outages and malformed third-party responses.
- **Race conditions:** clock skew, concurrent writes, and out-of-order callbacks.

If you want to try the demo yourself, check out the repository and run `python3 -m python.verify_all`.
