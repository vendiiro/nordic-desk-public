"""Concentration of a portfolio seen through its funds: effective number of positions, largest companies, sector shares.

Works on the output of `lookthrough.look_through`. Money a fund does not break down is reported on its own and left out
of every share below, never spread or guessed. Sectors come from a caller-supplied map; a company without one is "Unknown".
"""
from __future__ import annotations


def concentration(lt: dict, sector_of: dict[str, str]) -> dict:
    total = lt["total"] or 0.0
    comps = sorted(lt["companies"].items(), key=lambda kv: -kv[1]["value"])
    known = sum(c["value"] for _, c in comps)  # what the companies below add up to
    shares = [c["value"] / total for _, c in comps] if total else []
    sectors: dict[str, float] = {}
    for key, c in comps:
        s = sector_of.get(key) or "Unknown"
        sectors[s] = sectors.get(s, 0.0) + c["value"] / total
    top1 = {"key": comps[0][0], "name": comps[0][1]["name"], "share": shares[0]} if comps and total else None
    return {
        "effective_n": 1 / sum(s * s for s in shares) if shares else 0.0,
        "top1": top1,
        "top3": sum(shares[:3]),
        "sectors": dict(sorted(sectors.items(), key=lambda kv: -kv[1])),
        "not_broken_down": lt["not_broken_down"] / total if total else 0.0,
        "covered": known / total if total else 0.0,
    }
