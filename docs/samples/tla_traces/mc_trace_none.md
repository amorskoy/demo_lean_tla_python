# TLA+ Trace Sequence Diagram (`simulate_bug=none`)

- **Events:** 22 (23 states)
- **TLC Result:** PASS

```mermaid
%%{init: {'theme': 'default', 'themeVariables': {'fontSize': '20px'}, 'sequence': {'actorFontSize': 20, 'messageFontSize': 18, 'noteFontSize': 16, 'actorMargin': 60}}}%%
sequenceDiagram
    autonumber
    participant c1 as Client c1
    participant c2 as Client c2
    participant MC as MC Coordinator
    participant ms1 as Server ms1
    participant ms2 as Server ms2
    participant ms3 as Server ms3
    c2->>MC: ClientSend(seq=1)
    Note over MC: WorkerDequeue(c2, seq=1)
    c1->>MC: ClientSend(seq=1)
    Note over MC: WorkerDequeue(c1, seq=1)
    MC->>ms1: forward(c2, seq=1)
    ms1-->>MC: 200 OK
    MC-->>c2: deliver OK (seq=1)
    MC->>ms3: forward(c1, seq=1)
    ms3-->>MC: 200 OK
    MC-->>c1: deliver OK (seq=1)
    c2->>MC: ClientSend(seq=2)
    c1->>MC: ClientSend(seq=2)
    Note over MC: WorkerDequeue(c2, seq=2)
    Note over MC: WorkerDequeue(c1, seq=2)
    MC->>ms1: forward(c1, seq=2)
    ms1-->>MC: 200 OK
    MC-->>c1: deliver OK (seq=2)
    MC->>ms3: forward(c2, seq=2)
    ms3--xMC: 500 ERR (attempt=1)
    c1->>MC: ClientSend(seq=3)
    Note over MC: WorkerDequeue(c1, seq=3)
    MC->>ms1: forward(c2, seq=2)
    ms1--xMC: 500 ERR (attempt=2)
    MC->>ms2: forward(c1, seq=3)
    ms2--xMC: 500 ERR (attempt=1)
    MC->>ms3: forward(c2, seq=2)
    ms3--xMC: 500 ERR (attempt=3)
    MC->>ms3: forward(c1, seq=3)
    ms3-->>MC: 200 OK
    MC-->>c1: deliver OK (seq=3)
    MC->>ms1: forward(c2, seq=2)
    ms1--xMC: 500 ERR (attempt=4)
    MC--xc2: deliver ERR (seq=2, exhausted)
    c2->>MC: ClientSend(seq=3)
    Note over MC: WorkerDequeue(c2, seq=3)
    MC->>ms2: forward(c2, seq=3)
    ms2-->>MC: 200 OK
    MC-->>c2: deliver OK (seq=3)
```
