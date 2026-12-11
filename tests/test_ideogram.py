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


def test_parse_lock_ok_busy_and_garbage():
    assert ideogram._parse_lock("OK\n") == (True, 0)
    assert ideogram._parse_lock("BUSY hero 240\n") == (False, 240)
    assert ideogram._parse_lock("") == (False, 0)
    assert ideogram._parse_lock("BUSY unknown 0") == (False, 0)


def test_render_refuses_a_held_lock_and_never_touches_the_remote():
    calls = []
    real = (ideogram.lock_acquire, ideogram.lock_release, ideogram.check_ready)
    try:
        ideogram.lock_acquire = lambda what, ttl: (False, 120)
        ideogram.lock_release = lambda: calls.append("release")
        ideogram.check_ready = lambda **_: calls.append("ready")
        try:
            ideogram.render("p", __import__("pathlib").Path("x.png"), None, 768, False, None, None,
                            wait=0)
        except SystemExit as e:
            assert "locked" in str(e)
        else:
            raise AssertionError("a held lock should stop the render")
        assert calls == [], f"nothing remote should run while the lock is held: {calls}"
    finally:
        ideogram.lock_acquire, ideogram.lock_release, ideogram.check_ready = real


def test_parse_work_counts_active_and_queued():
    snap = ('{"snapshot": {"work": {"active": 1, "queued": 2}}}')
    assert ideogram._parse_work(snap) == 3
    assert ideogram._parse_work('{"snapshot": {"work": {"active": 0, "queued": 0}}}') == 0
    assert ideogram._parse_work("garbage") == -1
    assert ideogram._parse_work("") == -1


def test_strata_is_not_stopped_while_it_serves():
    real_stop = ideogram.remote
    calls = []
    try:
        ideogram.strata_in_flight = lambda: 2
        ideogram.remote = lambda script, check=True: calls.append(script)
        assert ideogram.strata_stop(grace=0) is False
        assert calls == [], "no stop command should be sent while requests are in flight"
    finally:
        ideogram.remote = real_stop
