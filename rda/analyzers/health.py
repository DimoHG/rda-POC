"""Analyze server health from INFO ALL data."""

from typing import Dict


def _float(val, default=0.0):
    try:
        return float(val)
    except (ValueError, TypeError):
        return default


def _int(val, default=0):
    try:
        return int(val)
    except (ValueError, TypeError):
        return default


def analyze_health(info: Dict[str, Dict[str, str]]) -> dict:
    memory = info.get("memory", {})
    stats = info.get("stats", {})
    server = info.get("server", {})
    replication = info.get("replication", {})
    persistence = info.get("persistence", {})
    clients_sec = info.get("clients", {})

    used_memory = _int(memory.get("used_memory", 0))
    max_memory = _int(memory.get("maxmemory", 0))
    frag_ratio = _float(memory.get("mem_fragmentation_ratio", 1.0))
    used_pct = (
        round(used_memory / max_memory * 100, 2) if max_memory else 0.0
    )

    memory_health = {
        "used_memory": used_memory,
        "used_memory_human": memory.get("used_memory_human", ""),
        "maxmemory": max_memory,
        "maxmemory_human": memory.get("maxmemory_human", ""),
        "used_memory_pct": used_pct,
        "mem_fragmentation_ratio": frag_ratio,
        "evicted_keys": _int(stats.get("evicted_keys", 0)),
        "maxmemory_policy": memory.get("maxmemory_policy", "noeviction"),
    }

    hits = _int(stats.get("keyspace_hits", 0))
    misses = _int(stats.get("keyspace_misses", 0))
    total_lookups = hits + misses
    hit_rate = (
        round(hits / total_lookups * 100, 2) if total_lookups else 0.0
    )

    performance_signals = {
        "ops_per_sec": _int(stats.get("instantaneous_ops_per_sec", 0)),
        "keyspace_hit_rate": hit_rate,
        "keyspace_hits": hits,
        "keyspace_misses": misses,
        "connected_clients": _int(
            clients_sec.get("connected_clients",
                            server.get("connected_clients", 0))
        ),
        "blocked_clients": _int(
            clients_sec.get("blocked_clients",
                            server.get("blocked_clients", 0))
        ),
        "total_connections_received": _int(
            stats.get("total_connections_received", 0)
        ),
        "total_commands_processed": _int(
            stats.get("total_commands_processed", 0)
        ),
        "expired_keys": _int(stats.get("expired_keys", 0)),
    }

    role = replication.get("role", "master")
    repl = {"role": role, "connected_slaves": _int(
        replication.get("connected_slaves", 0)
    )}
    if role == "slave":
        repl.update({
            "master_link_status": replication.get("master_link_status", ""),
            "master_sync_in_progress": _int(
                replication.get("master_sync_in_progress", 0)
            ),
            "repl_backlog_size": _int(
                replication.get("repl_backlog_size", 0)
            ),
        })

    persist = {
        "rdb_last_bgsave_status": persistence.get(
            "rdb_last_bgsave_status",
            server.get("rdb_last_bgsave_status", "ok"),
        ),
        "aof_enabled": _int(
            persistence.get("aof_enabled", server.get("aof_enabled", 0))
        ),
        "aof_last_bgrewrite_status": persistence.get(
            "aof_last_bgrewrite_status",
            server.get("aof_last_bgrewrite_status", "ok"),
        ),
        "rdb_last_save_time": _int(
            persistence.get("rdb_last_save_time",
                            server.get("rdb_last_save_time", 0))
        ),
    }

    baseline = {
        "redis_version": server.get("redis_version", ""),
        "uptime_in_seconds": _int(server.get("uptime_in_seconds", 0)),
        "uptime_in_days": _int(server.get("uptime_in_days", 0)),
        "hz": _int(server.get("hz", 10)),
    }

    return {
        "memory_health": memory_health,
        "performance_signals": performance_signals,
        "replication_persistence": {**repl, **persist},
        "baseline_signals": baseline,
    }
