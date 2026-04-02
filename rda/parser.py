"""Parse redis-cli MONITOR output into structured records."""

import re
from dataclasses import dataclass
from typing import Iterator, Optional

# MONITOR line format:
# 1617723432.565432 [0 127.0.0.1:54321] "HGETALL" "session:abc123"
# OR with unix socket:
# 1617723432.565432 [0 lua] "EVALSHA" ...
_MONITOR_RE = re.compile(
    r'^(\d+\.\d+)\s+\[(\d+)\s+([^\]]+)\]\s+"(\w+)"(.*)'
)
_ARG_RE = re.compile(r'"([^"]*)"')

# Command → inferred key type
COMMAND_TYPE_MAP = {
    # string
    "GET": "string", "SET": "string", "INCR": "string", "DECR": "string",
    "APPEND": "string", "STRLEN": "string", "GETSET": "string",
    "MGET": "string", "MSET": "string", "SETNX": "string",
    "INCRBY": "string", "DECRBY": "string", "INCRBYFLOAT": "string",
    "GETRANGE": "string", "SETRANGE": "string", "SETEX": "string",
    "PSETEX": "string", "GETDEL": "string",
    # hash
    "HGET": "hash", "HSET": "hash", "HGETALL": "hash", "HDEL": "hash",
    "HMSET": "hash", "HMGET": "hash", "HINCRBY": "hash",
    "HINCRBYFLOAT": "hash", "HEXISTS": "hash", "HKEYS": "hash",
    "HVALS": "hash", "HLEN": "hash", "HSETNX": "hash", "HSCAN": "hash",
    # list
    "LPUSH": "list", "RPUSH": "list", "LPOP": "list", "RPOP": "list",
    "LRANGE": "list", "LLEN": "list", "LINDEX": "list", "LSET": "list",
    "LREM": "list", "LTRIM": "list", "LPOS": "list",
    "RPOPLPUSH": "list", "LMOVE": "list",
    # set
    "SADD": "set", "SREM": "set", "SMEMBERS": "set",
    "SISMEMBER": "set", "SCARD": "set", "SPOP": "set",
    "SRANDMEMBER": "set", "SUNION": "set", "SINTER": "set",
    "SDIFF": "set", "SSCAN": "set", "SMISMEMBER": "set",
    # zset
    "ZADD": "zset", "ZREM": "zset", "ZRANGE": "zset",
    "ZRANGEBYSCORE": "zset", "ZSCORE": "zset", "ZCARD": "zset",
    "ZRANK": "zset", "ZREVRANK": "zset", "ZREVRANGE": "zset",
    "ZRANGEBYLEX": "zset", "ZLEXCOUNT": "zset", "ZINCRBY": "zset",
    "ZCOUNT": "zset", "ZSCAN": "zset", "ZPOPMIN": "zset", "ZPOPMAX": "zset",
    # stream
    "XADD": "stream", "XREAD": "stream", "XRANGE": "stream",
    "XLEN": "stream", "XINFO": "stream", "XDEL": "stream",
    "XTRIM": "stream", "XREVRANGE": "stream", "XACK": "stream",
    "XGROUP": "stream", "XREADGROUP": "stream", "XCLAIM": "stream",
    "XPENDING": "stream",
}

# Commands classified as writes (everything else with a key is a read)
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

# Commands that don't operate on keys (skip these)
NO_KEY_COMMANDS = {
    "MONITOR", "PING", "INFO", "DBSIZE", "FLUSHDB", "FLUSHALL",
    "SELECT", "AUTH", "QUIT", "CONFIG", "SLOWLOG", "DEBUG",
    "CLIENT", "CLUSTER", "COMMAND", "WAIT", "MULTI", "EXEC",
    "DISCARD", "WATCH", "UNWATCH", "SUBSCRIBE", "UNSUBSCRIBE",
    "PSUBSCRIBE", "PUNSUBSCRIBE", "PUBLISH", "PUBSUB",
    "SCRIPT", "EVALSHA", "EVAL", "SCAN", "RANDOMKEY", "OBJECT",
    "TIME", "BGSAVE", "BGREWRITEAOF", "SAVE", "LASTSAVE",
    "SWAPDB", "RESET", "HELLO",
}


@dataclass
class MonitorRecord:
    timestamp: float
    db: int
    client: str
    command: str
    key: str
    key_type: str
    is_write: bool


def parse_line(line: str) -> Optional[MonitorRecord]:
    """Parse a single MONITOR output line. Returns None if unparseable or no key."""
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

    if command in NO_KEY_COMMANDS:
        return None

    args = _ARG_RE.findall(rest)
    if not args:
        return None

    key = args[0]
    key_type = COMMAND_TYPE_MAP.get(command, "unknown")
    is_write = command in WRITE_COMMANDS

    return MonitorRecord(
        timestamp=timestamp,
        db=db,
        client=client,
        command=command,
        key=key,
        key_type=key_type,
        is_write=is_write,
    )


def parse_file(path: str) -> Iterator[MonitorRecord]:
    """Parse a MONITOR log file, yielding records."""
    with open(path, "r") as f:
        for line in f:
            record = parse_line(line)
            if record is not None:
                yield record
