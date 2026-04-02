"""Aggregate parsed MONITOR records into hot key / hot namespace results."""

from collections import defaultdict
from typing import Iterator

from .crc16 import key_slot
from .parser import MonitorRecord


def analyze_hotkeys(
    records: Iterator[MonitorRecord], top_n: int = 20
) -> dict:
    """Analyze records and return hot keys + hot namespaces."""

    # Per-key accumulators
    key_ops = defaultdict(int)
    key_reads = defaultdict(int)
    key_writes = defaultdict(int)
    key_types = {}  # last-seen type wins

    for rec in records:
        key_ops[rec.key] += 1
        if rec.is_write:
            key_writes[rec.key] += 1
        else:
            key_reads[rec.key] += 1
        if rec.key_type != "unknown" or rec.key not in key_types:
            key_types[rec.key] = rec.key_type

    # Build hot_keys list
    sorted_keys = sorted(key_ops.keys(), key=lambda k: key_ops[k], reverse=True)[:top_n]

    hot_keys = []
    for k in sorted_keys:
        reads = key_reads.get(k, 0)
        writes = key_writes.get(k, 0)
        rw_ratio = round(reads / writes, 2) if writes > 0 else float("inf")

        ns = k.split(":")[0] if ":" in k else ""
        hot_keys.append({
            "key": k,
            "total_ops": key_ops[k],
            "reads": reads,
            "writes": writes,
            "rw_ratio": rw_ratio,
            "type": key_types.get(k, "unknown"),
            "namespace": ns,
            "slot": key_slot(k),
        })

    # Build hot_namespaces
    ns_ops = defaultdict(int)
    for k, ops in key_ops.items():
        ns = k.split(":")[0] if ":" in k else k
        ns_ops[ns] += ops

    sorted_ns = sorted(ns_ops.items(), key=lambda x: x[1], reverse=True)[:top_n]
    hot_namespaces = [{"namespace": ns, "ops": ops} for ns, ops in sorted_ns]

    return {
        "hot_keys": hot_keys,
        "hot_namespaces": hot_namespaces,
    }
