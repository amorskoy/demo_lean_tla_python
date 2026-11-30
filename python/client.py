"""C (Client): sends numbered random messages to MC and verifies FIFO & isolation."""

from __future__ import annotations

import argparse
import json
import random
import time
import urllib.error
import urllib.request
from typing import Any

try:
    from .protocol import HTTP_OK, make_request
except ImportError:  # pragma: no cover
    from protocol import HTTP_OK, make_request

SAMPLE_WORDS = [
    "alpha",
    "bravo",
    "charlie",
    "delta",
    "echo",
    "foxtrot",
    "golf",
    "hotel",
    "india",
    "juliet",
]


def send_to_mc(mc_url: str, payload: dict[str, Any], timeout: float = 15.0) -> dict[str, Any]:
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url=f"{mc_url.rstrip('/')}/send",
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
        return {
            "client_id": payload["client_id"],
            "seq": payload["seq"],
            "server_id": "mc",
            "response_code": exc.code or 500,
            "message": f"HTTP {exc.code}: {raw}",
        }


def main() -> None:
    parser = argparse.ArgumentParser(description="C: Client")
    parser.add_argument("--client-id", required=True, help="Client identifier (e.g. c1)")
    parser.add_argument("--mc-url", default="http://127.0.0.1:8000", help="MC base URL")
    parser.add_argument("--interval", type=float, default=1.5, help="Seconds between requests")
    parser.add_argument("--count", type=int, default=0, help="Number of messages (0 = infinite)")
    args = parser.parse_args()

    print(
        f"[{args.client_id}] starting -> MC={args.mc_url} interval={args.interval}s",
        flush=True,
    )
    seq = 0
    try:
        while args.count == 0 or seq < args.count:
            seq += 1
            text = " ".join(random.choices(SAMPLE_WORDS, k=2))
            message = f"{args.client_id}_{seq} {text}"
            payload = make_request(client_id=args.client_id, seq=seq, message=message)

            try:
                resp = send_to_mc(args.mc_url, payload)
            except (urllib.error.URLError, TimeoutError, OSError) as exc:
                print(f"[{args.client_id}] seq={seq} CONNECTION_ERR: {exc}", flush=True)
                time.sleep(args.interval)
                continue

            resp_client = resp.get("client_id")
            resp_seq = resp.get("seq")
            code = resp.get("response_code")
            server_id = resp.get("server_id", "?")
            resp_msg = resp.get("message", "")

            if resp_client != args.client_id or resp_seq != seq:
                print(
                    f"[{args.client_id}] VIOLATION expected=({args.client_id},{seq}) "
                    f"got=({resp_client},{resp_seq}) resp={resp}",
                    flush=True,
                )
            elif code == HTTP_OK:
                print(
                    f"[{args.client_id}] OK  seq={seq} via={server_id} -> {resp_msg}",
                    flush=True,
                )
            else:
                print(
                    f"[{args.client_id}] ERR seq={seq} code={code} via={server_id} -> {resp_msg}",
                    flush=True,
                )

            if args.count == 0 or seq < args.count:
                time.sleep(args.interval)
    except KeyboardInterrupt:
        print(f"\n[{args.client_id}] shutting down", flush=True)


if __name__ == "__main__":
    main()
