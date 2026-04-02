"""CLI entry point for rda."""

import signal
import subprocess
import sys
import time

import click

from .analyzer import analyze_hotkeys
from .formatter import output
from .parser import parse_file


@click.group()
def cli():
    """rda — Redis Data Analyzer"""
    pass


@cli.group()
def capture():
    """Capture Redis data for analysis."""
    pass


@capture.command("monitor")
@click.option("-h", "--host", default="127.0.0.1", help="Redis host")
@click.option("-p", "--port", default=6379, type=int, help="Redis port")
@click.option("-a", "--password", default=None, help="Redis password")
@click.option("-d", "--duration", default=60, type=int, help="Capture duration in seconds")
@click.option("-o", "--output", "output_file", default="monitor.log", help="Output file path")
def capture_monitor(host, port, password, duration, output_file):
    """Capture redis-cli MONITOR output to a file."""
    cmd = ["redis-cli", "-h", host, "-p", str(port)]
    if password:
        cmd.extend(["-a", password])
    cmd.append("MONITOR")

    click.echo(f"Capturing MONITOR output for {duration}s → {output_file}", err=True)

    try:
        with open(output_file, "w") as f:
            proc = subprocess.Popen(cmd, stdout=f, stderr=subprocess.PIPE)
            time.sleep(duration)
            proc.send_signal(signal.SIGINT)
            proc.wait(timeout=5)
    except FileNotFoundError:
        click.echo("Error: redis-cli not found. Is Redis installed?", err=True)
        sys.exit(1)
    except KeyboardInterrupt:
        proc.send_signal(signal.SIGINT)
        proc.wait(timeout=5)

    # Count lines
    with open(output_file) as f:
        count = sum(1 for _ in f)
    click.echo(f"Done. {count} lines captured.", err=True)


@cli.group()
def analyze():
    """Analyze captured Redis data."""
    pass


@analyze.command("hotkeys")
@click.argument("file", type=click.Path(exists=True))
@click.option("--top", "top_n", default=20, type=int, help="Number of top keys to show")
@click.option("--format", "fmt", type=click.Choice(["json", "table"]), default=None,
              help="Output format (auto-detects: table for TTY, json for pipes)")
def analyze_hotkeys_cmd(file, top_n, fmt):
    """Analyze a MONITOR log for hot keys and namespaces."""
    records = parse_file(file)
    result = analyze_hotkeys(records, top_n=top_n)

    if not result["hot_keys"]:
        click.echo("No key operations found in the log.", err=True)
        sys.exit(0)

    output(result, fmt=fmt)


def main():
    cli()


if __name__ == "__main__":
    main()
