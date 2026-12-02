"""Profiles: one private folder per holdings file under profiles/<name>/ (git-ignored).

No profile means the owner's original layout (config/*.local.*, data/, out/).
"""
from __future__ import annotations

import os
import re
from dataclasses import dataclass
from pathlib import Path

ENV = "NORDIC_DESK_PROFILE"
NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")


@dataclass(frozen=True)
class Profile:
    name: str | None
    root: Path  # private files live here
    config_dir: Path

    @property
    def data(self) -> Path:
        return self.root / "data"

    @property
    def out(self) -> Path:
        return self.root / "out"

    def config_private(self, filename: str) -> Path:
        return self.config_dir / filename


def resolve_profile(name: str | None) -> Profile:
    name = name if name is not None else os.environ.get(ENV) or None
    if name is None:
        return Profile(None, Path("."), Path("config"))
    if not NAME.match(name):
        raise ValueError(f"unsafe profile name: {name!r}")
    root = Path("profiles") / name
    return Profile(name, root, root)
