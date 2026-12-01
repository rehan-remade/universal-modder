"""`um win ps` / `pid_of()` spliced the process-name filter into a single-quoted PowerShell string, so a
legitimate apostrophe in a process name broke the quoting and an adversarial `--name` broke out of the
string entirely (issue #534, sub-item 3). The name is now passed through `_ps_quote()`, which doubles
single quotes the way PowerShell single-quoted literals require."""
from um import win


def test_ps_quote_doubles_single_quotes():
    assert win._ps_quote("plain") == "'plain'"
    assert win._ps_quote("Tom Clancy's") == "'Tom Clancy''s'"
    assert win._ps_quote("a'b'c") == "'a''b''c'"
    assert win._ps_quote("") == "''"


def test_processes_quotes_apostrophe_in_name(monkeypatch):
    seen = []
    monkeypatch.setattr(win, "powershell", lambda script, timeout=60: seen.append(script) or "[]")
    assert win.processes("Tom Clancy's") == []
    assert len(seen) == 1
    # the apostrophe is doubled, so PowerShell still sees one quoted -Name argument
    assert "-Name 'Tom Clancy''s*'" in seen[0]


def test_processes_still_parses_json(monkeypatch):
    monkeypatch.setattr(win, "powershell",
                        lambda script, timeout=60: '[{"Id": 7, "ProcessName": "AoE2DE_s", '
                                                   '"MainWindowTitle": "Age of Empires II", "Hwnd": 123}]')
    assert win.processes("AoE2DE_s") == [{"Id": 7, "ProcessName": "AoE2DE_s",
                                          "MainWindowTitle": "Age of Empires II", "Hwnd": 123}]


def test_pid_of_quotes_injection_attempt(monkeypatch):
    seen = []
    monkeypatch.setattr(win, "powershell", lambda script, timeout=60: seen.append(script) or "123")
    assert win.pid_of("x'; Write-Host PWNED; #'") == 123
    assert len(seen) == 1
    # the whole payload stays inside one quoted literal: no statement break-out
    assert seen[0] == ("(Get-Process -Name 'x''; Write-Host PWNED; #''' "
                       "-ErrorAction SilentlyContinue | Select-Object -First 1).Id")


def test_pid_of_strips_exe_suffix_before_quoting(monkeypatch):
    seen = []
    monkeypatch.setattr(win, "powershell", lambda script, timeout=60: seen.append(script) or "42")
    assert win.pid_of("Game's.exe") == 42
    assert "-Name 'Game''s'" in seen[0]
