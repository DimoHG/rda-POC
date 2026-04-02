"""Parse Redis INFO ALL output into structured sections."""

from typing import Dict


def parse_file(path: str) -> Dict[str, Dict[str, str]]:
    """Parse INFO ALL output. Returns ``{section: {key: value}}``."""
    sections: Dict[str, Dict[str, str]] = {}
    current = "server"

    with open(path) as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            if line.startswith("#"):
                current = line.lstrip("# ").strip().lower()
                sections.setdefault(current, {})
                continue
            if ":" in line:
                key, value = line.split(":", 1)
                sections.setdefault(current, {})[key] = value

    return sections
