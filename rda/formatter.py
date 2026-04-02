"""Format analysis results as JSON or human-readable table."""

import json
import math
import sys


def format_json(data: dict) -> str:
    """Return pretty-printed JSON, converting inf to null."""

    def sanitize(obj):
        if isinstance(obj, float) and math.isinf(obj):
            return None
        if isinstance(obj, dict):
            return {k: sanitize(v) for k, v in obj.items()}
        if isinstance(obj, list):
            return [sanitize(v) for v in obj]
        return obj

    return json.dumps(sanitize(data), indent=2)


def format_table(data: dict) -> str:
    """Return a human-readable table."""
    lines = []

    # Hot keys table
    hot_keys = data.get("hot_keys", [])
    if hot_keys:
        lines.append("HOT KEYS")
        lines.append("-" * 100)
        header = f"{'#':>3}  {'KEY':<40} {'OPS':>8} {'READS':>8} {'WRITES':>8} {'R/W':>8} {'TYPE':<8} {'NS':<12} {'SLOT':>5}"
        lines.append(header)
        lines.append("-" * 100)
        for i, k in enumerate(hot_keys, 1):
            rw = "∞" if k["rw_ratio"] is None or (isinstance(k["rw_ratio"], float) and math.isinf(k["rw_ratio"])) else f"{k['rw_ratio']:.1f}"
            lines.append(
                f"{i:>3}  {k['key']:<40} {k['total_ops']:>8} {k['reads']:>8} {k['writes']:>8} {rw:>8} {k['type']:<8} {k['namespace']:<12} {k['slot']:>5}"
            )
        lines.append("")

    # Hot namespaces table
    hot_ns = data.get("hot_namespaces", [])
    if hot_ns:
        lines.append("HOT NAMESPACES")
        lines.append("-" * 40)
        header = f"{'#':>3}  {'NAMESPACE':<20} {'OPS':>10}"
        lines.append(header)
        lines.append("-" * 40)
        for i, ns in enumerate(hot_ns, 1):
            lines.append(f"{i:>3}  {ns['namespace']:<20} {ns['ops']:>10}")
        lines.append("")

    return "\n".join(lines)


def output(data: dict, fmt=None):
    """Print results. Auto-detects format if fmt is None."""
    if fmt is None:
        fmt = "json"

    if fmt == "json":
        print(format_json(data))
    else:
        print(format_table(data))
