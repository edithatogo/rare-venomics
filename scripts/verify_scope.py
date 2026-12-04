"""Conservative selection of supplemental Rust test modes for planning-only PRs."""

from __future__ import annotations

import subprocess
from pathlib import Path


def planning_docs_only(root: Path, base: str) -> bool:
    """Allow only added/modified regular planning Markdown; unknowns require full tests."""

    def git(*args: str) -> bytes:
        return subprocess.check_output(["git", *args], cwd=root)

    if git("ls-files", "--others", "--exclude-standard", "-z"):
        return False
    flags = ("diff", "--raw", "-z", "--no-renames", "--no-ext-diff", "--ignore-submodules=none")
    if git(*flags, "--"):
        return False
    raw = git(*flags, "--cached", base, "--")
    if not raw:
        return False
    records = raw.rstrip(b"\0").split(b"\0")
    for header, path in zip(records[::2], records[1::2], strict=True):
        old_mode, new_mode, _, _, status = header.split()
        if (
            old_mode not in {b":000000", b":100644"}
            or new_mode != b"100644"
            or status not in {b"A", b"M"}
            or not path.startswith((b"conductor/", b"research/"))
            or path.startswith(b"research/releases/")
            or not path.endswith(b".md")
        ):
            return False
    return True
