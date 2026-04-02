"""Format analysis results as JSON or human-readable table."""

import json
import math


def format_json(data: dict) -> str:
    def _sanitize(obj):
        if isinstance(obj, float) and (math.isinf(obj) or math.isnan(obj)):
            return None
        if isinstance(obj, dict):
            return {k: _sanitize(v) for k, v in obj.items()}
        if isinstance(obj, list):
            return [_sanitize(v) for v in obj]
        return obj

    return json.dumps(_sanitize(data), indent=2)


def _val(v):
    if v is None:
        return ""
    if isinstance(v, float) and math.isinf(v):
        return "∞"
    if isinstance(v, float):
        return f"{v:.1f}"
    if isinstance(v, list):
        return ", ".join(str(x) for x in v[:5])
    return str(v)


def _table(title, items, columns):
    if not items:
        return []
    lines = [title, "-" * 80]
    widths = {
        c: max(
            len(c),
            max((len(_val(item.get(c, ""))) for item in items), default=0),
        )
        for c in columns
    }
    lines.append("  ".join(f"{c:<{widths[c]}}" for c in columns))
    lines.append("-" * 80)
    for item in items:
        lines.append(
            "  ".join(
                f"{_val(item.get(c, '')):<{widths[c]}}" for c in columns
            )
        )
    lines.append("")
    return lines


def _kv(title, d):
    lines = [title, "-" * 40]
    for k, v in d.items():
        lines.append(f"  {k}: {_val(v)}")
    lines.append("")
    return lines


def format_table(data: dict) -> str:
    lines = []

    # hot keys
    if "hot_keys" in data:
        lines += _table(
            "HOT KEYS", data["hot_keys"],
            ["key", "total_ops", "reads", "writes", "rw_ratio",
             "type", "namespace", "slot"],
        )

    if "hot_namespaces" in data:
        lines += _table(
            "HOT NAMESPACES", data["hot_namespaces"],
            ["namespace", "ops"],
        )

    # commands
    if "command_counts" in data and isinstance(data["command_counts"], list):
        lines += _table(
            "COMMAND COUNTS", data["command_counts"][:30],
            ["command", "count"],
        )

    if "command_by_type" in data:
        lines += _kv("COMMAND TYPES", data["command_by_type"])

    if data.get("expensive_commands"):
        lines += _table(
            "EXPENSIVE COMMANDS", data["expensive_commands"][:20],
            ["command", "client", "reason"],
        )

    # pipelines
    if "total_pipelines" in data:
        lines += _kv("PIPELINE SUMMARY", {
            "total_pipelines": data.get("total_pipelines"),
            "total_commands": data.get("total_commands"),
            "pipelined_pct": data.get("pipelined_pct"),
            "single_command_count": data.get("single_command_count"),
        })

    if "pipeline_usage_analysis" in data:
        lines += _kv(
            "PIPELINE SIZE DISTRIBUTION",
            data["pipeline_usage_analysis"],
        )

    if data.get("top_clients_by_max_pipeline"):
        lines += _table(
            "TOP PIPELINE CLIENTS",
            data["top_clients_by_max_pipeline"],
            ["client", "max_pipeline_size"],
        )

    # transactions
    if "total_transactions" in data:
        lines += _kv("TRANSACTION SUMMARY", {
            "total_transactions": data.get("total_transactions"),
            "discarded_transactions": data.get("discarded_transactions"),
            "commands_in_transactions": data.get("commands_in_transactions"),
        })

    if data.get("top_patterns_by_frequency"):
        lines.append("TOP TRANSACTION PATTERNS")
        lines.append("-" * 80)
        for p in data["top_patterns_by_frequency"][:10]:
            cmds = " → ".join(p["pattern"][:10])
            lines.append(f"  [{p['count']}x, {p['size']} cmds] {cmds}")
        lines.append("")

    # slowlog
    if data.get("slow_commands"):
        lines += _table(
            "SLOW COMMANDS", data["slow_commands"][:20],
            ["command", "duration_ms", "client"],
        )

    if data.get("slow_command_frequency"):
        lines += _table(
            "SLOW COMMAND FREQUENCY", data["slow_command_frequency"],
            ["command", "count", "avg_us", "max_us"],
        )

    # clients
    if "client_counts" in data:
        lines += _kv("CLIENT COUNTS", data["client_counts"])

    if data.get("top_clients"):
        lines += _table(
            "TOP CLIENTS (by memory)", data["top_clients"][:20],
            ["addr", "name", "cmd", "idle", "tot_mem"],
        )

    if data.get("idle_clients"):
        lines += _table(
            "IDLE CLIENTS (>5 min)", data["idle_clients"][:20],
            ["addr", "idle_seconds", "cmd", "tot_mem"],
        )

    if data.get("client_libraries"):
        lines += _table(
            "CLIENT LIBRARIES", data["client_libraries"],
            ["library", "count"],
        )

    # health
    if "memory_health" in data:
        lines += _kv("MEMORY HEALTH", data["memory_health"])

    if "performance_signals" in data:
        lines += _kv("PERFORMANCE", data["performance_signals"])

    if "replication_persistence" in data:
        lines += _kv(
            "REPLICATION & PERSISTENCE", data["replication_persistence"]
        )

    if "baseline_signals" in data:
        lines += _kv("BASELINE", data["baseline_signals"])

    # memory analysis
    if "large_keys" in data and "size_distribution" in data:
        lines += _table(
            "LARGE KEYS", data["large_keys"],
            ["key", "type", "size_human", "ttl"],
        )
        lines += _table(
            "SIZE DISTRIBUTION", data["size_distribution"],
            ["bucket", "count"],
        )

    if data.get("memory_by_type"):
        lines += _table(
            "MEMORY BY TYPE", data["memory_by_type"],
            ["type", "count", "total_size_human"],
        )

    if data.get("top_namespaces") and "size_distribution" in data:
        lines += _table(
            "TOP NAMESPACES (by memory)", data["top_namespaces"],
            ["namespace", "count", "total_size_human"],
        )

    if data.get("no_ttl_keys"):
        lines += _table(
            "LARGEST KEYS WITHOUT TTL", data["no_ttl_keys"][:10],
            ["key", "type", "size_human"],
        )

    # alerts
    if data.get("alerts"):
        lines.append("ALERTS")
        lines.append("-" * 80)
        for a in data["alerts"]:
            sev = a["severity"].upper()
            lines.append(f"  [{sev}] {a['rule']}: {a['message']}")
        lines.append("")

    # recommendations
    rec = data.get("recommendations")
    if rec:
        score = rec.get("health_score", "?")
        grade = rec.get("health_grade", "?")
        lines.append(f"HEALTH SCORE: {score}/100 ({grade})")
        lines.append("-" * 80)
        lines.append(rec.get("health_summary", ""))
        lines.append("")
        for action in rec.get("priority_actions", []):
            lines.append(
                f"  #{action['priority']} [{action['severity'].upper()}] "
                f"{action['recommendation']}"
            )
        lines.append("")

    return "\n".join(lines)


def output(data: dict, fmt=None):
    """Print results. Defaults to JSON."""
    if fmt is None:
        fmt = "json"
    if fmt == "json":
        print(format_json(data))
    else:
        print(format_table(data))
