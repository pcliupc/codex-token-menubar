from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path


@dataclass(frozen=True, slots=True)
class TokenUsage:
    input_tokens: int
    cached_input_tokens: int
    output_tokens: int
    total_tokens: int

    @classmethod
    def from_payload(cls, payload: dict) -> "TokenUsage":
        return cls(
            input_tokens=int(payload.get("input_tokens", 0) or 0),
            cached_input_tokens=int(payload.get("cached_input_tokens", 0) or 0),
            output_tokens=int(payload.get("output_tokens", 0) or 0)
            + int(payload.get("reasoning_output_tokens", 0) or 0),
            total_tokens=int(payload.get("total_tokens", 0) or 0),
        )

    @property
    def uncached_input_tokens(self) -> int:
        return self.input_tokens - self.cached_input_tokens


@dataclass(frozen=True, slots=True)
class TokenEvent:
    session_id: str
    event_ts: datetime
    usage: TokenUsage
    source_path: Path


@dataclass(frozen=True, slots=True)
class FileCheckpoint:
    session_file: Path
    inode: int | None
    mtime: int
    size: int
    last_offset: int
    last_indexed_at: datetime
