"""Offline checks for `um ideogram` - no ssh, no GPU, no network."""
import argparse
import base64

from um import ideogram


def _parser():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="group")
    ideogram.register(sub)
    return ap


def test_hero_defaults_and_wiring():
    args = _parser().parse_args(["ideogram", "hero", "--prompt", "a sign", "--out", "x.png"])
    assert args.func is ideogram.cmd_hero
    assert args.size == 768
    assert args.magic_prompt is False


def test_edit_requires_a_reference():
    try:
        _parser().parse_args(["ideogram", "edit", "--prompt", "recolour", "--out", "x.png"])
    except SystemExit:
        return
    raise AssertionError("edit should require --reference")


def test_magic_prompt_flag_sets_the_attribute_the_command_reads():
    args = _parser().parse_args(
        ["ideogram", "hero", "--prompt", "a sign", "--out", "x.png", "--magic-prompt"]
    )
    assert args.magic_prompt is True


def test_ps_blob_is_utf16_base64():
    script = "Write-Output 'ok'"
    blob = ideogram._ps(script)
    assert base64.b64decode(blob).decode("utf-16-le") == script
