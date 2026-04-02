"""Parse Redis CLIENT LIST output."""

from dataclasses import dataclass
from typing import Iterator, Optional


@dataclass
class ClientEntry:
    id: int
    addr: str
    fd: int
    name: str
    db: int
    sub: int
    psub: int
    multi: int
    qbuf: int
    obl: int
    oll: int
    omem: int
    cmd: str
    age: int
    idle: int
    flags: str
    lib_name: str
    lib_ver: str
    resp: int
    user: str
    tot_mem: int


def _parse_line(line: str) -> Optional[ClientEntry]:
    line = line.strip()
    if not line:
        return None

    fields = {}
    for pair in line.split():
        if "=" in pair:
            k, v = pair.split("=", 1)
            fields[k] = v

    if "id" not in fields:
        return None

    def _int(key, default=0):
        try:
            return int(fields.get(key, default))
        except (ValueError, TypeError):
            return default

    return ClientEntry(
        id=_int("id"),
        addr=fields.get("addr", ""),
        fd=_int("fd"),
        name=fields.get("name", ""),
        db=_int("db"),
        sub=_int("sub"),
        psub=_int("psub"),
        multi=_int("multi", -1),
        qbuf=_int("qbuf"),
        obl=_int("obl"),
        oll=_int("oll"),
        omem=_int("omem"),
        cmd=fields.get("cmd", ""),
        age=_int("age"),
        idle=_int("idle"),
        flags=fields.get("flags", ""),
        lib_name=fields.get("lib-name", ""),
        lib_ver=fields.get("lib-ver", ""),
        resp=_int("resp", 2),
        user=fields.get("user", "default"),
        tot_mem=_int("tot-mem"),
    )


def parse_file(path: str) -> Iterator[ClientEntry]:
    """Parse a CLIENT LIST capture file."""
    with open(path) as f:
        for line in f:
            entry = _parse_line(line)
            if entry is not None:
                yield entry
