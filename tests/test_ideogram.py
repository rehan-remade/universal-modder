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


def test_prompt_check_wiring_and_requires_an_input():
    args = _parser().parse_args(["ideogram", "prompt-check", "--prompt", "a sign"])
    assert args.func is ideogram.cmd_prompt_check
    try:
        ideogram.cmd_prompt_check(argparse.Namespace(prompt=None, file=None))
    except SystemExit:
        return
    raise AssertionError("prompt-check should refuse with neither --prompt nor --file")


def test_first_json_survives_prose_and_fences():
    obj = ideogram._first_json('Sure. ```json\n{"ready": false, "problems": ["x"]}\n``` done')
    assert obj == {"ready": False, "problems": ["x"]}
    assert ideogram._first_json("no object here") is None


def test_prompt_check_exit_codes():
    good = lambda _p: {"ready": True, "problems": [], "rewrite": ""}
    bad = lambda _p: {"ready": False, "problems": ["no subject"], "rewrite": "a red sign"}
    real = ideogram.review_prompt
    try:
        ideogram.review_prompt = good
        ideogram.cmd_prompt_check(argparse.Namespace(prompt="ok", file=None))
        ideogram.review_prompt = bad
        try:
            ideogram.cmd_prompt_check(argparse.Namespace(prompt="vague", file=None))
        except SystemExit as e:
            assert e.code == 1
        else:
            raise AssertionError("a not-ready verdict should exit 1")
    finally:
        ideogram.review_prompt = real
