"""Generate recommendations from analysis results and alerts."""

from typing import List

RULE_WEIGHTS = {
    "memory_pressure": 10,
    "replication_link_down": 10,
    "large_key": 8,
    "expensive_command": 8,
    "hot_key": 6,
    "high_fragmentation": 6,
    "low_hit_rate": 5,
    "slow_command_pattern": 5,
    "excessive_pipeline": 4,
    "large_transaction": 4,
    "empty_transactions": 3,
}

SEVERITY_MULTIPLIER = {
    "critical": 3.0,
    "warning": 1.5,
    "info": 0.5,
}

RECOMMENDATION_TEXT = {
    "memory_pressure": (
        "Scale up memory or configure eviction policy (maxmemory-policy). "
        "Review large keys and TTL-less keys for cleanup."
    ),
    "high_fragmentation": (
        "Consider restarting Redis to reclaim fragmented memory, or use "
        "MEMORY PURGE (Redis 4+). Check for frequent delete/set cycles."
    ),
    "low_hit_rate": (
        "Review access patterns — many misses suggest stale cache references "
        "or keys expiring too quickly. Consider warming the cache."
    ),
    "large_key": (
        "Break large keys into smaller structures (e.g. split hash into "
        "multiple hashes). Large keys cause latency spikes on serialization."
    ),
    "hot_key": (
        "Add read replicas or client-side caching for hot keys. Consider "
        "Redis Cluster with hash tags to distribute load."
    ),
    "expensive_command": (
        "Replace KEYS with SCAN. Avoid full-collection reads (SMEMBERS, "
        "HGETALL) on large collections — use SSCAN/HSCAN instead."
    ),
    "slow_command_pattern": (
        "Review SLOWLOG commands for optimization. Add indexes, reduce "
        "dataset size, or split into smaller operations."
    ),
    "excessive_pipeline": (
        "Extremely large pipelines can block the server. Break into smaller "
        "batches (50-100 commands)."
    ),
    "large_transaction": (
        "Large transactions hold locks longer. Split into smaller "
        "transactions or use pipelines where atomicity isn't needed."
    ),
    "empty_transactions": (
        "Frequent DISCARD indicates application logic issues. Review "
        "transaction retry logic."
    ),
    "replication_link_down": (
        "Check network connectivity and replica configuration. Replication "
        "lag can cause data loss on failover."
    ),
}


def generate_recommendations(
    alerts: List[dict], analysis: dict
) -> dict:
    seen_rules: set = set()
    priority_actions = []
    for alert in sorted(
        alerts,
        key=lambda a: (
            -SEVERITY_MULTIPLIER.get(a["severity"], 1),
            -RULE_WEIGHTS.get(a["rule"], 1),
        ),
    ):
        if alert["rule"] not in seen_rules:
            seen_rules.add(alert["rule"])
            priority_actions.append({
                "priority": len(priority_actions) + 1,
                "rule": alert["rule"],
                "severity": alert["severity"],
                "message": alert["message"],
                "recommendation": RECOMMENDATION_TEXT.get(
                    alert["rule"],
                    "Review this alert and take appropriate action.",
                ),
            })

    deductions = 0.0
    for alert in alerts:
        w = RULE_WEIGHTS.get(alert["rule"], 2)
        m = SEVERITY_MULTIPLIER.get(alert["severity"], 1)
        deductions += w * m

    health_score = max(0, min(100, round(100 - deductions)))

    critical_count = sum(1 for a in alerts if a["severity"] == "critical")
    warning_count = sum(1 for a in alerts if a["severity"] == "warning")

    if health_score >= 90:
        grade = "excellent"
    elif health_score >= 70:
        grade = "good"
    elif health_score >= 50:
        grade = "fair"
    elif health_score >= 30:
        grade = "poor"
    else:
        grade = "critical"

    parts = [f"Overall health is {grade} (score: {health_score}/100)."]
    if critical_count:
        parts.append(
            f"{critical_count} critical issue(s) require immediate attention."
        )
    if warning_count:
        parts.append(f"{warning_count} warning(s) should be reviewed.")
    if priority_actions:
        parts.append(
            f"Top priority: {priority_actions[0]['recommendation']}"
        )
    if not alerts:
        parts.append("No issues detected.")

    return {
        "health_score": health_score,
        "health_grade": grade,
        "health_summary": " ".join(parts),
        "priority_actions": priority_actions,
        "alert_counts": {
            "critical": critical_count,
            "warning": warning_count,
            "total": len(alerts),
        },
    }
