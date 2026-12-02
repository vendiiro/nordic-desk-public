"""Export the private repo to the public copy, behind a privacy gate.

    python -m nordic_desk.publish --public ../nordic-desk-public

Exports a branch of this repo (default origin/main) without internal files, scans the
result for private values, personal emails, keys and forbidden files, and stops if
anything is found. Only when the scan is clean does it replace the public checkout's
files; committing and the pull request stay with the owner. Findings never print the
private value itself.
"""
from __future__ import annotations

import argparse
import re
import shutil
import subprocess
import sys
import tarfile
from pathlib import Path

# Internal files that stay in the private repo only.
EXCLUDE = ("START_HERE.md",)
# Text edits for the public copy: file -> (pattern, replacement).
REWRITE = {
    "AGENTS.md": (r" Read `START_HERE\.md` first[^.]*\.", ""),
    "CLAUDE.md": (r"Read `START_HERE\.md`[^.]*\.", ""),
    "pyproject.toml": (r'\{ name = "[^"]*" \}', '{ name = "vendiiro" }'),
}
# Paths that must never reach the public repo, whatever their content.
FORBIDDEN = (re.compile(r"(^|/)[^/]*\.local\.[^/]*$"), re.compile(r"(^|/)\.env(\.|$)"),
             re.compile(r"(^|/)(data|out)/"), re.compile(r"\.pdf$", re.I))
EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
KEYS = re.compile(r"sk-ant-[A-Za-z0-9_-]{20,}|ghp_[A-Za-z0-9]{20,}|AKIA[0-9A-Z]{16}")
NUMBER = re.compile(r"-?\d+(?:\.\d+)?")
QUOTED = re.compile(r'"([^"]{4,})"')
MIN_LEN = 4  # shorter values would match everywhere
MIN_NUMBER_LEN = 6  # a number of 5 characters or fewer (100.5, 2500) is in ordinary prose and code; real amounts have more (owner's choice, 2026-12-02)
TEXT_SUFFIXES = {".py", ".md", ".toml", ".json", ".js", ".html", ".css", ".txt", ".csv",
                 ".yml", ".yaml", ".cfg", ".svg"}


def collect_private_values(holdings: Path, public_from: Path | None = None) -> list[str]:
    """Numbers and quoted names from the git-ignored holdings file. The `as_of` date is not a holding value, and
    a name that already stands in `public_from` (the tracked instrument map) is public by the owner's own choice."""
    if not holdings.exists():
        return []
    lines = [l.split("#", 1)[0] for l in holdings.read_text(encoding="utf-8").splitlines()]
    text = "\n".join(l for l in lines if not re.match(r"\s*as_of\s*=", l))
    values = set(QUOTED.findall(text)) | set(NUMBER.findall(text))
    if public_from and Path(public_from).exists():
        public = Path(public_from).read_text(encoding="utf-8")
        values = {v for v in values if NUMBER.fullmatch(v) or v not in public}
    return sorted(v for v in values if len(v) >= (MIN_NUMBER_LEN if NUMBER.fullmatch(v) else MIN_LEN))


def _hit(value: str, text: str) -> bool:
    """A number counts only as a whole number (1234.5 is not inside 11234.56 or 1234.50); a name as plain text."""
    if NUMBER.fullmatch(value):
        return re.search(rf"(?<![\d.]){re.escape(value)}(?!\d)", text) is not None
    return value in text


def _texts(root: Path):
    for path in sorted(p for p in root.rglob("*") if p.is_file() and ".git" not in p.parts):
        if path.suffix.lower() in TEXT_SUFFIXES:
            yield path, path.read_text(encoding="utf-8", errors="ignore")


def explain_values(root: Path, values: list[str]) -> list[tuple[str, int, int]]:
    """Per private value: (kind, length, number of files it appears in). Never the value itself."""
    texts = [t for _, t in _texts(root)]
    return [("number" if NUMBER.fullmatch(v) else "text", len(v), sum(_hit(v, t) for t in texts)) for v in values]


def scan_tree(root: Path, private_values: list[str]) -> list[str]:
    """Findings for a tree, as messages that name the file and the rule, never the value."""
    findings: list[str] = []
    for path in sorted(p for p in root.rglob("*") if p.is_file() and ".git" not in p.parts):
        rel = path.relative_to(root).as_posix()
        if any(rx.search(rel) for rx in FORBIDDEN):
            findings.append(f"{rel}: forbidden path")
            continue
        if path.suffix.lower() not in TEXT_SUFFIXES:
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        if any(_hit(v, text) for v in private_values if len(v) >= MIN_LEN):
            findings.append(f"{rel}: contains a value from the private holdings file")
        if any("noreply" not in m and not m.endswith(("@example.com", "@example.org"))
               for m in EMAIL.findall(text)):
            findings.append(f"{rel}: contains an email address")
        if KEYS.search(text):
            findings.append(f"{rel}: looks like an API key")
    return findings


def export_tree(repo: Path, ref: str, out: Path) -> None:
    """Write the files of `ref` to `out`, minus the excluded ones."""
    out.mkdir(parents=True, exist_ok=True)
    tar = out.parent / (out.name + ".tar")
    subprocess.run(["git", "archive", "--format=tar", "-o", str(tar), ref], cwd=repo, check=True)
    with tarfile.open(tar) as tf:
        tf.extractall(out, filter="data")
    tar.unlink()
    for name in EXCLUDE:
        (out / name).unlink(missing_ok=True)
    for name, (pattern, repl) in REWRITE.items():
        f = out / name
        if f.exists():
            f.write_text(re.sub(pattern, repl, f.read_text(encoding="utf-8")), encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--public", type=Path, help="checkout of the public repo")
    ap.add_argument("--scan", type=Path, help="only scan this built folder (the public demo) for emails, keys and forbidden paths")
    ap.add_argument("--ref", default="origin/main")
    ap.add_argument("--explain", action="store_true", help="with --public: show, per private value, its kind, length and how many files it appears in (never the value)")
    ap.add_argument("--holdings", type=Path, default=Path("config/holdings.local.toml"))
    args = ap.parse_args(argv)
    values_of = lambda: collect_private_values(args.holdings, Path("config/instruments.toml"))
    if args.scan:
        findings = scan_tree(args.scan.resolve(), values_of())
        print("STOP:\n  " + "\n  ".join(findings) if findings else f"Clean: {args.scan} has no private values, emails or keys.")
        return 1 if findings else 0
    if not args.public:
        ap.error("give --public <checkout> or --scan <folder>")
    repo = Path(".").resolve()
    staging = args.public.resolve().parent / ".publish-staging"
    shutil.rmtree(staging, ignore_errors=True)
    export_tree(repo, args.ref, staging)
    values = values_of()
    if args.explain:  # which private values hit many files (usually generic numbers) without showing any
        for i, (kind, n, hits) in enumerate(explain_values(staging, values), 1):
            print(f"#{i:<3} {kind:6} {n:>3} chars  in {hits} files")
        shutil.rmtree(staging, ignore_errors=True)
        return 0
    print(f"Checking against {len(values)} private values (not shown).")
    findings = scan_tree(staging, values)
    if findings:
        print("STOP, nothing copied:\n  " + "\n  ".join(findings))
        shutil.rmtree(staging, ignore_errors=True)
        return 1
    for item in args.public.iterdir():
        if item.name == ".git":
            continue
        shutil.rmtree(item) if item.is_dir() else item.unlink()
    for item in staging.iterdir():
        shutil.move(str(item), args.public / item.name)
    shutil.rmtree(staging, ignore_errors=True)
    print(f"Clean. Files copied to {args.public}. Review `git diff`, commit, open a PR.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
