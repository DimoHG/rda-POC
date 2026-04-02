"""Parse redis-cli MONITOR output into structured records."""

import re
from dataclasses import dataclass, field
from typing import Iterator, List, Optional

_MONITOR_RE = re.compile(
    r'^(\d+\.\d+)\s+\[(\d+)\s+([^\]]+)\]\s+"(\w+)"(.*)'
)
_ARG_RE = re.compile(r'"([^"]*)"')

COMMAND_TYPE_MAP = {
    "GET": "string", "SET": "string", "INCR": "string", "DECR": "string",
    "APPEND": "string", "STRLEN": "string", "GETSET": "string",
    "MGET": "string", "MSET": "string", "SETNX": "string",
    "INCRBY": "string", "DECRBY": "string", "INCRBYFLOAT": "string",
    "GETRANGE": "string", "SETRANGE": "string", "SETEX": "string",
    "PSETEX": "string", "GETDEL": "string",
    "HGET": "hash", "HSET": "hash", "HGETALL": "hash", "HDEL": "hash",
    "HMSET": "hash", "HMGET": "hash", "HINCRBY": "hash",
    "HINCRBYFLOAT": "hash", "HEXISTS": "hash", "HKEYS": "hash",
    "HVALS": "hash", "HLEN": "hash", "HSETNX": "hash", "HSCAN": "hash",
    "LPUSH": "list", "RPUSH": "list", "LPOP": "list", "RPOP": "list",
    "LRANGE": "list", "LLEN": "list", "LINDEX": "list", "LSET": "list",
    "LREM": "list", "LTRIM": "list", "LPOS": "list",
    "RPOPLPUSH": "list", "LMOVE": "list",
    "SADD": "set", "SREM": "set", "SMEMBERS": "set",
    "SISMEMBER": "set", "SCARD": "set", "SPOP": "set",
    "SRANDMEMBER": "set", "SUNION": "set", "SINTER": "set",
    "SDIFF": "set", "SSCAN": "set", "SMISMEMBER": "set",
    "ZADD": "zset", "ZREM": "zset", "ZRANGE": "zset",
    "ZRANGEBYSCORE": "zset", "ZSCORE": "zset", "ZCARD": "zset",
    "ZRANK": "zset", "ZREVRANK": "zset", "ZREVRANGE": "zset",
    "ZRANGEBYLEX": "zset", "ZLEXCOUNT": "zset", "ZINCRBY": "zset",
    "ZCOUNT": "zset", "ZSCAN": "zset", "ZPOPMIN": "zset", "ZPOPMAX": "zset",
    "XADD": "stream", "XREAD": "stream", "XRANGE": "stream",
    "XLEN": "stream", "XINFO": "stream", "XDEL": "stream",
    "XTRIM": "stream", "XREVRANGE": "stream", "XACK": "stream",
    "XGROUP": "stream", "XREADGROUP": "stream", "XCLAIM": "stream",
    "XPENDING": "stream",
}

WRITE_COMMANDS = {
    "SET", "SETNX", "SETEX", "PSETEX", "MSET", "APPEND", "INCR", "DECR",
    "INCRBY", "DECRBY", "INCRBYFLOAT", "SETRANGE", "GETSET", "GETDEL",
    "HSET", "HMSET", "HDEL", "HINCRBY", "HINCRBYFLOAT", "HSETNX",
    "LPUSH", "RPUSH", "LPOP", "RPOP", "LSET", "LREM", "LTRIM",
    "RPOPLPUSH", "LMOVE",
    "SADD", "SREM", "SPOP",
    "ZADD", "ZREM", "ZINCRBY", "ZPOPMIN", "ZPOPMAX",
    "XADD", "XDEL", "XTRIM", "XACK", "XGROUP", "XCLAIM",
    "DEL", "UNLINK", "EXPIRE", "EXPIREAT", "PEXPIRE", "PEXPIREAT",
    "PERSIST", "RENAME", "RENAMENX", "MOVE", "COPY",
}

ADMIN_COMMANDS = {
    "MONITOR", "PING", "INFO", "DBSIZE", "FLUSHDB", "FLUSHALL",
    "SELECT", "AUTH", "QUIT", "CONFIG", "SLOWLOG", "DEBUG",
    "CLIENT", "CLUSTER", "COMMAND", "WAIT",
    "SCRIPT", "EVALSHA", "EVAL", "SCAN", "RANDOMKEY", "OBJECT",
    "TIME", "BGSAVE", "BGREWRITEAOF", "SAVE", "LASTSAVE",
    "SWAPDB", "RESET", "HELLO",
}

PUBSUB_COMMANDS = {
    "SUBSCRIBE", "UNSUBSCRIBE", "PSUBSCRIBE", "PUNSUBSCRIBE",
    "PUBLISH", "PUBSUB",
}

CONTROL_COMMANDS = {"MULTI", "EXEC", "DISCARD", "WATCH", "UNWATCH"}

NO_KEY_COMMANDS = ADMIN_COMMANDS | PUBSUB_COMMANDS | CONTROL_COMMANDS


@dataclass
class MonitorRecord:
    timestamp: float
    db: int
    client: str
    command: str
    args: List[str] = field(default_factory=list)
    key: str = ""
    key_type: str = "unknown"
    is_write: bool = False


def _parse(line: str, skip_keyless: bool) -> Optional[MonitorRecord]:
    line = line.strip()
    if not line:
        return None
    m = _MONITOR_RE.match(line)
    if not m:
        return None

    timestamp = float(m.group(1))
    db = int(m.group(2))
    client = m.group(3)
    command = m.group(4).upper()
    rest = m.group(5)
    args = _ARG_RE.findall(rest)

    if command in NO_KEY_COMMANDS:
        if skip_keyless:
            return None
        return MonitorRecord(
            timestamp=timestamp, db=db, client=client,
            command=command, args=args,
        )

    if not args:
        if skip_keyless:
            return None
        return MonitorRecord(
            timestamp=timestamp, db=db, client=client,
            command=command, args=args,
        )

    return MonitorRecord(
        timestamp=timestamp, db=db, client=client, command=command,
        args=args, key=args[0],
        key_type=COMMAND_TYPE_MAP.get(command, "unknown"),
        is_write=command in WRITE_COMMANDS,
    )


def parse_line(line: str) -> Optional[MonitorRecord]:
    """Parse a single MONITOR line. Returns None for keyless/unparseable."""
    return _parse(line, skip_keyless=True)


def parse_line_raw(line: str) -> Optional[MonitorRecord]:
    """Parse any MONITOR line, including keyless commands."""
    return _parse(line, skip_keyless=False)


def parse_file(path: str) -> Iterator[MonitorRecord]:
    """Parse a MONITOR log, yielding keyed records only."""
    with open(path) as f:
        for line in f:
            record = parse_line(line)
            if record is not None:
                yield record


def parse_file_all(path: str) -> Iterator[MonitorRecord]:
    """Parse a MONITOR log, yielding all records including keyless commands."""
    with open(path) as f:
        for line in f:
            record = parse_line_raw(line)
            if record is not None:
                yield record
