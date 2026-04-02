"""Analyze transaction usage from MONITOR output."""

from collections import defaultdict
from typing import Iterator, List, Tuple

from ..parsers.monitor import MonitorRecord


def _percentile(sorted_vals: List[int], pct: int) -> int:
    if not sorted_vals:
        return 0
    idx = int(len(sorted_vals) * pct / 100)
    return sorted_vals[min(idx, len(sorted_vals) - 1)]


def analyze_transactions(records: Iterator[MonitorRecord]) -> dict:
    open_txns: dict[str, List[MonitorRecord]] = {}
    completed: List[Tuple[str, List[MonitorRecord], bool]] = []
    total_commands = 0

    for rec in records:
        total_commands += 1

        if rec.command == "MULTI":
            open_txns[rec.client] = []
        elif rec.command == "EXEC":
            if rec.client in open_txns:
                completed.append(
                    (rec.client, open_txns.pop(rec.client), True)
                )
        elif rec.command == "DISCARD":
            if rec.client in open_txns:
                completed.append(
                    (rec.client, open_txns.pop(rec.client), False)
                )
        elif rec.client in open_txns:
            open_txns[rec.client].append(rec)

    committed = [t for t in completed if t[2]]
    discarded = [t for t in completed if not t[2]]
    txn_commands = sum(len(t[1]) for t in completed)

    pattern_counts: dict[Tuple[str, ...], int] = defaultdict(int)
    for _, cmds, was_committed in committed:
        pattern = tuple(c.command for c in cmds)
        pattern_counts[pattern] += 1

    top_patterns = [
        {"pattern": list(pat), "count": cnt, "size": len(pat)}
        for pat, cnt in sorted(
            pattern_counts.items(), key=lambda x: x[1], reverse=True
        )[:20]
    ]

    sizes = sorted(len(t[1]) for t in committed)
    usage = {
        "p50_size": _percentile(sizes, 50),
        "p90_size": _percentile(sizes, 90),
        "p99_size": _percentile(sizes, 99),
        "max_size": sizes[-1] if sizes else 0,
        "avg_size": round(sum(sizes) / len(sizes), 1) if sizes else 0,
    }

    return {
        "total_transactions": len(committed),
        "total_commands": total_commands,
        "commands_in_transactions": txn_commands,
        "discarded_transactions": len(discarded),
        "top_patterns_by_frequency": top_patterns,
        "transaction_usage_analysis": usage,
    }
