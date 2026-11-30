# `MCSystem.tla` — Line-by-Line Explanation

Source: `tla/MCSystem.tla`

| Line | TLA+ Code | Explanation |
|---:|---|---|
| 1 | `------------------------------ MODULE MCSystem ------------------------------` | Opens the TLA+ module named `MCSystem` (must match the filename `MCSystem.tla`). |
| 2 | `EXTENDS Naturals, Sequences, FiniteSets` | Imports standard TLA+ modules: `Naturals` (`0, 1, ...`, `+`, `<`, `<=`), `Sequences` (`<<>>`, `Append`, `Head`, `Tail`, `Len`, `Seq`), and `FiniteSets` (`Cardinality`). |
| 3 | *(blank)* | Visual separator. |
| 4 | `CONSTANTS` | Declares model parameters whose concrete values are supplied in `MCSystem.cfg`. |
| 5 | `    Clients,      \* Set of client IDs, e.g. {"c1", "c2"}` | `Clients`: finite set of client identifiers. (`\*` starts a line comment.) |
| 6 | `    Servers,      \* Set of MS server IDs, e.g. {"ms1", "ms2", "ms3"}` | `Servers`: finite set of microservice (MS) server identifiers. |
| 7 | `    MaxSeq,       \* Max messages per client, e.g. 3` | `MaxSeq`: maximum number of sequential messages each client will send. |
| 8 | `    MaxRetries    \* Max retries on MS error, e.g. 3` | `MaxRetries`: maximum number of retries after an initial failure (`MaxRetries = 3` → up to 4 attempts). |
| 9 | *(blank)* | Visual separator. |
| 10 | `ASSUME Cardinality(Servers) >= 2` | Assumption checked by TLC at startup: at least 2 servers are needed so `s /= lastServer` always has another server to pick. |
| 11 | `ASSUME MaxSeq >= 1` | Assumption: each client sends at least 1 message. |
| 12 | `ASSUME MaxRetries >= 0` | Assumption: retry count is non-negative (`0` means 1 initial try, no retries). |
| 13 | *(blank)* | Visual separator. |
| 14 | `VARIABLES` | Declares the state variables of the state machine. |
| 15 | `    sent,         \* sent[c]: sequence of requests sent by client c` | `sent`: function from client `c` to sequence of sent request records. |
| 16 | `    queues,       \* queues[c]: per-client FIFO queue on MC` | `queues`: function from client `c` to its dedicated FIFO queue on MC. |
| 17 | `    workerState,  \* workerState[c]: "idle" or "busy" record` | `workerState`: function from client `c` to its dedicated worker's state (`idle` or `busy`). |
| 18 | `    delivered     \* delivered[c]: sequence of responses received by client c` | `delivered`: function from client `c` to sequence of delivered response records. |
| 19 | *(blank)* | Visual separator. |
| 20 | `vars == <<sent, queues, workerState, delivered>>` | Tuple of all state variables, used in `[][Next]_vars`, `UNCHANGED vars`, and `WF_vars(...)`. |
| 21 | *(blank)* | Visual separator. |
| 22 | `NoServer == "NONE"` | Sentinel value representing "no previous server tried yet" when a worker first picks up a message. |
| 23 | *(blank)* | Visual separator. |
| 24 | `Messages == [client_id : Clients, seq : 1..MaxSeq]` | Set of all valid request records `[client_id |-> ..., seq |-> ...]`. |
| 25 | `Responses == [client_id : Clients, seq : 1..MaxSeq, server : Servers, status : {"OK", "ERR"}]` | Set of all valid response records, adding `server` and `status` (`"OK"` or `"ERR"`). |
| 26 | *(blank)* | Visual separator. |
| 27 | `IdleState == [tag : {"idle"}]` | Set containing the idle worker record `[tag |-> "idle"]`. |
| 28 | `BusyState == [tag : {"busy"}, msg : Messages, attempts : 0..MaxRetries, lastServer : Servers \cup {NoServer}]` | Set of busy worker records, tracking the in-flight `msg`, retry counter `attempts`, and `lastServer`. |
| 29 | `WorkerStates == IdleState \cup BusyState` | Tagged union of `IdleState` and `BusyState`. |
| 30 | *(blank)* | Visual separator. |
| 31 | `Init ==` | Defines the initial-state predicate. |
| 32 | `    /\ sent = [c \in Clients \|-> <<>>]` | Initially, every client `c` has sent the empty sequence `<<>>`. |
| 33 | `    /\ queues = [c \in Clients \|-> <<>>]` | Initially, every client's FIFO queue is empty. |
| 34 | `    /\ workerState = [c \in Clients \|-> [tag \|-> "idle"]]` | Initially, every client's dedicated worker is `"idle"`. |
| 35 | `    /\ delivered = [c \in Clients \|-> <<>>]` | Initially, every client has received no responses. |
| 36 | *(blank)* | Visual separator. |
| 37 | `\* Client c sends its next numbered message to MC (enqueued into c's dedicated FIFO queue)` | Comment explaining `ClientSend(c)`. |
| 38 | `ClientSend(c) ==` | Action: client `c` sends its next message. |
| 39 | `    /\ Len(sent[c]) < MaxSeq` | Guard: client `c` has not yet reached `MaxSeq` sent messages. |
| 40 | `    /\ LET nextSeq == Len(sent[c]) + 1` | Computes the next 1-based sequence number. |
| 41 | `           m == [client_id \|-> c, seq \|-> nextSeq]` | Constructs message record `m` tagged with `client_id = c`. |
| 42 | `       IN /\ sent' = [sent EXCEPT ![c] = Append(@, m)]` | Appends `m` to `sent[c]` (`@` refers to the old `sent[c]`). |
| 43 | `          /\ queues' = [queues EXCEPT ![c] = Append(@, m)]` | Enqueues `m` at the tail of `c`'s FIFO queue `queues[c]`. |
| 44 | `          /\ UNCHANGED <<workerState, delivered>>` | Leaves `workerState` and `delivered` unchanged. |
| 45 | *(blank)* | Visual separator. |
| 46 | `\* Dedicated worker for client c dequeues the next message in FIFO order` | Comment explaining `WorkerDequeue(c)`. |
| 47 | `WorkerDequeue(c) ==` | Action: `c`'s worker pops the head of `queues[c]`. |
| 48 | `    /\ workerState[c].tag = "idle"` | Guard: worker for `c` must be idle. |
| 49 | `    /\ Len(queues[c]) > 0` | Guard: `c`'s queue must be non-empty. |
| 50 | `    /\ LET m == Head(queues[c])` | Binds `m` to the oldest message at the front of `queues[c]`. |
| 51 | `       IN /\ queues' = [queues EXCEPT ![c] = Tail(@)]` | Removes `m` from the front of `queues[c]`. |
| 52 | `          /\ workerState' = [workerState EXCEPT ![c] =` | Updates `workerState[c]` to busy: |
| 53 | `                [tag \|-> "busy", msg \|-> m, attempts \|-> 0, lastServer \|-> NoServer]]` | Stores `m`, resets `attempts` to `0`, and sets `lastServer` to `NoServer`. |
| 54 | `          /\ UNCHANGED <<sent, delivered>>` | Leaves `sent` and `delivered` unchanged. |
| 55 | *(blank)* | Visual separator. |
| 56 | `\* Dedicated worker for client c tries a random MS server s != lastServer` | Comment explaining `WorkerTrySuccess` / `WorkerTryFail`. |
| 57 | `WorkerTrySuccess(c, s) ==` | Action: `c`'s worker tries server `s` and succeeds. |
| 58 | `    /\ workerState[c].tag = "busy"` | Guard: worker for `c` is currently processing a message. |
| 59 | `    /\ s /= workerState[c].lastServer` | Guard: `s` must differ from `lastServer` (avoids immediate retry on the same failed server). |
| 60 | `    /\ LET m == workerState[c].msg` | Binds `m` to the in-flight message. |
| 61 | `           resp == [client_id \|-> m.client_id, seq \|-> m.seq, server \|-> s, status \|-> "OK"]` | Constructs an `"OK"` response for `m` from server `s`. |
| 62 | `       IN /\ delivered' = [delivered EXCEPT ![c] = Append(@, resp)]` | Appends `resp` to `delivered[c]`. |
| 63 | `          /\ workerState' = [workerState EXCEPT ![c] = [tag \|-> "idle"]]` | Resets `workerState[c]` back to `"idle"`. |
| 64 | `          /\ UNCHANGED <<sent, queues>>` | Leaves `sent` and `queues` unchanged. |
| 65 | *(blank)* | Visual separator. |
| 66 | `WorkerTryFail(c, s) ==` | Action: `c`'s worker tries server `s` and gets an error. |
| 67 | `    /\ workerState[c].tag = "busy"` | Guard: worker for `c` is busy. |
| 68 | `    /\ s /= workerState[c].lastServer` | Guard: `s` must differ from `lastServer`. |
| 69 | `    /\ LET st == workerState[c]` | Binds `st` to current worker state record. |
| 70 | `           m  == st.msg` | Binds `m` to the in-flight message. |
| 71 | `       IN IF st.attempts < MaxRetries` | Checks if retries remain (`attempts < MaxRetries`). |
| 72 | `          THEN /\ workerState' = [workerState EXCEPT ![c] =` | Retry branch: keeps worker busy, |
| 73 | `                    [tag \|-> "busy", msg \|-> m, attempts \|-> st.attempts + 1, lastServer \|-> s]]` | increments `attempts`, and records `s` as `lastServer`. |
| 74 | `               /\ UNCHANGED <<sent, queues, delivered>>` | Leaves `sent`, `queues`, and `delivered` unchanged. |
| 75 | `          ELSE LET resp == [client_id \|-> m.client_id, seq \|-> m.seq, server \|-> s, status \|-> "ERR"]` | Exhausted retries branch: builds an `"ERR"` response. |
| 76 | `               IN /\ delivered' = [delivered EXCEPT ![c] = Append(@, resp)]` | Delivers the `"ERR"` response to `delivered[c]`. |
| 77 | `                  /\ workerState' = [workerState EXCEPT ![c] = [tag \|-> "idle"]]` | Resets `workerState[c]` to `"idle"`. |
| 78 | `                  /\ UNCHANGED <<sent, queues>>` | Leaves `sent` and `queues` unchanged. |
| 79 | *(blank)* | Visual separator. |
| 80 | `Done ==` | Stuttering termination action (prevents false deadlock reports in TLC once all work is finished). |
| 81 | `    /\ \A c \in Clients : Len(delivered[c]) = MaxSeq /\ workerState[c].tag = "idle"` | Guard: every client has received all `MaxSeq` responses and its worker is idle. |
| 82 | `    /\ UNCHANGED vars` | Keeps all variables unchanged. |
| 83 | *(blank)* | Visual separator. |
| 84 | `Next ==` | Next-state relation (disjunction of all allowed transitions). |
| 85 | `    \/ Done` | Either all clients are done (`Done`), |
| 86 | `    \/ \E c \in Clients :` | or some client `c` performs one of: |
| 87 | `        \/ ClientSend(c)` | sending a message, |
| 88 | `        \/ WorkerDequeue(c)` | dequeuing a message on MC, |
| 89 | `        \/ \E s \in Servers : WorkerTrySuccess(c, s) \/ WorkerTryFail(c, s)` | or its worker trying some server `s` (succeeding or failing). |
| 90 | *(blank)* | Visual separator. |
| 91 | `Fairness ==` | Weak fairness assumptions required for liveness properties. |
| 92 | `    \A c \in Clients :` | For every client `c`: |
| 93 | `        /\ WF_vars(ClientSend(c))` | if `ClientSend(c)` stays continuously enabled, it eventually executes; |
| 94 | `        /\ WF_vars(WorkerDequeue(c))` | if `WorkerDequeue(c)` stays continuously enabled, it eventually executes; |
| 95 | `        /\ WF_vars(\E s \in Servers : WorkerTrySuccess(c, s) \/ WorkerTryFail(c, s))` | if the worker is busy, some server attempt eventually executes. |
| 96 | *(blank)* | Visual separator. |
| 97 | `Spec == Init /\ [][Next]_vars /\ Fairness` | Complete temporal specification: starts in `Init`, allows `Next` or stuttering on `vars`, and satisfies `Fairness`. |
| 98 | *(blank)* | Visual separator. |
| 99 | `\* ---------------------------------------------------------------------------` | Section divider comment. |
| 100 | `\* Safety Invariants` | Section title: Safety Invariants. |
| 101 | `\* ---------------------------------------------------------------------------` | Section divider comment. |
| 102 | *(blank)* | Visual separator. |
| 103 | `TypeInvariant ==` | Type-safety invariant for all state variables. |
| 104 | `    /\ \A c \in Clients :` | For every client `c`: |
| 105 | `        /\ sent[c] \in Seq(Messages)` | `sent[c]` is a sequence of `Messages`; |
| 106 | `        /\ queues[c] \in Seq(Messages)` | `queues[c]` is a sequence of `Messages`; |
| 107 | `        /\ workerState[c] \in WorkerStates` | `workerState[c]` is a valid `IdleState` or `BusyState`; |
| 108 | `        /\ delivered[c] \in Seq(Responses)` | `delivered[c]` is a sequence of `Responses`. |
| 109 | *(blank)* | Visual separator. |
| 110 | `\* 1. Clients never receive responses belonging to other clients` | Comment describing `ClientIsolation`. |
| 111 | `ClientIsolation ==` | Safety invariant 1: no cross-client response leakage. |
| 112 | `    \A c \in Clients :` | For every client `c` |
| 113 | `        \A i \in 1..Len(delivered[c]) :` | and every delivered response index `i`: |
| 114 | `            delivered[c][i].client_id = c` | the response's `client_id` equals `c`. |
| 115 | *(blank)* | Visual separator. |
| 116 | `\* 2. Responses for each client arrive in exact FIFO order matching sent requests` | Comment describing `PerClientFIFO`. |
| 117 | `PerClientFIFO ==` | Safety invariant 2: per-client FIFO ordering. |
| 118 | `    \A c \in Clients :` | For every client `c`: |
| 119 | `        /\ Len(delivered[c]) <= Len(sent[c])` | delivered count never exceeds sent count, and |
| 120 | `        /\ \A i \in 1..Len(delivered[c]) :` | for each position `i`, the `i`-th delivered response matches the `i`-th sent request: |
| 121 | `            /\ delivered[c][i].client_id = sent[c][i].client_id` | same `client_id` and |
| 122 | `            /\ delivered[c][i].seq = sent[c][i].seq` | same `seq`. |
| 123 | *(blank)* | Visual separator. |
| 124 | `\* 3. Retries never exceed MaxRetries` | Comment describing `BoundedRetries`. |
| 125 | `BoundedRetries ==` | Safety invariant 3: retry counter bound. |
| 126 | `    \A c \in Clients :` | For every client `c`: |
| 127 | `        workerState[c].tag = "busy" => workerState[c].attempts <= MaxRetries` | whenever `c`'s worker is busy, `attempts <= MaxRetries`. |
| 128 | *(blank)* | Visual separator. |
| 129 | `\* ---------------------------------------------------------------------------` | Section divider comment. |
| 130 | `\* Liveness Properties` | Section title: Liveness Properties. |
| 131 | `\* ---------------------------------------------------------------------------` | Section divider comment. |
| 132 | *(blank)* | Visual separator. |
| 133 | `\* 4. Every sent message eventually receives a response` | Comment describing `EventualDelivery`. |
| 134 | `EventualDelivery ==` | Temporal liveness property 4. |
| 135 | `    \A c \in Clients :` | For every client `c`: |
| 136 | `        <> (Len(delivered[c]) = MaxSeq /\ Len(sent[c]) = MaxSeq)` | eventually (`<>`), all `MaxSeq` messages are both sent and delivered. |
| 137 | *(blank)* | Visual separator. |
| 138 | `\* 5. Per-client queue isolation: queued work for client c2 progresses even if c1 is busy/retrying` | Comment describing `NonBlockingClients`. |
| 139 | `NonBlockingClients ==` | Temporal liveness property 5 (leads-to `~>`). |
| 140 | `    \A c \in Clients :` | For every client `c`: |
| 141 | `        (Len(queues[c]) > 0) ~> (Len(delivered[c]) > 0)` | whenever `c`'s queue becomes non-empty, `c` eventually receives at least one response. |
| 142 | *(blank)* | Visual separator. |
| 143 | `=============================================================================` | Closes the `MCSystem` TLA+ module. |
