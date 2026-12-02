"""Logic behind the import page: preview an upload, then save the confirmed holdings in a profile.

Uploads are parsed from a temporary folder that is removed straight away; only the confirmed
holdings and ticker choices are written, into the profile's git-ignored folder.
"""
from __future__ import annotations

import tempfile
from pathlib import Path

from . import universe as universe_mod
from .config import Holdings, load_instruments
from .importer import ImportError_, import_files
from .nordnet import write_holdings
from .profile import resolve_profile
from .tickers import apply_choices, save_choice, suggest

MAX_BYTES = 8 * 1024 * 1024


class UploadError(ValueError):
    """Something the user can fix: wrong file, too big, nothing to confirm."""


class ImportService:
    def __init__(self, root: Path = Path("."), universe=None, shared_instruments: Path | None = None):
        self.root = Path(root)
        self.universe = universe or universe_mod.load
        self.shared = shared_instruments or self.root / "config/instruments.toml"
        self._pending: dict[str, Holdings] = {}

    def _instruments(self, profile_dir: Path) -> dict:
        inst = load_instruments(self.shared) if self.shared.exists() else {}
        local = profile_dir / "instruments.local.toml"
        return {**inst, **(load_instruments(local) if local.exists() else {})}

    def preview(self, profile: str, files: list[tuple[str, bytes]]) -> dict:
        resolve_profile(profile)  # rejects unsafe names
        pdir = self.root / "profiles" / profile
        with tempfile.TemporaryDirectory() as tmp:
            paths = []
            for i, (name, raw) in enumerate(files):
                if len(raw) > MAX_BYTES:
                    raise UploadError(f"{name}: file is larger than {MAX_BYTES // 1024 // 1024} MB")
                p = Path(tmp) / f"{i}{Path(name).suffix.lower()}"
                p.write_bytes(raw)
                paths.append((name, p))
            try:
                res = import_files([p for _, p in paths], self._instruments(pdir))
            except ImportError_ as e:
                raise UploadError(str(e)) from None
        if res.holdings is None:
            raise UploadError("No holdings found. Add the portfolio report PDF or a holdings CSV.")
        self._pending[profile] = res.holdings
        uni = self.universe() or []
        rows = [{"name": p.name, "ticker": p.ticker, "quantity": p.quantity, "value_eur": p.value_eur,
                 "suggestions": [] if p.ticker else [{"symbol": s["symbol"], "name": s["name"]} for s in suggest(p.name, uni)]}
                for p in res.holdings.positions]
        return {
            "tiles": {"positions": len(rows), "value_eur": sum(r["value_eur"] for r in rows),
                      "cash_eur": res.holdings.cash_eur, "history_weeks": 0 if res.history is None else len(res.history)},
            "rows": rows, "unresolved": res.unresolved,
            "files": [{"name": n, "kind": f.kind, "rows": f.rows} for (n, _), f in zip(paths, res.files)],
        }

    def confirm(self, profile: str, choices: dict[str, str | None]) -> Path:
        resolve_profile(profile)
        h = self._pending.get(profile)
        if h is None:
            raise UploadError("Nothing to confirm: upload your files first.")
        pdir = self.root / "profiles" / profile
        pdir.mkdir(parents=True, exist_ok=True)
        picked = {n: t for n, t in choices.items() if t}
        for name, ticker in picked.items():
            save_choice(pdir / "instruments.local.toml", name, ticker)
        write_holdings(apply_choices(h, picked), pdir / "holdings.local.toml")
        return pdir
