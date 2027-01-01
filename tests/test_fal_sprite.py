"""Tests for the `um fal sprite` recipe (issue #593). Hermetic: `fal.generate` is stubbed."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from um import fal  # noqa: E402


def _parse_sprite(*argv: str) -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="cmd")
    fal.register(sub)
    return parser.parse_args(["fal", "sprite", *argv])


def _stub_generate(calls, tmp_path):
    def fake_generate(ep, inp, out, stem):
        calls.append((ep, inp, out, stem))
        return {"files": [str(Path(out) / f"{stem}.png")]}

    return fake_generate


def test_default_sprite_uses_opaque_then_rmbg(tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr(fal, "generate", _stub_generate(calls, tmp_path))

    args = _parse_sprite("iron sword icon", "--quality", "low", "--out", str(tmp_path), "--name", "sword")
    fal.cmd(args)

    assert len(calls) == 2
    gen_ep, gen_inp, gen_out, gen_stem = calls[0]
    assert gen_ep == "openai/gpt-image-2"
    assert gen_inp["background"] == "opaque"
    assert "plain flat white background" in gen_inp["prompt"]
    assert gen_inp["quality"] == "low"
    assert gen_inp["output_format"] == "png"
    assert gen_out == str(tmp_path)
    assert gen_stem == "sword"

    cut_ep, cut_inp, cut_out, cut_stem = calls[1]
    assert cut_ep == fal.MODELS["rmbg"]
    assert cut_inp == {"image_url": str(tmp_path / "sword.png"), "output_format": "png"}
    assert cut_out == str(tmp_path)
    assert cut_stem == "sword_cut"


def test_sprite_respects_explicit_transparent_override(tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr(fal, "generate", _stub_generate(calls, tmp_path))

    args = _parse_sprite("iron sword", "--set", "background=transparent", "--out", str(tmp_path), "--name", "sword")
    fal.cmd(args)

    assert len(calls) == 1
    gen_ep, gen_inp, _, _ = calls[0]
    assert gen_ep == "openai/gpt-image-2"
    assert gen_inp["background"] == "transparent"
    assert "plain flat white background" not in gen_inp["prompt"]


def test_other_gpt_image_model_keeps_transparent_default(tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr(fal, "generate", _stub_generate(calls, tmp_path))

    args = _parse_sprite(
        "iron sword",
        "--model", "openai/gpt-image-2.6/flare/text-to-image",
        "--out", str(tmp_path),
        "--name", "sword",
    )
    fal.cmd(args)

    assert len(calls) == 1
    gen_ep, gen_inp, _, _ = calls[0]
    assert gen_ep == "openai/gpt-image-2.6/flare/text-to-image"
    assert gen_inp["background"] == "transparent"
    assert "plain flat white background" not in gen_inp["prompt"]
