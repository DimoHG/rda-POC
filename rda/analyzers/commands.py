"""Analyze command distribution from MONITOR output."""

from collections import defaultdict
from typing import Iterator

from ..parsers.monitor import (
    MonitorRecord,
    WRITE_COMMANDS,
    ADMIN_COMMANDS,
    PUBSUB_COMMANDS,
)

EXPENSIVE_COMMANDS = {
    "KEYS": "O(N) scan of entire keyspace",
    "SORT": "O(N+M*log(M)) sort operation",
    "SMEMBERS": "O(N) full set retrieval",
    "HGETALL": "O(N) full hash retrieval",
    "LRANGE": "potentially O(N) list range scan",
}


def analyze_commands(records: Iterator[MonitorRecord]) -> dict:
    cmd_total = defaultdict(int)
    type_counts = {"read": 0, "write": 0, "admin": 0, "pubsub": 0}
    expensive = []
    total = 0

    for rec in records:
        cmd_total[rec.command] += 1
        total += 1

        if rec.command in ADMIN_COMMANDS:
            type_counts["admin"] += 1
        elif rec.command in PUBSUB_COMMANDS:
            type_counts["pubsub"] += 1
        elif rec.command in WRITE_COMMANDS:
            type_counts["write"] += 1
        else:
            type_counts["read"] += 1

        if rec.command in EXPENSIVE_COMMANDS:
            expensive.append({
                "command": rec.command,
                "args": rec.args[:4],
                "timestamp": rec.timestamp,
                "client": rec.client,
                "reason": EXPENSIVE_COMMANDS[rec.command],
            })

    command_counts = [
        {"command": cmd, "count": cnt}
        for cmd, cnt in sorted(
            cmd_total.items(), key=lambda x: x[1], reverse=True
        )
    ]

    return {
        "total_commands": total,
        "command_counts": command_counts,
        "command_by_type": type_counts,
        "expensive_commands": expensive[:100],
    }
