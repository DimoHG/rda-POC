# rda — Redis Data Analyzer

Analyze hot keys and namespaces from `redis-cli MONITOR` output. JSON by default — built for both developers and agents.

## Install

```bash
pip3 install click
cd rda-POC
```

## Quick Start

```bash
# Capture 30 seconds of traffic
./rda.sh capture monitor -d 30 -o traffic.log

# Analyze hot keys (JSON output)
./rda.sh analyze hotkeys traffic.log

# Table output
./rda.sh analyze hotkeys traffic.log --format table
```

## Output Schema

```json
{
  "hot_keys": [
    {
      "key": "config:feature_flags",
      "total_ops": 145230,
      "reads": 145200,
      "writes": 30,
      "rw_ratio": 4840.0,
      "type": "hash",
      "namespace": "config",
      "slot": 12810
    }
  ],
  "hot_namespaces": [
    {"namespace": "session", "ops": 892000}
  ]
}
```

| Field | Description |
|-------|-------------|
| `key` | The Redis key |
| `total_ops` | Total operations (reads + writes) |
| `reads` | Read operations count |
| `writes` | Write operations count |
| `rw_ratio` | reads/writes (`null` if writes = 0) |
| `type` | Inferred type from commands (string, hash, list, set, zset, stream, unknown) |
| `namespace` | First segment before `:` |
| `slot` | Redis cluster hash slot (CRC16) |

## Commands

```
rda capture monitor [-h HOST] [-p PORT] [-a PASSWORD] [-d DURATION] [-o FILE]
rda analyze hotkeys FILE [--top N] [--format json|table]
```

Use `--help` on any command for details.
