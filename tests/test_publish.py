"""Privacy gate for the private-to-public export. All values here are invented."""
import subprocess
from pathlib import Path

from nordic_desk.publish import EXCLUDE, collect_private_values, export_tree, scan_tree


def write(root: Path, rel: str, text: str):
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")


def test_clean_tree_passes(tmp_path):
    write(tmp_path, "README.md", "# Demo\nNothing private here.\n")
    assert scan_tree(tmp_path, private_values=["987654.32"]) == []


def test_private_value_is_found_without_echoing_it(tmp_path):
    write(tmp_path, "docs/note.md", "Portfolio is 987654.32 euros\n")
    findings = scan_tree(tmp_path, private_values=["987654.32"])
    assert len(findings) == 1
    assert "docs/note.md" in findings[0]
    assert "987654.32" not in findings[0]


def test_forbidden_files_and_personal_email_and_keys(tmp_path):
    write(tmp_path, "config/holdings.local.toml", "x = 1\n")
    write(tmp_path, "src/a.py", "mail = '" + "someone" + "@" + "student.example.fi'\n")  # built at run time: this file holds no address
    write(tmp_path, "src/b.py", "KEY = 'sk-ant-" + "a" * 30 + "'\n")
    found = " ".join(scan_tree(tmp_path, private_values=[]))
    assert "holdings.local.toml" in found
    assert "src/a.py" in found
    assert "src/b.py" in found


def test_noreply_email_is_allowed(tmp_path):
    write(tmp_path, "pyproject.toml", "a = '1+name@users.noreply.github.com'\n")
    assert scan_tree(tmp_path, private_values=[]) == []


def test_short_private_values_are_ignored(tmp_path):
    write(tmp_path, "a.md", "We hold 4 shares\n")
    assert scan_tree(tmp_path, private_values=["4"]) == []


def test_collect_private_values_reads_numbers_and_names(tmp_path):
    write(tmp_path, "config/holdings.local.toml",
          'cash_eur = 1234.5\n[[position]]\nname = "Secret Fund"\nvalue_eur = 98765.4\n')
    vals = collect_private_values(tmp_path / "config/holdings.local.toml")
    assert "98765.4" in vals and "Secret Fund" in vals and "1234.5" in vals


def test_collect_private_values_missing_file(tmp_path):
    assert collect_private_values(tmp_path / "nope.toml") == []


def test_export_tree_drops_excluded(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()
    write(repo, "README.md", "hi\n")
    write(repo, "START_HERE.md", "internal\n")
    write(repo, "pyproject.toml", 'authors = [\n    { name = "Some Person" }\n]\n')
    subprocess.run(["git", "init", "-q", "-b", "main"], cwd=repo, check=True)
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com",
                    "add", "-A"], cwd=repo, check=True)
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com",
                    "commit", "-qm", "x"], cwd=repo, check=True)
    out = tmp_path / "out"
    export_tree(repo, "main", out)
    assert (out / "README.md").exists()
    assert not (out / "START_HERE.md").exists()
    assert "START_HERE.md" in EXCLUDE
    assert "Some Person" not in (out / "pyproject.toml").read_text()
    assert 'name = "vendiiro"' in (out / "pyproject.toml").read_text()


def test_scan_mode_checks_a_built_site_without_touching_a_checkout(tmp_path, capsys):
    from nordic_desk.publish import main
    site = tmp_path / "site"
    site.mkdir()
    (site / "index.html").write_text("<p>Demo, invented portfolio</p>", encoding="utf-8")
    assert main(["--scan", str(site)]) == 0
    addr = "someone" + "@" + "mail.fi"  # built at run time so this file holds no address
    (site / "desk.html").write_text(f"<p>write to {addr}</p>", encoding="utf-8")
    assert main(["--scan", str(site)]) == 1
    out = capsys.readouterr().out
    assert "desk.html" in out and addr not in out


def test_dates_are_not_private_values(tmp_path):
    write(tmp_path, "h.toml", "as_of = 2026-11-30\ncash_eur = 1234.5\n")
    vals = collect_private_values(tmp_path / "h.toml")
    assert "2026" not in vals and "1234.5" in vals


def test_names_the_repo_already_publishes_are_not_private(tmp_path):
    write(tmp_path, "h.toml", 'name = "Public Corp"\nname = "Secret Fund"\nticker = "PUBC"\n')
    write(tmp_path, "instruments.toml", '["Public Corp"]\nticker = "PUBC"\n')
    vals = collect_private_values(tmp_path / "h.toml", public_from=tmp_path / "instruments.toml")
    assert "Secret Fund" in vals and "Public Corp" not in vals and "PUBC" not in vals


def test_numbers_match_only_as_whole_numbers(tmp_path):
    write(tmp_path, "a.md", "version 11234.56 and 1234.5 and 1234.50\n")
    assert [f for f in scan_tree(tmp_path, ["1234.5"])] != []  # the standalone 1234.5 is found
    write(tmp_path, "b/a.md", "only 11234.56 and 1234.50 here\n")
    assert scan_tree(tmp_path / "b", ["1234.5"]) == []


def test_explain_reports_hits_per_value_without_values(tmp_path):
    from nordic_desk.publish import explain_values
    write(tmp_path, "a.md", "x 987654.32 y\n")
    write(tmp_path, "b.md", "z 987654.32\n")
    rows = explain_values(tmp_path, ["987654.32", "Never Seen"])
    assert rows == [("number", 9, 2), ("text", 10, 0)]


def test_short_numbers_are_too_generic_to_guard(tmp_path):
    write(tmp_path, "h.toml", "a = 100.5\nb = 2500\nc = 12345.6\n")
    vals = collect_private_values(tmp_path / "h.toml")
    assert "100.5" not in vals and "2500" not in vals and "12345.6" in vals
