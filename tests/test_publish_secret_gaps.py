"""Keys that `um publish check` and `um kb check` must report. Fixtures are assembled at runtime so this file
doesn't trip the toolkit's own publish check."""
from pathlib import Path

import pytest

from um import kb, publish

GITHUB = "gh" + "p_" + "aB3dE5fG7hJ9kL1mN3pQ5rS7tU9vW1xY3zQ9"
GEMINI = "AI" + "za" + "Sy" + "Dk3" + "ABCDEFGHIJKLMNOPQRST" + "0123456789"
HF = "h" + "f_" + "abcdefghijklmnopqrstuvwxyzABCDEFGH"
FAL = "1b2c3d4e-0000-4a4a-8b8b-0123456789ab" + ":" + "0123456789abcdef" * 2


@pytest.mark.parametrize("name,data", [
    ("config.json", '{"GEMINI_API_KEY": "%s"}\n' % GEMINI),
    ("notes.txt", "HF_TOKEN=%s\n" % HF),
    ("keys.txt", b"\xff\xfe" + ("FAL" + "_KEY=%s\r\n" % FAL).encode("utf-16-le")),   # PowerShell 5.1: "..." > keys.txt
    ("gradle.properties", "gpr.key=%s\n" % GITHUB),
], ids=["gemini-json", "huggingface-txt", "utf16-txt", "gradle-properties"])
def test_publish_check_reports_key(tmp_path, capsys, name, data):
    (tmp_path / "README.md").write_text("My mod")
    (tmp_path / name).write_bytes(data if isinstance(data, bytes) else data.encode())
    assert publish.check(str(tmp_path)) == 1, capsys.readouterr().out


def test_kb_check_reports_gemini_key(tmp_path):
    src = Path(__file__).resolve().parents[1] / "knowledge" / "games" / "terraria" / "fal-arsenal-tmodloader.md"
    note = tmp_path / "knowledge" / "games" / "terraria" / "note.md"
    note.parent.mkdir(parents=True)
    note.write_text(src.read_text(encoding="utf-8") + "\nGEMINI_API_KEY=" + GEMINI + "\n", encoding="utf-8")
    fails, _ = kb.check_note(note, tmp_path / "knowledge")
    assert any("Google API key" in f for f in fails), fails


def test_new_patterns_ignore_ordinary_text():
    text = "def hf_download_weights(path): pass\nAIzaWord is short\n-----BEGIN PUBLIC KEY-----\n"
    assert not [label for label, rx in publish.SECRET_PATTERNS if rx.search(text)]
