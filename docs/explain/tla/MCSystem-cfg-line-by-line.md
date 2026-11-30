# `MCSystem.cfg` — Line-by-Line Explanation

Source: `tla/MCSystem.cfg`

| Line | TLC Config | Explanation |
|---:|---|---|
| 1 | `SPECIFICATION Spec` | Tells the TLC model checker to use `Spec` (from `MCSystem.tla`) as the temporal behavior specification (`Init /\ [][Next]_vars /\ Fairness`). |
| 2 | *(blank)* | Visual separator. |
| 3 | `CONSTANTS` | Begins the section assigning concrete finite values to `CONSTANTS` declared in `MCSystem.tla`. |
| 4 | `    Clients = {"c1", "c2"}` | Instantiates `Clients` as a 2-client set (`"c1"` and `"c2"`) to model concurrent multi-client traffic. |
| 5 | `    Servers = {"ms1", "ms2", "ms3"}` | Instantiates `Servers` as a 3-server set (`"ms1"`, `"ms2"`, `"ms3"`), satisfying `Cardinality(Servers) >= 2`. |
| 6 | `    MaxSeq = 3` | Sets `MaxSeq` to `3` (each client sends 3 sequential messages, `seq` 1..3), satisfying `MaxSeq >= 1`. |
| 7 | `    MaxRetries = 3` | Sets `MaxRetries` to `3` (up to 3 retries after initial failure = 4 total attempts), satisfying `MaxRetries >= 0`. |
| 8 | *(blank)* | Visual separator. |
| 9 | `INVARIANTS` | Begins the list of state predicates TLC must check on every reachable state. |
| 10 | `    TypeInvariant` | Checks that `sent`, `queues`, `workerState`, and `delivered` always have valid types. |
| 11 | `    ClientIsolation` | Checks that no client ever receives a response belonging to another client. |
| 12 | `    PerClientFIFO` | Checks that each client's delivered responses match its sent requests in exact FIFO order. |
| 13 | `    BoundedRetries` | Checks that a busy worker's retry counter never exceeds `MaxRetries`. |
| 14 | *(blank)* | Visual separator. |
| 15 | `PROPERTIES` | Begins the list of temporal (liveness) properties TLC must check over all fair behaviors. |
| 16 | `    EventualDelivery` | Checks that every client eventually sends and receives all `MaxSeq` messages. |
| 17 | `    NonBlockingClients` | Checks that queued work for any client eventually produces a delivery regardless of other clients' retries. |
