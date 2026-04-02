"""Threshold-based alert engine."""

import json
from dataclasses import dataclass
from typing import Any, Dict, List, Optional


@dataclass
class Alert:
    rule: str
    severity: str
    message: str
    value: Any = None
    threshold: Any = None


DEFAULT_THRESHOLDS = {
    "large_key_critical_bytes": 1024 * 1024 * 1024,      # 1 GB
    "large_key_warning_bytes": 100 * 1024 * 1024,         # 100 MB
    "hot_key_pct": 5.0,
    "excessive_pipeline_cmds": 200,
    "empty_transaction_pct": 1.0,
    "large_transaction_cmds": 50,
    "expensive_command_names": ["KEYS"],
    "slow_command_repeat_threshold": 5,
    "memory_pressure_pct": 90.0,
    "high_fragmentation_ratio": 1.5,
    "low_hit_rate_pct": 50.0,
    "replication_lag_bytes": 1024 * 1024,
}


def load_thresholds(path: Optional[str] = None) -> dict:
    if path is None:
        return dict(DEFAULT_THRESHOLDS)
    with open(path) as f:
        custom = json.load(f)
    merged = dict(DEFAULT_THRESHOLDS)
    merged.update(custom)
    return merged


def check_alerts(
    analysis: dict, thresholds: Optional[dict] = None
) -> List[dict]:
    """Run threshold checks against analysis results."""
    t = thresholds or DEFAULT_THRESHOLDS
    alerts: List[Alert] = []

    # --- memory / large keys ---
    for key_info in analysis.get("large_keys", []):
        size = key_info.get("size", 0)
        name = key_info.get("key", "?")
        h = key_info.get("size_human", str(size))
        if size >= t["large_key_critical_bytes"]:
            alerts.append(Alert(
                "large_key", "critical",
                f"Key '{name}' is {h} (>1 GB)",
                size, t["large_key_critical_bytes"],
            ))
        elif size >= t["large_key_warning_bytes"]:
            alerts.append(Alert(
                "large_key", "warning",
                f"Key '{name}' is {h} (>100 MB)",
                size, t["large_key_warning_bytes"],
            ))

    # --- hot keys ---
    hot_keys = analysis.get("hot_keys", [])
    if hot_keys:
        total_ops = sum(k.get("total_ops", 0) for k in hot_keys)
        for k in hot_keys:
            ops = k.get("total_ops", 0)
            pct = (ops / total_ops * 100) if total_ops else 0
            if pct > t["hot_key_pct"]:
                alerts.append(Alert(
                    "hot_key", "warning",
                    f"Key '{k['key']}' handles {pct:.1f}% of operations",
                    pct, t["hot_key_pct"],
                ))

    # --- pipelines ---
    pu = analysis.get("pipeline_usage_analysis", {})
    max_pipe = pu.get("max_size", 0)
    if max_pipe > t["excessive_pipeline_cmds"]:
        alerts.append(Alert(
            "excessive_pipeline", "warning",
            f"Pipeline with {max_pipe} commands (>{t['excessive_pipeline_cmds']})",
            max_pipe, t["excessive_pipeline_cmds"],
        ))

    # --- transactions ---
    total_txns = analysis.get("total_transactions", 0)
    discarded = analysis.get("discarded_transactions", 0)
    if total_txns + discarded > 0:
        d_pct = discarded / (total_txns + discarded) * 100
        if d_pct > t["empty_transaction_pct"]:
            alerts.append(Alert(
                "empty_transactions", "warning",
                f"{d_pct:.1f}% transactions discarded (>{t['empty_transaction_pct']}%)",
                d_pct, t["empty_transaction_pct"],
            ))

    tu = analysis.get("transaction_usage_analysis", {})
    max_txn = tu.get("max_size", 0)
    if max_txn > t["large_transaction_cmds"]:
        alerts.append(Alert(
            "large_transaction", "warning",
            f"Transaction with {max_txn} commands (>{t['large_transaction_cmds']})",
            max_txn, t["large_transaction_cmds"],
        ))

    # --- expensive commands ---
    for exp in analysis.get("expensive_commands", []):
        if exp.get("command") in t["expensive_command_names"]:
            alerts.append(Alert(
                "expensive_command", "critical",
                f"Expensive command {exp['command']} from {exp.get('client', '?')}",
                exp["command"],
            ))

    # --- slowlog patterns ---
    for freq in analysis.get("slow_command_frequency", []):
        if freq.get("count", 0) > t["slow_command_repeat_threshold"]:
            alerts.append(Alert(
                "slow_command_pattern", "warning",
                f"{freq['command']} appears {freq['count']}x in SLOWLOG",
                freq["count"], t["slow_command_repeat_threshold"],
            ))

    # --- server health ---
    mh = analysis.get("memory_health", {})
    used_pct = mh.get("used_memory_pct", 0)
    if used_pct > t["memory_pressure_pct"]:
        alerts.append(Alert(
            "memory_pressure", "critical",
            f"Memory at {used_pct:.1f}% (>{t['memory_pressure_pct']}%)",
            used_pct, t["memory_pressure_pct"],
        ))

    frag = mh.get("mem_fragmentation_ratio", 1.0)
    if frag > t["high_fragmentation_ratio"]:
        alerts.append(Alert(
            "high_fragmentation", "warning",
            f"Fragmentation ratio {frag:.2f} (>{t['high_fragmentation_ratio']})",
            frag, t["high_fragmentation_ratio"],
        ))

    perf = analysis.get("performance_signals", {})
    hit_rate = perf.get("keyspace_hit_rate", 100)
    lookups = perf.get("keyspace_hits", 0) + perf.get("keyspace_misses", 0)
    if hit_rate < t["low_hit_rate_pct"] and lookups > 0:
        alerts.append(Alert(
            "low_hit_rate", "warning",
            f"Hit rate {hit_rate:.1f}% (<{t['low_hit_rate_pct']}%)",
            hit_rate, t["low_hit_rate_pct"],
        ))

    repl = analysis.get("replication_persistence", {})
    if repl.get("master_link_status") and repl["master_link_status"] != "up":
        alerts.append(Alert(
            "replication_link_down", "critical",
            f"Replication link is {repl['master_link_status']}",
            repl["master_link_status"],
        ))

    return [
        {
            "rule": a.rule,
            "severity": a.severity,
            "message": a.message,
            "value": a.value,
            "threshold": a.threshold,
        }
        for a in alerts
    ]
