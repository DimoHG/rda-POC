"""Analyze slow commands from SLOWLOG data."""

from collections import defaultdict
from typing import Iterator

from ..parsers.slowlog import SlowlogEntry


def analyze_slowlog(entries: Iterator[SlowlogEntry]) -> dict:
    all_entries = sorted(entries, key=lambda e: e.duration_us, reverse=True)

    slow_commands = [
        {
            "id": e.id,
            "timestamp": e.timestamp,
            "duration_us": e.duration_us,
            "duration_ms": round(e.duration_us / 1000, 2),
            "command": e.command,
            "args": e.args[:5],
            "client": e.client,
        }
        for e in all_entries[:50]
    ]

    cmd_freq: dict[str, dict] = defaultdict(
        lambda: {"count": 0, "total_us": 0, "max_us": 0}
    )
    for e in all_entries:
        cmd_freq[e.command]["count"] += 1
        cmd_freq[e.command]["total_us"] += e.duration_us
        cmd_freq[e.command]["max_us"] = max(
            cmd_freq[e.command]["max_us"], e.duration_us
        )

    slow_command_frequency = [
        {
            "command": cmd,
            "count": s["count"],
            "total_us": s["total_us"],
            "avg_us": round(s["total_us"] / s["count"]),
            "max_us": s["max_us"],
        }
        for cmd, s in sorted(
            cmd_freq.items(), key=lambda x: x[1]["count"], reverse=True
        )
    ]

    key_freq: dict[str, int] = defaultdict(int)
    for e in all_entries:
        if e.args:
            key_freq[e.args[0]] += 1

    slow_key_correlation = [
        {"key": k, "slow_count": c}
        for k, c in sorted(
            key_freq.items(), key=lambda x: x[1], reverse=True
        )[:20]
    ]

    return {
        "total_slow_commands": len(all_entries),
        "slow_commands": slow_commands,
        "slow_command_frequency": slow_command_frequency,
        "slow_key_correlation": slow_key_correlation,
    }
