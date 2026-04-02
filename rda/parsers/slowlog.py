"""Parse Redis SLOWLOG output (JSONL format from capture)."""

import json
from dataclasses import dataclass, field
from typing import Iterator, List


@dataclass
class SlowlogEntry:
    id: int
    timestamp: float
    duration_us: int
    command: str
    args: List[str] = field(default_factory=list)
    client: str = ""
    client_name: str = ""


def parse_file(path: str) -> Iterator[SlowlogEntry]:
    """Parse a JSONL slowlog capture file."""
    with open(path) as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                d = json.loads(line)
            except json.JSONDecodeError:
                continue

            cmd_parts = d.get("command", [])
            if isinstance(cmd_parts, str):
                cmd_parts = cmd_parts.split()
            command = cmd_parts[0] if cmd_parts else ""
            args = cmd_parts[1:] if len(cmd_parts) > 1 else []

            yield SlowlogEntry(
                id=d.get("id", 0),
                timestamp=d.get("timestamp", 0),
                duration_us=d.get("duration_us", 0),
                command=command.upper() if command else "",
                args=args,
                client=d.get("client", ""),
                client_name=d.get("client_name", ""),
            )
