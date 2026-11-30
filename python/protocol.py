"""Shared JSON protocol constants and payload helpers (KISS, stdlib-only)."""

from __future__ import annotations

from typing import Any

MAX_RETRIES = 3
HTTP_OK = 200
HTTP_ERR = 500


def make_request(client_id: str, seq: int, message: str) -> dict[str, Any]:
    return {
        "client_id": client_id,
        "seq": seq,
        "message": message,
    }


def make_response(
    client_id: str,
    seq: int,
    server_id: str,
    response_code: int,
    message: str,
) -> dict[str, Any]:
    return {
        "client_id": client_id,
        "seq": seq,
        "server_id": server_id,
        "response_code": response_code,
        "message": message,
    }


def validate_request(payload: Any) -> tuple[str, int, str]:
    if not isinstance(payload, dict):
        raise ValueError("Payload must be a JSON object")
    client_id = payload.get("client_id")
    seq = payload.get("seq")
    message = payload.get("message")
    if not isinstance(client_id, str) or not client_id:
        raise ValueError("Invalid 'client_id'")
    if not isinstance(seq, int) or isinstance(seq, bool) or seq < 1:
        raise ValueError("Invalid 'seq'")
    if not isinstance(message, str) or not message:
        raise ValueError("Invalid 'message'")
    return client_id, seq, message
