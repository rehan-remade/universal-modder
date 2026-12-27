"""`um fal run` and `--set` arguments: the first '=' ends the key, and ':=' there makes the value JSON."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from um import cli, fal  # noqa: E402


def run(monkeypatch, *params) -> dict:
    sent = {}
    monkeypatch.setattr(fal, "generate", lambda endpoint, inp, out, name, quiet=False: sent.update(inp))
    cli.main(["fal", "run", "fal-ai/example", *params])
    return sent


def test_string_value_containing_colon_equals(monkeypatch):
    assert run(monkeypatch, "prompt=a chalkboard that reads x := 1", "num_images:=2") == {
        "prompt": "a chalkboard that reads x := 1", "num_images": 2}


def test_json_value_containing_equals(monkeypatch):
    assert run(monkeypatch, 'loras:=[{"path": "https://example.com/l.safetensors?v=2"}]') == {
        "loras": [{"path": "https://example.com/l.safetensors?v=2"}]}
