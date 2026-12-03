"""Shared editorial lines. Callers select a situation only after verifying its facts."""

from hashlib import sha256
from json import loads
from pathlib import Path


LINES = loads(Path(__file__).with_name("static").joinpath("report_voice.json").read_text(encoding="utf-8"))


def choose_report_line(cue: str | None, subject: str, used: set[str]) -> str | None:
    """Stable selection across rerenders, with one use per line in an edition."""
    available = [line for line in LINES.get(cue, ()) if line not in used]
    if not available:
        return None
    line = min(available, key=lambda line: sha256(f"{subject}:{line}".encode()).digest())
    used.add(line)
    return line
