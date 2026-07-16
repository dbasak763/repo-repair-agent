"""Append-only JSONL audit records without private chain-of-thought."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from pydantic import BaseModel


class JsonlAuditLog:
    def __init__(self, path: Path) -> None:
        self.path = path

    def append(self, event_type: str, payload: BaseModel | dict[str, Any]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        body = payload.model_dump(mode="json") if isinstance(payload, BaseModel) else payload
        record = {"event_type": event_type, "payload": body}
        with self.path.open("a", encoding="utf-8") as stream:
            stream.write(json.dumps(record, sort_keys=True, separators=(",", ":")) + "\n")
