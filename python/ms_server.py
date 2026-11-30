"""MS (Message Server): echoes messages with simulated delay and error rate."""

from __future__ import annotations

import argparse
import json
import random
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

try:
    from .protocol import HTTP_ERR, HTTP_OK, make_response, validate_request
except ImportError:  # pragma: no cover
    from protocol import HTTP_ERR, HTTP_OK, make_response, validate_request


def make_handler(server_id: str, error_rate: float, delay: float) -> type[BaseHTTPRequestHandler]:
    class MSHandler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:
            # Suppress default stderr HTTP access logs; we print clean structured lines.
            return

        def _send_json(self, status_code: int, body: dict[str, Any]) -> None:
            raw = json.dumps(body).encode("utf-8")
            self.send_response(status_code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def do_POST(self) -> None:
            if self.path != "/process":
                self._send_json(404, {"error": "Not found"})
                return

            length = int(self.headers.get("Content-Length", "0"))
            raw_body = self.rfile.read(length)
            try:
                payload = json.loads(raw_body.decode("utf-8"))
                client_id, seq, message = validate_request(payload)
            except (UnicodeDecodeError, json.JSONDecodeError, ValueError) as exc:
                self._send_json(400, {"error": str(exc)})
                return

            if delay > 0:
                time.sleep(delay)

            if random.random() < error_rate:
                resp = make_response(
                    client_id=client_id,
                    seq=seq,
                    server_id=server_id,
                    response_code=HTTP_ERR,
                    message=f"Error processing {message} on {server_id}",
                )
                print(
                    f"[{server_id}] ERR 500 client={client_id} seq={seq} msg={message!r}",
                    flush=True,
                )
                self._send_json(HTTP_ERR, resp)
            else:
                resp = make_response(
                    client_id=client_id,
                    seq=seq,
                    server_id=server_id,
                    response_code=HTTP_OK,
                    message=f"Reply to {message} from {server_id}: OK",
                )
                print(
                    f"[{server_id}] OK  200 client={client_id} seq={seq} msg={message!r}",
                    flush=True,
                )
                self._send_json(HTTP_OK, resp)

    return MSHandler


def main() -> None:
    parser = argparse.ArgumentParser(description="MS: Message Server")
    parser.add_argument("--server-id", required=True, help="Server identifier (e.g. ms1)")
    parser.add_argument("--host", default="127.0.0.1", help="Bind host")
    parser.add_argument("--port", type=int, required=True, help="Bind port")
    parser.add_argument("--error-rate", type=float, default=0.25, help="Simulated error rate (0..1)")
    parser.add_argument("--delay", type=float, default=0.1, help="Simulated processing delay (seconds)")
    args = parser.parse_args()

    handler_cls = make_handler(args.server_id, args.error_rate, args.delay)
    server = ThreadingHTTPServer((args.host, args.port), handler_cls)
    print(
        f"[{args.server_id}] listening on http://{args.host}:{args.port} "
        f"(error_rate={args.error_rate}, delay={args.delay}s)",
        flush=True,
    )
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print(f"\n[{args.server_id}] shutting down", flush=True)
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
