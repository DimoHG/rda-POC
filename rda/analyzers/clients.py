"""Analyze client connections from CLIENT LIST data."""

from collections import defaultdict
from typing import Iterator

from ..parsers.clients import ClientEntry


def analyze_clients(entries: Iterator[ClientEntry]) -> dict:
    all_clients = list(entries)
    total = len(all_clients)

    normal = sum(1 for c in all_clients if "N" in c.flags)
    replicas = sum(1 for c in all_clients if "S" in c.flags)
    pubsub = sum(1 for c in all_clients if c.sub > 0 or c.psub > 0)

    client_counts = {
        "total": total,
        "normal": normal,
        "replicas": replicas,
        "pubsub_subscribers": pubsub,
    }

    sorted_by_mem = sorted(
        all_clients, key=lambda c: c.tot_mem, reverse=True
    )
    top_clients = [
        {
            "addr": c.addr,
            "name": c.name,
            "user": c.user,
            "cmd": c.cmd,
            "age": c.age,
            "idle": c.idle,
            "tot_mem": c.tot_mem,
            "db": c.db,
        }
        for c in sorted_by_mem[:20]
    ]

    idle_clients = [
        {
            "addr": c.addr,
            "name": c.name,
            "idle_seconds": c.idle,
            "cmd": c.cmd,
            "tot_mem": c.tot_mem,
        }
        for c in sorted(all_clients, key=lambda c: c.idle, reverse=True)
        if c.idle > 300
    ][:20]

    resp_counts: dict[str, int] = defaultdict(int)
    for c in all_clients:
        resp_counts[f"RESP{c.resp}"] += 1

    user_counts: dict[str, int] = defaultdict(int)
    for c in all_clients:
        user_counts[c.user] += 1

    lib_counts: dict[str, int] = defaultdict(int)
    lib_ver_counts: dict[str, dict[str, int]] = defaultdict(
        lambda: defaultdict(int)
    )
    for c in all_clients:
        if c.lib_name:
            lib_counts[c.lib_name] += 1
            if c.lib_ver:
                lib_ver_counts[c.lib_name][c.lib_ver] += 1

    client_libraries = [
        {"library": lib, "count": cnt}
        for lib, cnt in sorted(
            lib_counts.items(), key=lambda x: x[1], reverse=True
        )
    ]

    library_versions = {
        lib: dict(versions) for lib, versions in lib_ver_counts.items()
    }

    return {
        "client_counts": client_counts,
        "top_clients": top_clients,
        "idle_clients": idle_clients,
        "resp_versions": dict(resp_counts),
        "clients_per_user": dict(user_counts),
        "client_libraries": client_libraries,
        "library_versions": library_versions,
    }
