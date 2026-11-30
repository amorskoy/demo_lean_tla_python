# BRD001: Lean and TLA pragmatic demo

I want to show clear example of how LEAN and TLA are useful for me as Python engineer.

# Demo environment
We will write several services in Python:

## MS: message server
* takes message from user, echoes it back as "Reply to {message} from {server id}: OK".
* Reply is JSON: message, response_code
* demo should demonstrate both successfull and error respnse code (simulate something happen internally)

## MC: message coordinator
* receives message form client C
* picks random server MS and proxies message to it
* returns response from chosen MS to client C

## C: client
* writes random messages to MC
* each message starts with message id in format f"{client_id}_{message number}"
* waits for response and prints

## Demo orchestrator
Write environment orchestrator bash script. 
* Use linux tool "screen" (it is already installed):
* each category is a separate vertical regions. Sessions inside region are in horizontal layout. Categories are:
  * WS (3 sessions)
  * WC (1 session)
  * C (2 sessions)
* thus each service (Python C,MS,MC) to run in own screen session
* also write separate bash files to run proofs demo, spearate Lean from TLA

# What we want to proof on demo 
* every C recieves response to every message
* only responses to own messages received. Clients should not receieve messages of other clients
* For each C responses from MC are received in the same order as sent requests - FIFO
* Messages from different clients C should not be served by the same queue on MC - so one C should not be blocked by another C
* In a case of error code in MS - the MC should allow up to 3 retries to other random MC before returning error to C

# Topology

```mermaid
%%{init: {
  'flowchart': {'rankSpacing': 200, 'nodeSpacing': 50},
  'themeCSS': '.marker { overflow: visible !important; } .marker path { transform: scale(2.5); transform-box: fill-box; transform-origin: center; }'
}}%%
flowchart LR
  classDef bigBox font-size:48px,padding:30px,stroke-width:4px,stroke:#000;

  WS1[WS]:::bigBox <--> MC[MC]:::bigBox
  WS2[WS]:::bigBox <--> MC
  WS3[WS]:::bigBox <--> MC

  MC <--> C1[C]:::bigBox
  MC <--> C2[C]:::bigBox

  linkStyle default stroke-width:6px,stroke:#000,fill:none;
```
