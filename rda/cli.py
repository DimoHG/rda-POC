"""CLI entry point for rda."""

import json
import signal
import subprocess
import sys
import time

import click

from .analyzers.hotkeys import analyze_hotkeys
from .analyzers.commands import analyze_commands
from .analyzers.pipelines import analyze_pipelines
from .analyzers.transactions import analyze_transactions
from .analyzers.slowlog import analyze_slowlog as _analyze_slowlog
from .analyzers.clients import analyze_clients as _analyze_clients
from .analyzers.health import analyze_health
from .analyzers.memory import analyze_memory
from .parsers.monitor import parse_file, parse_file_all
from .parsers import slowlog as slowlog_parser
from .parsers import clients as clients_parser
from .parsers import info as info_parser
from .parsers import keyspace as keyspace_parser
from .alerts import check_alerts, load_thresholds
from .recommendations import generate_recommendations
from .formatter import output


def _redis_cmd(host, port, password):
    cmd = ["redis-cli", "-h", host, "-p", str(port)]
    if password:
        cmd.extend(["-a", password, "--no-auth-warning"])
    return cmd


def _with_alerts(result, thresholds_file):
    thresholds = load_thresholds(thresholds_file)
    alerts = check_alerts(result, thresholds)
    if alerts:
        result["alerts"] = alerts
    return result


# ── top-level ────────────────────────────────────────────────────────────

@click.group()
def cli():
    """rda — Redis Data Analyzer"""


# ── capture ──────────────────────────────────────────────────────────────

@cli.group()
def capture():
    """Capture Redis data for analysis."""


@capture.command("monitor")
@click.option("-h", "--host", default="127.0.0.1", help="Redis host")
@click.option("-p", "--port", default=6379, type=int, help="Redis port")
@click.option("-a", "--password", default=None, help="Redis password")
@click.option("-d", "--duration", default=60, type=int, help="Seconds")
@click.option("-o", "--output", "output_file", default="monitor.log")
def capture_monitor(host, port, password, duration, output_file):
    """Capture redis-cli MONITOR output to a file."""
    cmd = _redis_cmd(host, port, password) + ["MONITOR"]
    click.echo(f"Capturing MONITOR for {duration}s → {output_file}", err=True)
    proc = None
    try:
        with open(output_file, "w") as f:
            proc = subprocess.Popen(cmd, stdout=f, stderr=subprocess.PIPE)
            time.sleep(duration)
            proc.send_signal(signal.SIGINT)
            proc.wait(timeout=5)
    except FileNotFoundError:
        click.echo("Error: redis-cli not found.", err=True)
        sys.exit(1)
    except KeyboardInterrupt:
        if proc:
            proc.send_signal(signal.SIGINT)
            proc.wait(timeout=5)
    with open(output_file) as f:
        count = sum(1 for _ in f)
    click.echo(f"Done. {count} lines captured.", err=True)


@capture.command("slowlog")
@click.option("-h", "--host", default="127.0.0.1")
@click.option("-p", "--port", default=6379, type=int)
@click.option("-a", "--password", default=None)
@click.option("-n", "--count", "entry_count", default=500, type=int,
              help="Number of slowlog entries")
@click.option("-o", "--output", "output_file", default="slowlog.log")
def capture_slowlog(host, port, password, entry_count, output_file):
    """Capture SLOWLOG GET output to a JSONL file."""
    try:
        import redis as r
    except ImportError:
        click.echo(
            "Error: 'redis' package required. pip install redis", err=True
        )
        sys.exit(1)

    conn = r.Redis(
        host=host, port=port, password=password, decode_responses=False
    )
    entries = conn.slowlog_get(entry_count)
    written = 0
    with open(output_file, "w") as f:
        for e in entries:
            cmd_raw = e.get("command", b"")
            if isinstance(cmd_raw, bytes):
                cmd_parts = cmd_raw.decode(errors="replace").split()
            elif isinstance(cmd_raw, (list, tuple)):
                cmd_parts = [
                    c.decode(errors="replace") if isinstance(c, bytes)
                    else str(c)
                    for c in cmd_raw
                ]
            else:
                cmd_parts = str(cmd_raw).split()

            f.write(json.dumps({
                "id": e.get("id", 0),
                "timestamp": e.get("start_time", 0),
                "duration_us": e.get("duration", 0),
                "command": cmd_parts,
                "client": (
                    e.get("client_address", b"").decode(errors="replace")
                    if isinstance(e.get("client_address"), bytes)
                    else str(e.get("client_address", ""))
                ),
                "client_name": (
                    e.get("client_name", b"").decode(errors="replace")
                    if isinstance(e.get("client_name"), bytes)
                    else str(e.get("client_name", ""))
                ),
            }) + "\n")
            written += 1
    click.echo(f"Done. {written} slowlog entries → {output_file}", err=True)


@capture.command("clients")
@click.option("-h", "--host", default="127.0.0.1")
@click.option("-p", "--port", default=6379, type=int)
@click.option("-a", "--password", default=None)
@click.option("-o", "--output", "output_file", default="clients.log")
def capture_clients(host, port, password, output_file):
    """Capture CLIENT LIST output."""
    cmd = _redis_cmd(host, port, password) + ["CLIENT", "LIST"]
    try:
        result = subprocess.run(
            cmd, capture_output=True, text=True, timeout=10
        )
        with open(output_file, "w") as f:
            f.write(result.stdout)
        lines = (
            result.stdout.strip().count("\n") + 1
            if result.stdout.strip() else 0
        )
        click.echo(f"Done. {lines} clients → {output_file}", err=True)
    except FileNotFoundError:
        click.echo("Error: redis-cli not found.", err=True)
        sys.exit(1)


@capture.command("info")
@click.option("-h", "--host", default="127.0.0.1")
@click.option("-p", "--port", default=6379, type=int)
@click.option("-a", "--password", default=None)
@click.option("-o", "--output", "output_file", default="info.log")
def capture_info(host, port, password, output_file):
    """Capture INFO ALL output."""
    cmd = _redis_cmd(host, port, password) + ["INFO", "ALL"]
    try:
        result = subprocess.run(
            cmd, capture_output=True, text=True, timeout=10
        )
        with open(output_file, "w") as f:
            f.write(result.stdout)
        click.echo(f"Done. INFO ALL → {output_file}", err=True)
    except FileNotFoundError:
        click.echo("Error: redis-cli not found.", err=True)
        sys.exit(1)


@capture.command("keyspace")
@click.option("-h", "--host", default="127.0.0.1")
@click.option("-p", "--port", default=6379, type=int)
@click.option("-a", "--password", default=None)
@click.option("--scan-count", default=100, type=int, help="SCAN batch size")
@click.option("-o", "--output", "output_file", default="keyspace.jsonl")
def capture_keyspace(host, port, password, scan_count, output_file):
    """Capture keyspace dump (SCAN + MEMORY USAGE + TYPE + TTL) → JSONL."""
    try:
        import redis as r
    except ImportError:
        click.echo(
            "Error: 'redis' package required. pip install redis", err=True
        )
        sys.exit(1)

    conn = r.Redis(
        host=host, port=port, password=password, decode_responses=True
    )
    cursor, total = 0, 0
    click.echo(f"Scanning keyspace → {output_file}", err=True)
    with open(output_file, "w") as f:
        while True:
            cursor, keys = conn.scan(cursor=cursor, count=scan_count)
            for key in keys:
                try:
                    pipe = conn.pipeline(transaction=False)
                    pipe.type(key)
                    pipe.memory_usage(key)
                    pipe.ttl(key)
                    results = pipe.execute()
                    key_type, size, ttl = results[0], results[1] or 0, results[2]
                except Exception:
                    continue

                freq = None
                try:
                    freq = conn.object("freq", key)
                except Exception:
                    pass

                f.write(json.dumps({
                    "key": key, "type": key_type,
                    "size": size, "ttl": ttl, "freq": freq,
                }) + "\n")
                total += 1
            if cursor == 0:
                break
    click.echo(f"Done. {total} keys → {output_file}", err=True)


# ── analyze ──────────────────────────────────────────────────────────────

@cli.group()
def analyze():
    """Analyze captured Redis data."""


@analyze.command("hotkeys")
@click.argument("file", type=click.Path(exists=True))
@click.option("--top", "top_n", default=20, type=int)
@click.option("--format", "fmt", type=click.Choice(["json", "table"]),
              default=None)
@click.option("--thresholds", default=None, type=click.Path(exists=True))
def analyze_hotkeys_cmd(file, top_n, fmt, thresholds):
    """Analyze a MONITOR log for hot keys and namespaces."""
    result = analyze_hotkeys(parse_file(file), top_n=top_n)
    if not result["hot_keys"]:
        click.echo("No key operations found.", err=True)
        sys.exit(0)
    output(_with_alerts(result, thresholds), fmt=fmt)


@analyze.command("commands")
@click.argument("file", type=click.Path(exists=True))
@click.option("--format", "fmt", type=click.Choice(["json", "table"]),
              default=None)
@click.option("--thresholds", default=None, type=click.Path(exists=True))
def analyze_commands_cmd(file, fmt, thresholds):
    """Analyze command distribution from a MONITOR log."""
    result = analyze_commands(parse_file_all(file))
    output(_with_alerts(result, thresholds), fmt=fmt)


@analyze.command("pipelines")
@click.argument("file", type=click.Path(exists=True))
@click.option("--epsilon", default=0.75, type=float,
              help="Max ms gap between pipelined commands")
@click.option("--format", "fmt", type=click.Choice(["json", "table"]),
              default=None)
@click.option("--thresholds", default=None, type=click.Path(exists=True))
def analyze_pipelines_cmd(file, epsilon, fmt, thresholds):
    """Analyze pipeline usage from a MONITOR log."""
    result = analyze_pipelines(parse_file(file), epsilon_ms=epsilon)
    output(_with_alerts(result, thresholds), fmt=fmt)


@analyze.command("transactions")
@click.argument("file", type=click.Path(exists=True))
@click.option("--format", "fmt", type=click.Choice(["json", "table"]),
              default=None)
@click.option("--thresholds", default=None, type=click.Path(exists=True))
def analyze_transactions_cmd(file, fmt, thresholds):
    """Analyze transaction usage from a MONITOR log."""
    result = analyze_transactions(parse_file_all(file))
    output(_with_alerts(result, thresholds), fmt=fmt)


@analyze.command("slowlog")
@click.argument("file", type=click.Path(exists=True))
@click.option("--format", "fmt", type=click.Choice(["json", "table"]),
              default=None)
@click.option("--thresholds", default=None, type=click.Path(exists=True))
def analyze_slowlog_cmd(file, fmt, thresholds):
    """Analyze slow commands from a SLOWLOG capture."""
    result = _analyze_slowlog(slowlog_parser.parse_file(file))
    output(_with_alerts(result, thresholds), fmt=fmt)


@analyze.command("clients")
@click.argument("file", type=click.Path(exists=True))
@click.option("--format", "fmt", type=click.Choice(["json", "table"]),
              default=None)
def analyze_clients_cmd(file, fmt):
    """Analyze client connections from a CLIENT LIST capture."""
    output(_analyze_clients(clients_parser.parse_file(file)), fmt=fmt)


@analyze.command("health")
@click.argument("file", type=click.Path(exists=True))
@click.option("--format", "fmt", type=click.Choice(["json", "table"]),
              default=None)
@click.option("--thresholds", default=None, type=click.Path(exists=True))
def analyze_health_cmd(file, fmt, thresholds):
    """Analyze server health from an INFO ALL capture."""
    result = analyze_health(info_parser.parse_file(file))
    output(_with_alerts(result, thresholds), fmt=fmt)


@analyze.command("memory")
@click.argument("file", type=click.Path(exists=True))
@click.option("--top", "top_n", default=20, type=int)
@click.option("--format", "fmt", type=click.Choice(["json", "table"]),
              default=None)
@click.option("--thresholds", default=None, type=click.Path(exists=True))
def analyze_memory_cmd(file, top_n, fmt, thresholds):
    """Analyze memory usage from a keyspace dump."""
    result = analyze_memory(keyspace_parser.parse_file(file), top_n=top_n)
    output(_with_alerts(result, thresholds), fmt=fmt)


# ── report ───────────────────────────────────────────────────────────────

@cli.command("report")
@click.argument("files", nargs=-1, type=click.Path(exists=True))
@click.option("--format", "fmt", type=click.Choice(["json", "table"]),
              default=None)
@click.option("--thresholds", default=None, type=click.Path(exists=True))
def report_cmd(files, fmt, thresholds):
    """Generate a full report from multiple capture files.

    Pass any combination of MONITOR, slowlog, clients, info, and keyspace
    files.  File type is auto-detected from content.
    """
    combined: dict = {}
    t = load_thresholds(thresholds)

    for f in files:
        kind = _detect_file_type(f)
        if kind == "monitor":
            all_recs = list(parse_file_all(f))
            keyed = [r for r in all_recs if r.key]
            combined.update(analyze_hotkeys(iter(keyed)))
            combined.update(analyze_commands(iter(all_recs)))
            combined.update(analyze_pipelines(iter(keyed)))
            combined.update(analyze_transactions(iter(all_recs)))
        elif kind == "slowlog":
            combined.update(
                _analyze_slowlog(slowlog_parser.parse_file(f))
            )
        elif kind == "clients":
            combined.update(
                _analyze_clients(clients_parser.parse_file(f))
            )
        elif kind == "info":
            combined.update(
                analyze_health(info_parser.parse_file(f))
            )
        elif kind == "keyspace":
            combined.update(
                analyze_memory(keyspace_parser.parse_file(f))
            )
        else:
            click.echo(f"Warning: unknown file type for {f}", err=True)

    alerts = check_alerts(combined, t)
    if alerts:
        combined["alerts"] = alerts
    combined["recommendations"] = generate_recommendations(alerts, combined)

    output(combined, fmt=fmt)


def _detect_file_type(path: str) -> str:
    """Auto-detect capture file type by examining the first line."""
    with open(path) as f:
        first = f.readline().strip()

    if not first:
        return "unknown"

    # MONITOR: timestamp [db client] "CMD" ...
    if first[0].isdigit() and "[" in first and "]" in first:
        return "monitor"

    if first.startswith("{"):
        try:
            d = json.loads(first)
            if "key" in d and "type" in d:
                return "keyspace"
            if "duration_us" in d:
                return "slowlog"
        except json.JSONDecodeError:
            pass

    if first.startswith("id="):
        return "clients"

    if first.startswith("#") or (":" in first and "=" not in first):
        return "info"

    return "unknown"


# ── entry point ──────────────────────────────────────────────────────────

def main():
    cli()


if __name__ == "__main__":
    main()
