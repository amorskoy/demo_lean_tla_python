# `MCSystem.cfg` — Per-Block Explanation

Source: `tla/MCSystem.cfg`

| Block | TLC Config | Explanation |
|---|---|---|
| **1. Specification Selection**<br>(Line 1) | <pre><code>SPECIFICATION Spec</code></pre> | Points TLC to the `Spec` formula in `MCSystem.tla` (`Init /\ [][Next]_vars /\ Fairness`). Because `Spec` includes `Fairness`, TLC can verify both safety invariants and liveness properties. |
| **2. Model Constants**<br>(Lines 3–7) | <pre><code>CONSTANTS<br>    Clients = {"c1", "c2"}<br>    Servers = {"ms1", "ms2", "ms3"}<br>    MaxSeq = 3<br>    MaxRetries = 3</code></pre> | Bounds the model to a finite, tractable state space for exhaustive model checking:<br>• 2 clients (`"c1"`, `"c2"`) to exercise cross-client isolation and non-blocking.<br>• 3 servers (`"ms1"`, `"ms2"`, `"ms3"`) to exercise server failover (`s /= lastServer`).<br>• 3 messages per client and 3 max retries per message. |
| **3. Safety Invariants**<br>(Lines 9–13) | <pre><code>INVARIANTS<br>    TypeInvariant<br>    ClientIsolation<br>    PerClientFIFO<br>    BoundedRetries</code></pre> | Instructs TLC to verify that all four safety predicates hold in every reachable state of the model. |
| **4. Temporal Liveness Properties**<br>(Lines 15–17) | <pre><code>PROPERTIES<br>    EventualDelivery<br>    NonBlockingClients</code></pre> | Instructs TLC to verify that both liveness properties hold along every infinite behavior satisfying `Spec` (including `Fairness`). |
