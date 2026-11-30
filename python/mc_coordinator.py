"""MC (Message Coordinator): per-client FIFO queues, worker isolation, and bounded retries."""

from __future__ import annotations

import argparse
import json
import queue
import random
import threading
import urllib.error
import urllib.request
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

try:
    from .protocol import HTTP_ERR, HTTP_OK, MAX_RETRIES, make_response, validate_request
except ImportError:  # pragma: no cover
    from protocol import HTTP_ERR, HTTP_OK, MAX_RETRIES, make_response, validate_request

SIMULATE_BUG_MODES = ("none", "same-server", "exceed-retries", "shared-queue")


@dataclass
class QueueItem:
    payload: dict[str, Any]
    done: threading.Event
    result: dict[str, Any] | None = None


def pick_other_server(
    servers: list[str],
    last_server: str | None,
    allow_same: bool = False,
) -> str:
    if allow_same or len(servers) == 1 or last_server is None:
        return random.choice(servers)
    candidates = [s for s in servers if s != last_server]
    return random.choice(candidates)


def forward_to_ms(ms_url: str, payload: dict[str, Any], timeout: float = 5.0) -> dict[str, Any]:
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url=f"{ms_url.rstrip('/')}/process",
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode("utf-8", errors="replace")
        try:
            body = json.loads(raw)
            if isinstance(body, dict):
                return body
        except json.JSONDecodeError:
            pass
        return make_response(
            client_id=payload["client_id"],
            seq=payload["seq"],
            server_id=ms_url,
            response_code=exc.code or HTTP_ERR,
            message=f"HTTP {exc.code} from {ms_url}",
        )
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        return make_response(
            client_id=payload["client_id"],
            seq=payload["seq"],
            server_id=ms_url,
            response_code=HTTP_ERR,
            message=f"Connection error to {ms_url}: {exc}",
        )


class MessageCoordinator:
    def __init__(
        self,
        servers: list[str],
        max_retries: int = MAX_RETRIES,
        trace_file: str | Path | None = None,
        simulate_bug: str = "none",
    ) -> None:
        if not servers:
            raise ValueError("At least one MS server URL is required")
        if simulate_bug not in SIMULATE_BUG_MODES:
            raise ValueError(f"Unknown simulate_bug mode: {simulate_bug}")
        self.servers = servers
        self.max_retries = max_retries
        self.simulate_bug = simulate_bug
        self._trace_path = Path(trace_file) if trace_file else None
        if self._trace_path is not None:
            self._trace_path.parent.mkdir(parents=True, exist_ok=True)
            self._trace_path.write_text("", encoding="utf-8")
        self._trace_lock = threading.Lock()
        self._lock = threading.Lock()
        self._client_queues: dict[str, queue.Queue[QueueItem]] = {}

    def _emit_trace(self, event: dict[str, Any]) -> None:
        if self._trace_path is None:
            return
        line = json.dumps(event) + "\n"
        with self._trace_lock:
            with self._trace_path.open("a", encoding="utf-8") as fh:
                fh.write(line)

    def _get_or_create_queue(self, client_id: str) -> queue.Queue[QueueItem]:
        queue_key = "__shared__" if self.simulate_bug == "shared-queue" else client_id
        with self._lock:
            q = self._client_queues.get(queue_key)
            if q is None:
                q = queue.Queue()
                self._client_queues[queue_key] = q
                worker = threading.Thread(
                    target=self._worker_loop,
                    args=(queue_key, q),
                    name=f"mc-worker-{queue_key}",
                    daemon=True,
                )
                worker.start()
                print(f"[MC] created dedicated queue & worker for client={queue_key}", flush=True)
            return q

    def _worker_loop(self, queue_key: str, q: queue.Queue[QueueItem]) -> None:
        while True:
            item = q.get()
            try:
                self._emit_trace(
                    {
                        "event": "WorkerDequeue",
                        "client_id": item.payload["client_id"],
                        "seq": item.payload["seq"],
                    }
                )
                item.result = self._process_with_retries(item.payload)
            finally:
                item.done.set()
                q.task_done()

    def _process_with_retries(self, payload: dict[str, Any]) -> dict[str, Any]:
        client_id = payload["client_id"]
        seq = payload["seq"]
        last_server: str | None = None
        last_response: dict[str, Any] | None = None
        effective_max_retries = (
            self.max_retries + 2 if self.simulate_bug == "exceed-retries" else self.max_retries
        )
        allow_same = self.simulate_bug == "same-server"

        for attempt in range(effective_max_retries + 1):
            ms_url = pick_other_server(self.servers, last_server, allow_same=allow_same)
            last_server = ms_url
            resp = forward_to_ms(ms_url, payload)
            code = resp.get("response_code", HTTP_ERR)
            server_id = resp.get("server_id", ms_url)

            if code == HTTP_OK:
                self._emit_trace(
                    {
                        "event": "WorkerTrySuccess",
                        "client_id": client_id,
                        "seq": seq,
                        "server": server_id,
                    }
                )
                retry_note = f" (after {attempt} retry/retries)" if attempt > 0 else ""
                print(
                    f"[MC] OK  client={client_id} seq={seq} via {server_id}{retry_note}",
                    flush=True,
                )
                return resp

            last_response = resp
            exhausted = attempt >= effective_max_retries
            self._emit_trace(
                {
                    "event": "WorkerTryFail",
                    "client_id": client_id,
                    "seq": seq,
                    "server": server_id,
                    "attempt": attempt + 1,
                    "exhausted": exhausted,
                }
            )
            if not exhausted:
                print(
                    f"[MC] ERR client={client_id} seq={seq} from {server_id} "
                    f"(attempt {attempt + 1}/{effective_max_retries + 1}), retrying...",
                    flush=True,
                )

        assert last_response is not None
        print(
            f"[MC] FAIL client={client_id} seq={seq} exhausted {effective_max_retries} retries",
            flush=True,
        )
        return last_response

    def submit(self, payload: dict[str, Any]) -> dict[str, Any]:
        q = self._get_or_create_queue(payload["client_id"])
        item = QueueItem(payload=payload, done=threading.Event())
        self._emit_trace(
            {
                "event": "ClientSend",
                "client_id": payload["client_id"],
                "seq": payload["seq"],
            }
        )
        q.put(item)
        item.done.wait()
        assert item.result is not None
        return item.result


def make_handler(coordinator: MessageCoordinator) -> type[BaseHTTPRequestHandler]:
    class MCHandler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:
            return

        def _send_json(self, status_code: int, body: dict[str, Any]) -> None:
            raw = json.dumps(body).encode("utf-8")
            self.send_response(status_code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def do_POST(self) -> None:
            if self.path != "/send":
                self._send_json(404, {"error": "Not found"})
                return

            length = int(self.headers.get("Content-Length", "0"))
            raw_body = self.rfile.read(length)
            try:
                payload = json.loads(raw_body.decode("utf-8"))
                validate_request(payload)
            except (UnicodeDecodeError, json.JSONDecodeError, ValueError) as exc:
                self._send_json(400, {"error": str(exc)})
                return

            resp = coordinator.submit(payload)
            status = HTTP_OK if resp.get("response_code") == HTTP_OK else HTTP_ERR
            self._send_json(status, resp)

    return MCHandler


def main() -> None:
    parser = argparse.ArgumentParser(description="MC: Message Coordinator")
    parser.add_argument("--host", default="127.0.0.1", help="Bind host")
    parser.add_argument("--port", type=int, default=8000, help="Bind port")
    parser.add_argument(
        "--servers",
        default="http://127.0.0.1:8001,http://127.0.0.1:8002,http://127.0.0.1:8003",
        help="Comma-separated MS URLs",
    )
    parser.add_argument("--max-retries", type=int, default=MAX_RETRIES, help="Max retries on MS error")
    parser.add_argument("--trace-file", default=None, help="Optional NDJSON trace output file")
    parser.add_argument(
        "--simulate-bug",
        choices=SIMULATE_BUG_MODES,
        default="none",
        help="Optional bug simulation mode for Break-and-Catch verification demo",
    )
    args = parser.parse_args()

    servers = [s.strip() for s in args.servers.split(",") if s.strip()]
    coordinator = MessageCoordinator(
        servers=servers,
        max_retries=args.max_retries,
        trace_file=args.trace_file,
        simulate_bug=args.simulate_bug,
    )
    server = ThreadingHTTPServer((args.host, args.port), make_handler(coordinator))
    print(
        f"[MC] listening on http://{args.host}:{args.port} "
        f"servers={servers} max_retries={args.max_retries} simulate_bug={args.simulate_bug}",
        flush=True,
    )
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n[MC] shutting down", flush=True)
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
