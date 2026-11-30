"""Converts an NDJSON trace from mc_coordinator.py into a TLA+ trace-check and runs TLC."""

from __future__ import annotations

import argparse
import copy
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any


def _tla_str(s: str) -> str:
    escaped = s.replace("\\", "\\\\").replace('"', '\\"')
    return f'"{escaped}"'


def _tla_msg(m: dict[str, Any]) -> str:
    return f'[client_id |-> {_tla_str(m["client_id"])}, seq |-> {m["seq"]}]'


def _tla_resp(r: dict[str, Any]) -> str:
    return (
        f'[client_id |-> {_tla_str(r["client_id"])}, seq |-> {r["seq"]}, '
        f'server |-> {_tla_str(r["server"])}, status |-> {_tla_str(r["status"])}]'
    )


def _tla_seq(items: list[str]) -> str:
    return "<<" + ", ".join(items) + ">>"


def _tla_worker_state(ws: dict[str, Any]) -> str:
    if ws["tag"] == "idle":
        return '[tag |-> "idle"]'
    return (
        f'[tag |-> "busy", msg |-> {_tla_msg(ws["msg"])}, '
        f'attempts |-> {ws["attempts"]}, lastServer |-> {_tla_str(ws["lastServer"])}]'
    )


def _tla_func(mapping: dict[str, str]) -> str:
    parts = [f"{_tla_str(k)} :> {v}" for k, v in sorted(mapping.items())]
    return "(" + " @@ ".join(parts) + ")"


def build_states(events: list[dict[str, Any]], clients: list[str]) -> list[dict[str, Any]]:
    state: dict[str, Any] = {
        "sent": {c: [] for c in clients},
        "queues": {c: [] for c in clients},
        "workerState": {c: {"tag": "idle"} for c in clients},
        "delivered": {c: [] for c in clients},
    }
    states = [copy.deepcopy(state)]

    for ev in events:
        kind = ev["event"]
        c = ev["client_id"]
        seq = ev["seq"]

        if kind == "ClientSend":
            msg = {"client_id": c, "seq": seq}
            state["sent"][c].append(msg)
            state["queues"][c].append(msg)
        elif kind == "WorkerDequeue":
            if state["queues"][c]:
                msg = state["queues"][c].pop(0)
            else:
                msg = {"client_id": c, "seq": seq}
            state["workerState"][c] = {
                "tag": "busy",
                "msg": msg,
                "attempts": 0,
                "lastServer": "NONE",
            }
        elif kind == "WorkerTrySuccess":
            resp = {
                "client_id": c,
                "seq": seq,
                "server": ev["server"],
                "status": "OK",
            }
            state["delivered"][c].append(resp)
            state["workerState"][c] = {"tag": "idle"}
        elif kind == "WorkerTryFail":
            if ev.get("exhausted"):
                resp = {
                    "client_id": c,
                    "seq": seq,
                    "server": ev["server"],
                    "status": "ERR",
                }
                state["delivered"][c].append(resp)
                state["workerState"][c] = {"tag": "idle"}
            else:
                cur_msg = state["workerState"][c].get("msg", {"client_id": c, "seq": seq})
                state["workerState"][c] = {
                    "tag": "busy",
                    "msg": cur_msg,
                    "attempts": ev["attempt"],
                    "lastServer": ev["server"],
                }
        else:
            raise ValueError(f"Unknown trace event: {kind}")

        states.append(copy.deepcopy(state))

    return states


def render_trace_state(st: dict[str, Any]) -> str:
    sent_str = _tla_func({c: _tla_seq([_tla_msg(m) for m in lst]) for c, lst in st["sent"].items()})
    queues_str = _tla_func(
        {c: _tla_seq([_tla_msg(m) for m in lst]) for c, lst in st["queues"].items()}
    )
    ws_str = _tla_func({c: _tla_worker_state(ws) for c, ws in st["workerState"].items()})
    deliv_str = _tla_func(
        {c: _tla_seq([_tla_resp(r) for r in lst]) for c, lst in st["delivered"].items()}
    )
    return (
        f"[sent |-> {sent_str}, "
        f"queues |-> {queues_str}, "
        f"workerState |-> {ws_str}, "
        f"delivered |-> {deliv_str}]"
    )


def render_tla_check_module(states: list[dict[str, Any]]) -> str:
    trace_entries = ",\n    ".join(render_trace_state(s) for s in states)
    return f"""---------------------------- MODULE MCTraceCheck ----------------------------
EXTENDS Naturals, Sequences, FiniteSets, TLC

CONSTANTS Clients, Servers, MaxSeq, MaxRetries
VARIABLES sent, queues, workerState, delivered, idx

MC == INSTANCE MCSystem

TraceData == <<
    {trace_entries}
>>

Init ==
    /\\ idx = 1
    /\\ sent = TraceData[1].sent
    /\\ queues = TraceData[1].queues
    /\\ workerState = TraceData[1].workerState
    /\\ delivered = TraceData[1].delivered
    /\\ MC!Init

Next ==
    /\\ idx < Len(TraceData)
    /\\ idx' = idx + 1
    /\\ sent' = TraceData[idx'].sent
    /\\ queues' = TraceData[idx'].queues
    /\\ workerState' = TraceData[idx'].workerState
    /\\ delivered' = TraceData[idx'].delivered
    /\\ MC!Next

TraceFinished ==
    /\\ idx = Len(TraceData)
    /\\ UNCHANGED <<sent, queues, workerState, delivered, idx>>

vars == <<sent, queues, workerState, delivered, idx>>

Spec == Init /\\ [][Next \\/ TraceFinished]_vars /\\ WF_vars(Next)

TraceInvariants ==
    /\\ MC!TypeInvariant
    /\\ MC!ClientIsolation
    /\\ MC!PerClientFIFO
    /\\ MC!BoundedRetries

TraceReachedEnd == <> (idx = Len(TraceData))

ConcurrentWorkers ==
    Cardinality(Clients) < 2 \\/
    <>(\\E c1, c2 \\in Clients :
        c1 /= c2 /\\ workerState[c1].tag = "busy" /\\ workerState[c2].tag = "busy")

=============================================================================
"""


def render_tla_check_cfg(clients: list[str], servers: list[str], max_seq: int) -> str:
    c_set = "{" + ", ".join(_tla_str(c) for c in clients) + "}"
    s_set = "{" + ", ".join(_tla_str(s) for s in servers) + "}"
    return f"""SPECIFICATION Spec

CONSTANTS
    Clients = {c_set}
    Servers = {s_set}
    MaxSeq = {max_seq}
    MaxRetries = 3

INVARIANTS
    TraceInvariants

PROPERTIES
    TraceReachedEnd
    ConcurrentWorkers
"""


def find_tla_jar(explicit_jar: str | None) -> Path:
    base = Path(__file__).resolve().parent.parent
    candidates = [
        Path(explicit_jar) if explicit_jar else None,
        Path(os.environ["TLA2TOOLS_JAR"]) if os.environ.get("TLA2TOOLS_JAR") else None,
        base / "deps" / "tla2tools.jar",
        Path.home() / "tla2tools.jar",
    ]
    for c in candidates:
        if c and c.is_file():
            return c
    raise FileNotFoundError("tla2tools.jar not found; set TLA2TOOLS_JAR or place in deps/")


def render_mermaid_markdown(
    events: list[dict[str, Any]],
    clients: list[str],
    servers: list[str],
    simulate_bug: str,
    tlc_rc: int,
) -> str:
    lines: list[str] = [
        f"# TLA+ Trace Sequence Diagram (`simulate_bug={simulate_bug}`)",
        "",
        f"- **Events:** {len(events)} ({len(events) + 1} states)",
        f"- **TLC Result:** {'PASS' if tlc_rc == 0 else f'VIOLATION (exit={tlc_rc})'}",
        "",
        "```mermaid",
        "%%{init: {'theme': 'default', 'themeVariables': {'fontSize': '20px'}, "
        "'sequence': {'actorFontSize': 20, 'messageFontSize': 18, 'noteFontSize': 16, "
        "'actorMargin': 60}}}%%",
        "sequenceDiagram",
        "    autonumber",
    ]
    for c in clients:
        lines.append(f"    participant {c} as Client {c}")
    lines.append("    participant MC as MC Coordinator")
    for s in servers:
        lines.append(f"    participant {s} as Server {s}")

    for ev in events:
        kind = ev["event"]
        c = ev["client_id"]
        seq = ev["seq"]
        if kind == "ClientSend":
            lines.append(f"    {c}->>MC: ClientSend(seq={seq})")
        elif kind == "WorkerDequeue":
            lines.append(f"    Note over MC: WorkerDequeue({c}, seq={seq})")
        elif kind == "WorkerTryFail":
            s = ev["server"]
            attempt = ev["attempt"]
            exhausted = ev.get("exhausted", False)
            lines.append(f"    MC->>{s}: forward({c}, seq={seq})")
            lines.append(f"    {s}--xMC: 500 ERR (attempt={attempt})")
            if exhausted:
                lines.append(f"    MC--x{c}: deliver ERR (seq={seq}, exhausted)")
        elif kind == "WorkerTrySuccess":
            s = ev["server"]
            lines.append(f"    MC->>{s}: forward({c}, seq={seq})")
            lines.append(f"    {s}-->>MC: 200 OK")
            lines.append(f"    MC-->>{c}: deliver OK (seq={seq})")

    lines.append("```")
    lines.append("")
    return "\n".join(lines)


DEFAULT_MERMAID_DIR = (
    Path(__file__).resolve().parent.parent / "docs" / "samples" / "tla_traces"
)


def validate_trace(
    trace_file: Path,
    tla_jar: Path,
    simulate_bug: str = "none",
    mermaid_out: Path | None = None,
) -> int:
    raw_lines = [ln.strip() for ln in trace_file.read_text(encoding="utf-8").splitlines() if ln.strip()]
    if not raw_lines:
        print(f"[trace_to_tla] Error: trace file {trace_file} is empty.", file=sys.stderr)
        return 1

    events = [json.loads(ln) for ln in raw_lines]
    clients = sorted({ev["client_id"] for ev in events})
    servers = sorted({"ms1", "ms2", "ms3"} | {ev["server"] for ev in events if "server" in ev})
    max_seq = max(ev["seq"] for ev in events)

    states = build_states(events, clients)
    tla_src_dir = Path(__file__).resolve().parent.parent / "tla"

    with tempfile.TemporaryDirectory(prefix="mc_trace_check_") as tmpdir:
        tmp = Path(tmpdir)
        shutil.copy2(tla_src_dir / "MCSystem.tla", tmp / "MCSystem.tla")
        (tmp / "MCTraceCheck.tla").write_text(render_tla_check_module(states), encoding="utf-8")
        (tmp / "MCTraceCheck.cfg").write_text(
            render_tla_check_cfg(clients, servers, max_seq), encoding="utf-8"
        )

        cmd = [
            "java",
            "-cp",
            str(tla_jar),
            "tlc2.TLC",
            "-workers",
            "1",
            "-config",
            "MCTraceCheck.cfg",
            "MCTraceCheck.tla",
        ]
        print(
            f"[trace_to_tla] Validating {len(events)} Python trace events "
            f"({len(states)} states) against fixed MCSystem.tla...",
            flush=True,
        )
        proc = subprocess.run(cmd, cwd=tmp, text=True, capture_output=True)

        out_path = mermaid_out or (DEFAULT_MERMAID_DIR / f"mc_trace_{simulate_bug}.md")
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(
            render_mermaid_markdown(events, clients, servers, simulate_bug, proc.returncode),
            encoding="utf-8",
        )
        print(f"[trace_to_tla] Mermaid trace diagram saved: {out_path}", flush=True)

        if proc.returncode != 0:
            print("[trace_to_tla] FAIL: Python trace violated MCSystem.tla!", file=sys.stderr)
            if "Error: Deadlock reached." in proc.stdout:
                print(
                    "[trace_to_tla] Note: TLC 'Deadlock reached' during trace replay means the "
                    "Python trace attempted a state transition forbidden by MCSystem!Next "
                    "(the final printed state is the last valid state before the illegal step).",
                    file=sys.stderr,
                )
            if "Error: Temporal properties were violated." in proc.stdout:
                print(
                    "[trace_to_tla] Note: TLC 'Temporal properties were violated' means the "
                    "trace either did not reach the end or never showed concurrent per-client "
                    "workers (ConcurrentWorkers: e.g. shared-queue serialized c1 and c2).",
                    file=sys.stderr,
                )
            print(proc.stdout, file=sys.stderr)
            print(proc.stderr, file=sys.stderr)
            return proc.returncode

        print("[trace_to_tla] PASS: Python execution trace conforms to MCSystem.tla.", flush=True)
        return 0


def main() -> None:
    parser = argparse.ArgumentParser(description="Validate Python NDJSON trace against MCSystem.tla")
    parser.add_argument("--trace-file", required=True, help="Path to NDJSON trace file")
    parser.add_argument("--tla-jar", default=None, help="Optional path to tla2tools.jar")
    parser.add_argument("--simulate-bug", default="none", help="Demo case name for output filename")
    parser.add_argument("--mermaid-out", default=None, help="Optional output path for Mermaid markdown")
    args = parser.parse_args()

    tla_jar = find_tla_jar(args.tla_jar)
    mermaid_path = Path(args.mermaid_out) if args.mermaid_out else None
    sys.exit(validate_trace(Path(args.trace_file), tla_jar, args.simulate_bug, mermaid_path))


if __name__ == "__main__":
    main()
