"""Analyze pipeline usage from MONITOR output."""

from collections import defaultdict
from typing import Iterator, List

from ..parsers.monitor import MonitorRecord

DEFAULT_EPSILON_MS = 0.75


def _detect_pipelines(
    records: List[MonitorRecord], epsilon_ms: float
) -> List[List[MonitorRecord]]:
    """Group consecutive commands from the same client within *epsilon_ms*."""
    if not records:
        return []

    epsilon_s = epsilon_ms / 1000.0
    pipelines: List[List[MonitorRecord]] = []
    group: List[MonitorRecord] = [records[0]]

    for rec in records[1:]:
        prev = group[-1]
        if (
            rec.client == prev.client
            and (rec.timestamp - prev.timestamp) <= epsilon_s
        ):
            group.append(rec)
        else:
            if len(group) > 1:
                pipelines.append(group)
            group = [rec]

    if len(group) > 1:
        pipelines.append(group)

    return pipelines


def _percentile(sorted_vals: List[int], pct: int) -> int:
    if not sorted_vals:
        return 0
    idx = int(len(sorted_vals) * pct / 100)
    return sorted_vals[min(idx, len(sorted_vals) - 1)]


def analyze_pipelines(
    records: Iterator[MonitorRecord],
    epsilon_ms: float = DEFAULT_EPSILON_MS,
) -> dict:
    all_records = sorted(records, key=lambda r: r.timestamp)
    total_commands = len(all_records)

    pipelines = _detect_pipelines(all_records, epsilon_ms)

    pipelined_cmd_count = sum(len(p) for p in pipelines)
    single_count = total_commands - pipelined_cmd_count
    pipelined_pct = (
        round(pipelined_cmd_count / total_commands * 100, 2)
        if total_commands
        else 0.0
    )

    client_max: dict[str, int] = defaultdict(int)
    for p in pipelines:
        c = p[0].client
        client_max[c] = max(client_max[c], len(p))

    top_clients = [
        {"client": c, "max_pipeline_size": s}
        for c, s in sorted(
            client_max.items(), key=lambda x: x[1], reverse=True
        )[:20]
    ]

    sizes = sorted(len(p) for p in pipelines)
    pipeline_usage = {
        "p50_size": _percentile(sizes, 50),
        "p90_size": _percentile(sizes, 90),
        "p99_size": _percentile(sizes, 99),
        "max_size": sizes[-1] if sizes else 0,
        "avg_size": round(sum(sizes) / len(sizes), 1) if sizes else 0,
    }

    return {
        "total_pipelines": len(pipelines),
        "total_commands": total_commands,
        "pipelined_command_count": pipelined_cmd_count,
        "single_command_count": single_count,
        "pipelined_pct": pipelined_pct,
        "top_clients_by_max_pipeline": top_clients,
        "pipeline_usage_analysis": pipeline_usage,
    }
