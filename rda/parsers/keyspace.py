"""Parse keyspace dump (JSONL) from capture."""

import json
from dataclasses import dataclass
from typing import Iterator, Optional


@dataclass
class KeyEntry:
    key: str
    type: str
    size: int
    ttl: int       # -1 = no TTL, -2 = expired/missing
    freq: Optional[int]  # LFU access frequency, None if unavailable


def parse_file(path: str) -> Iterator[KeyEntry]:
    """Parse a JSONL keyspace dump."""
    with open(path) as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                d = json.loads(line)
            except json.JSONDecodeError:
                continue

            yield KeyEntry(
                key=d.get("key", ""),
                type=d.get("type", "unknown"),
                size=d.get("size", 0) or 0,
                ttl=d.get("ttl", -1),
                freq=d.get("freq"),
            )
