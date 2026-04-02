# rda — Redis Data Analyzer

Comprehensive Redis analysis toolkit. Captures live Redis data and produces structured JSON reports covering hot keys, command distribution, pipelines, transactions, slow commands, client connections, server health, and memory usage — with built-in alerts and recommendations.

## Install

```bash
pip install click redis
cd rda-POC
```

## Quick Start

```bash
# 1. Capture traffic (30 s of MONITOR output)
./rda.sh capture monitor -d 30 -o traffic.log

# 2. Analyze hot keys
./rda.sh analyze hotkeys traffic.log

# 3. Full report (pass any combination of capture files)
./rda.sh report traffic.log slowlog.log clients.log info.log keyspace.jsonl
```

Every command outputs JSON by default. Add `--format table` for human-readable tables.

## Capture Commands

All capture commands connect to Redis via `redis-cli` or the `redis` Python package.

| Command | Description | Requires `redis` pkg? |
|---------|-------------|:---------------------:|
| `capture monitor` | Stream MONITOR output to file | No |
| `capture slowlog` | Dump SLOWLOG GET entries to JSONL | Yes |
| `capture clients` | Dump CLIENT LIST output | No |
| `capture info` | Dump INFO ALL output | No |
| `capture keyspace` | SCAN + MEMORY USAGE + TYPE + TTL → JSONL | Yes |

### Common options

```
-h, --host        Redis host (default: 127.0.0.1)
-p, --port        Redis port (default: 6379)
-a, --password    Redis password
-o, --output      Output file path
```

### Examples

```bash
./rda.sh capture monitor -h redis.example.com -p 6380 -d 120 -o traffic.log
./rda.sh capture slowlog -n 1000 -o slowlog.log
./rda.sh capture clients -o clients.log
./rda.sh capture info -o info.log
./rda.sh capture keyspace --scan-count 500 -o keyspace.jsonl
```

## Analyze Commands

Each analyzer reads a capture file and outputs structured JSON.

### `analyze hotkeys <MONITOR_LOG>`

Hot keys and namespaces from MONITOR data.

```bash
./rda.sh analyze hotkeys traffic.log --top 50
```

**Output fields:** `hot_keys`, `hot_namespaces`

| Field | Description |
|-------|-------------|
| `key` | The Redis key |
| `total_ops` | Total operations (reads + writes) |
| `reads` / `writes` | Read and write counts |
| `rw_ratio` | reads ÷ writes (`null` if writes = 0) |
| `type` | Inferred data type (string, hash, list, set, zset, stream) |
| `namespace` | First segment before `:` |
| `slot` | Redis Cluster hash slot (CRC16) |

### `analyze commands <MONITOR_LOG>`

Command distribution and expensive command detection.

```bash
./rda.sh analyze commands traffic.log
```

**Output fields:** `total_commands`, `command_counts`, `command_by_type` (read/write/admin/pubsub), `expensive_commands`

### `analyze pipelines <MONITOR_LOG>`

Pipeline usage analysis via time-window grouping.

```bash
./rda.sh analyze pipelines traffic.log --epsilon 0.75
```

**Output fields:** `total_pipelines`, `pipelined_pct`, `single_command_count`, `top_clients_by_max_pipeline`, `pipeline_usage_analysis` (p50/p90/p99/max/avg)

### `analyze transactions <MONITOR_LOG>`

MULTI/EXEC/DISCARD transaction detection and pattern analysis.

```bash
./rda.sh analyze transactions traffic.log
```

**Output fields:** `total_transactions`, `discarded_transactions`, `commands_in_transactions`, `top_patterns_by_frequency`, `transaction_usage_analysis`

### `analyze slowlog <SLOWLOG_FILE>`

Slow command analysis from SLOWLOG capture.

```bash
./rda.sh analyze slowlog slowlog.log
```

**Output fields:** `total_slow_commands`, `slow_commands`, `slow_command_frequency`, `slow_key_correlation`

### `analyze clients <CLIENTS_FILE>`

Client connection analysis from CLIENT LIST capture.

```bash
./rda.sh analyze clients clients.log
```

**Output fields:** `client_counts`, `top_clients`, `idle_clients`, `resp_versions`, `clients_per_user`, `client_libraries`, `library_versions`

### `analyze health <INFO_FILE>`

Server health analysis from INFO ALL capture.

```bash
./rda.sh analyze health info.log
```

**Output fields:** `memory_health`, `performance_signals`, `replication_persistence`, `baseline_signals`

### `analyze memory <KEYSPACE_FILE>`

Memory analysis from keyspace dump.

```bash
./rda.sh analyze memory keyspace.jsonl --top 50
```

**Output fields:** `large_keys`, `size_distribution`, `memory_by_type`, `top_namespaces`, `ttl_distribution`, `no_ttl_keys`, `stale_keys`, `cleanup_candidates`

## Full Report

```bash
./rda.sh report traffic.log slowlog.log clients.log info.log keyspace.jsonl
```

Runs all applicable analyzers, aggregates alerts, and produces recommendations. File types are auto-detected. You can pass any subset of files.

**Additional output fields:** `alerts`, `recommendations` (includes `health_score`, `health_grade`, `health_summary`, `priority_actions`)

## Alerts

Every `analyze` command automatically checks thresholds and appends an `alerts` array when issues are found.

| Rule | Severity | Default Threshold |
|------|----------|-------------------|
| `large_key` | critical / warning | > 1 GB / > 100 MB |
| `hot_key` | warning | > 5% of total operations |
| `excessive_pipeline` | warning | > 200 commands in a single pipeline |
| `empty_transactions` | warning | > 1% discarded |
| `large_transaction` | warning | > 50 commands |
| `expensive_command` | critical | KEYS usage detected |
| `slow_command_pattern` | warning | > 5 occurrences in SLOWLOG |
| `memory_pressure` | critical | > 90% memory used |
| `high_fragmentation` | warning | ratio > 1.5 |
| `low_hit_rate` | warning | < 50% keyspace hit rate |
| `replication_link_down` | critical | master_link_status ≠ up |

Override thresholds with `--thresholds thresholds.json` on any command.

## Recommendations

The `report` command generates prioritized recommendations:

```json
{
  "recommendations": {
    "health_score": 72,
    "health_grade": "good",
    "health_summary": "Overall health is good (score: 72/100). 2 warning(s) should be reviewed.",
    "priority_actions": [
      {
        "priority": 1,
        "rule": "hot_key",
        "severity": "warning",
        "recommendation": "Add read replicas or client-side caching for hot keys..."
      }
    ]
  }
}
```

## File Structure

```
rda/
├── cli.py                  # CLI entry point
├── crc16.py                # CRC16 for cluster slot calculation
├── formatter.py            # JSON and table output formatting
├── alerts.py               # Threshold-based alert engine
├── recommendations.py      # Priority actions and health scoring
├── parsers/
│   ├── monitor.py          # MONITOR output parser
│   ├── slowlog.py          # SLOWLOG JSONL parser
│   ├── clients.py          # CLIENT LIST parser
│   ├── info.py             # INFO ALL parser
│   └── keyspace.py         # Keyspace JSONL parser
└── analyzers/
    ├── hotkeys.py           # Hot key / namespace analysis
    ├── commands.py          # Command distribution
    ├── pipelines.py         # Pipeline detection
    ├── transactions.py      # Transaction analysis
    ├── slowlog.py           # Slow command analysis
    ├── clients.py           # Client connection analysis
    ├── health.py            # Server health from INFO
    └── memory.py            # Memory / keyspace analysis
```

## Global Options

```
--format json|table    Output format (default: json)
--thresholds FILE      Custom alert thresholds JSON
--top N                Number of top items (where applicable, default: 20)
--help                 Show help for any command
```
