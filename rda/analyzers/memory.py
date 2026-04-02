"""Analyze memory usage from keyspace dump."""

from collections import defaultdict
from typing import Iterator

from ..parsers.keyspace import KeyEntry

_1MB = 1024 * 1024
_100MB = 100 * _1MB
_1GB = 1024 * _1MB


def _human_size(nbytes: int) -> str:
    n = float(nbytes)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if abs(n) < 1024:
            return f"{n:.1f}{unit}"
        n /= 1024
    return f"{n:.1f}PB"


def analyze_memory(
    entries: Iterator[KeyEntry], top_n: int = 20
) -> dict:
    all_keys = list(entries)
    total_keys = len(all_keys)
    total_memory = sum(k.size for k in all_keys)

    sorted_by_size = sorted(all_keys, key=lambda k: k.size, reverse=True)
    large_keys = [
        {
            "key": k.key,
            "type": k.type,
            "size": k.size,
            "size_human": _human_size(k.size),
            "ttl": k.ttl,
        }
        for k in sorted_by_size[:top_n]
    ]

    buckets = {
        "<1KB": 0, "1KB-10KB": 0, "10KB-100KB": 0,
        "100KB-1MB": 0, "1MB-10MB": 0, "10MB-100MB": 0, ">100MB": 0,
    }
    for k in all_keys:
        if k.size < 1024:
            buckets["<1KB"] += 1
        elif k.size < 10240:
            buckets["1KB-10KB"] += 1
        elif k.size < 102400:
            buckets["10KB-100KB"] += 1
        elif k.size < _1MB:
            buckets["100KB-1MB"] += 1
        elif k.size < 10 * _1MB:
            buckets["1MB-10MB"] += 1
        elif k.size < _100MB:
            buckets["10MB-100MB"] += 1
        else:
            buckets[">100MB"] += 1

    size_distribution = [
        {"bucket": b, "count": c} for b, c in buckets.items()
    ]

    type_mem: dict[str, dict] = defaultdict(
        lambda: {"count": 0, "total_size": 0}
    )
    for k in all_keys:
        type_mem[k.type]["count"] += 1
        type_mem[k.type]["total_size"] += k.size

    memory_by_type = [
        {
            "type": t,
            "count": s["count"],
            "total_size": s["total_size"],
            "total_size_human": _human_size(s["total_size"]),
        }
        for t, s in sorted(
            type_mem.items(), key=lambda x: x[1]["total_size"], reverse=True
        )
    ]

    ns_mem: dict[str, dict] = defaultdict(
        lambda: {"count": 0, "total_size": 0}
    )
    for k in all_keys:
        ns = k.key.split(":")[0] if ":" in k.key else k.key
        ns_mem[ns]["count"] += 1
        ns_mem[ns]["total_size"] += k.size

    top_namespaces = [
        {
            "namespace": ns,
            "count": s["count"],
            "total_size": s["total_size"],
            "total_size_human": _human_size(s["total_size"]),
        }
        for ns, s in sorted(
            ns_mem.items(), key=lambda x: x[1]["total_size"], reverse=True
        )[:top_n]
    ]

    has_ttl = sum(1 for k in all_keys if k.ttl > 0)
    no_ttl = sum(1 for k in all_keys if k.ttl == -1)

    ttl_buckets = {
        "<1h": 0, "1h-24h": 0, "1d-7d": 0, "7d-30d": 0, ">30d": 0,
    }
    for k in all_keys:
        if k.ttl <= 0:
            continue
        if k.ttl < 3600:
            ttl_buckets["<1h"] += 1
        elif k.ttl < 86400:
            ttl_buckets["1h-24h"] += 1
        elif k.ttl < 604800:
            ttl_buckets["1d-7d"] += 1
        elif k.ttl < 2592000:
            ttl_buckets["7d-30d"] += 1
        else:
            ttl_buckets[">30d"] += 1

    ttl_distribution = [
        {"bucket": b, "count": c} for b, c in ttl_buckets.items()
    ]

    no_ttl_keys = [
        {
            "key": k.key,
            "type": k.type,
            "size": k.size,
            "size_human": _human_size(k.size),
        }
        for k in sorted(
            (k for k in all_keys if k.ttl == -1),
            key=lambda k: k.size,
            reverse=True,
        )[:top_n]
    ]

    keys_with_freq = [k for k in all_keys if k.freq is not None]
    stale_keys = [
        {
            "key": k.key,
            "type": k.type,
            "size": k.size,
            "size_human": _human_size(k.size),
            "freq": k.freq,
            "ttl": k.ttl,
        }
        for k in sorted(keys_with_freq, key=lambda k: (k.freq or 0))[:top_n]
    ] if keys_with_freq else []

    cleanup_candidates = [
        {
            "key": k.key,
            "type": k.type,
            "size": k.size,
            "size_human": _human_size(k.size),
            "freq": k.freq,
        }
        for k in sorted(
            (k for k in all_keys if k.ttl == -1 and k.size > 10240),
            key=lambda k: k.size,
            reverse=True,
        )[:top_n]
    ]

    return {
        "total_keys": total_keys,
        "total_memory": total_memory,
        "total_memory_human": _human_size(total_memory),
        "large_keys": large_keys,
        "size_distribution": size_distribution,
        "memory_by_type": memory_by_type,
        "top_namespaces": top_namespaces,
        "ttl_distribution": ttl_distribution,
        "no_ttl_keys": no_ttl_keys,
        "keys_with_ttl": has_ttl,
        "keys_without_ttl": no_ttl,
        "stale_keys": stale_keys,
        "cleanup_candidates": cleanup_candidates,
    }
