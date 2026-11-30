------------------------------ MODULE MCSystem ------------------------------
EXTENDS Naturals, Sequences, FiniteSets

CONSTANTS
    Clients,      \* Set of client IDs, e.g. {"c1", "c2"}
    Servers,      \* Set of MS server IDs, e.g. {"ms1", "ms2", "ms3"}
    MaxSeq,       \* Max messages per client, e.g. 3
    MaxRetries    \* Max retries on MS error, e.g. 3

ASSUME Cardinality(Servers) >= 2
ASSUME MaxSeq >= 1
ASSUME MaxRetries >= 0

VARIABLES
    sent,         \* sent[c]: sequence of requests sent by client c
    queues,       \* queues[c]: per-client FIFO queue on MC
    workerState,  \* workerState[c]: "idle" or "busy" record
    delivered     \* delivered[c]: sequence of responses received by client c

vars == <<sent, queues, workerState, delivered>>

NoServer == "NONE"

Messages == [client_id : Clients, seq : 1..MaxSeq]
Responses == [client_id : Clients, seq : 1..MaxSeq, server : Servers, status : {"OK", "ERR"}]

IdleState == [tag : {"idle"}]
BusyState == [tag : {"busy"}, msg : Messages, attempts : 0..MaxRetries, lastServer : Servers \cup {NoServer}]
WorkerStates == IdleState \cup BusyState

Init ==
    /\ sent = [c \in Clients |-> <<>>]
    /\ queues = [c \in Clients |-> <<>>]
    /\ workerState = [c \in Clients |-> [tag |-> "idle"]]
    /\ delivered = [c \in Clients |-> <<>>]

\* Client c sends its next numbered message to MC (enqueued into c's dedicated FIFO queue)
ClientSend(c) ==
    /\ Len(sent[c]) < MaxSeq
    /\ LET nextSeq == Len(sent[c]) + 1
           m == [client_id |-> c, seq |-> nextSeq]
       IN /\ sent' = [sent EXCEPT ![c] = Append(@, m)]
          /\ queues' = [queues EXCEPT ![c] = Append(@, m)]
          /\ UNCHANGED <<workerState, delivered>>

\* Dedicated worker for client c dequeues the next message in FIFO order
WorkerDequeue(c) ==
    /\ workerState[c].tag = "idle"
    /\ Len(queues[c]) > 0
    /\ LET m == Head(queues[c])
       IN /\ queues' = [queues EXCEPT ![c] = Tail(@)]
          /\ workerState' = [workerState EXCEPT ![c] =
                [tag |-> "busy", msg |-> m, attempts |-> 0, lastServer |-> NoServer]]
          /\ UNCHANGED <<sent, delivered>>

\* Dedicated worker for client c tries a random MS server s != lastServer
WorkerTrySuccess(c, s) ==
    /\ workerState[c].tag = "busy"
    /\ s /= workerState[c].lastServer
    /\ LET m == workerState[c].msg
           resp == [client_id |-> m.client_id, seq |-> m.seq, server |-> s, status |-> "OK"]
       IN /\ delivered' = [delivered EXCEPT ![c] = Append(@, resp)]
          /\ workerState' = [workerState EXCEPT ![c] = [tag |-> "idle"]]
          /\ UNCHANGED <<sent, queues>>

WorkerTryFail(c, s) ==
    /\ workerState[c].tag = "busy"
    /\ s /= workerState[c].lastServer
    /\ LET st == workerState[c]
           m  == st.msg
       IN IF st.attempts < MaxRetries
          THEN /\ workerState' = [workerState EXCEPT ![c] =
                    [tag |-> "busy", msg |-> m, attempts |-> st.attempts + 1, lastServer |-> s]]
               /\ UNCHANGED <<sent, queues, delivered>>
          ELSE LET resp == [client_id |-> m.client_id, seq |-> m.seq, server |-> s, status |-> "ERR"]
               IN /\ delivered' = [delivered EXCEPT ![c] = Append(@, resp)]
                  /\ workerState' = [workerState EXCEPT ![c] = [tag |-> "idle"]]
                  /\ UNCHANGED <<sent, queues>>

Done ==
    /\ \A c \in Clients : Len(delivered[c]) = MaxSeq /\ workerState[c].tag = "idle"
    /\ UNCHANGED vars

Next ==
    \/ Done
    \/ \E c \in Clients :
        \/ ClientSend(c)
        \/ WorkerDequeue(c)
        \/ \E s \in Servers : WorkerTrySuccess(c, s) \/ WorkerTryFail(c, s)

Fairness ==
    \A c \in Clients :
        /\ WF_vars(ClientSend(c))
        /\ WF_vars(WorkerDequeue(c))
        /\ WF_vars(\E s \in Servers : WorkerTrySuccess(c, s) \/ WorkerTryFail(c, s))

Spec == Init /\ [][Next]_vars /\ Fairness

\* ---------------------------------------------------------------------------
\* Safety Invariants
\* ---------------------------------------------------------------------------

TypeInvariant ==
    /\ \A c \in Clients :
        /\ sent[c] \in Seq(Messages)
        /\ queues[c] \in Seq(Messages)
        /\ workerState[c] \in WorkerStates
        /\ delivered[c] \in Seq(Responses)

\* 1. Clients never receive responses belonging to other clients
ClientIsolation ==
    \A c \in Clients :
        \A i \in 1..Len(delivered[c]) :
            delivered[c][i].client_id = c

\* 2. Responses for each client arrive in exact FIFO order matching sent requests
PerClientFIFO ==
    \A c \in Clients :
        /\ Len(delivered[c]) <= Len(sent[c])
        /\ \A i \in 1..Len(delivered[c]) :
            /\ delivered[c][i].client_id = sent[c][i].client_id
            /\ delivered[c][i].seq = sent[c][i].seq

\* 3. Retries never exceed MaxRetries
BoundedRetries ==
    \A c \in Clients :
        workerState[c].tag = "busy" => workerState[c].attempts <= MaxRetries

\* ---------------------------------------------------------------------------
\* Liveness Properties
\* ---------------------------------------------------------------------------

\* 4. Every sent message eventually receives a response
EventualDelivery ==
    \A c \in Clients :
        <> (Len(delivered[c]) = MaxSeq /\ Len(sent[c]) = MaxSeq)

\* 5. Per-client queue isolation: queued work for client c2 progresses even if c1 is busy/retrying
NonBlockingClients ==
    \A c \in Clients :
        (Len(queues[c]) > 0) ~> (Len(delivered[c]) > 0)

=============================================================================
