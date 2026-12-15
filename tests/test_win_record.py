"""Exercise the record command without a window or an audio device."""
import io
import json
from pathlib import Path
import shutil
import subprocess
from types import SimpleNamespace

import pytest

from um import cli, win


@pytest.fixture
def take(tmp_path, monkeypatch):
    monkeypatch.setattr(win, "is_wsl", lambda: False)
    monkeypatch.setattr(win, "ffmpeg_win", lambda: "ffmpeg")
    monkeypatch.setattr(win, "warn_auto_hdr", lambda exe: None)
    monkeypatch.setattr(win, "encoder", lambda: "libx264")
    monkeypatch.setattr(win, "_source", lambda *a, **k: "color=s=32x32:d=0.2")
    monkeypatch.setattr(win, "ps_exe", lambda: "powershell")
    monkeypatch.setattr(win, "tool_path", lambda name: name)
    return tmp_path / "my take"


def record(take):
    cli.main(["win", "record", "--out", str(take), "--no-audio", "--seconds", "0.001"])


@pytest.mark.parametrize("exit_code, data, previous", [
    (1, b"partial", False),
    (0, None, False),
    (0, b"", False),
    (0, None, True),
])
def test_failed_capture(take, monkeypatch, capsys, exit_code, data, previous):
    if previous:
        take.with_suffix(".mkv").write_bytes(b"old video")
        take.with_suffix(".json").write_text("old metadata")

    def capture(cmd, **kwargs):
        if data is not None:
            Path(cmd[-1]).write_bytes(data)
        return SimpleNamespace(stdin=io.BytesIO(), wait=lambda timeout: exit_code, returncode=exit_code)

    monkeypatch.setattr(win.subprocess, "Popen", capture)
    with pytest.raises(SystemExit) as exc:
        record(take)
    assert exc.value.code != 0
    out, err = capsys.readouterr()
    assert "recorded" not in out and "ffmpeg" in err.lower()
    if previous:
        assert take.with_suffix(".mkv").read_bytes() == b"old video"
        assert take.with_suffix(".json").read_text() == "old metadata"
    else:
        assert not take.with_suffix(".json").exists()
    assert list(take.parent.glob("*.mkv")) == ([take.with_suffix(".mkv")] if previous else [])


def test_failed_spawn_stops_audio(take, monkeypatch):
    calls = []

    def capture(cmd, **kwargs):
        if "-Out" not in cmd:
            raise OSError("no ffmpeg")
        Path(cmd[-1]).write_bytes(b"partial")
        return SimpleNamespace(stdout=io.StringIO("{}"), kill=lambda: calls.append("kill"),
                               wait=lambda: calls.append("wait"))

    monkeypatch.setattr(win.subprocess, "Popen", capture)
    with pytest.raises(SystemExit):
        win.Recorder(out=str(take), pid=123, title="Example").start()
    assert calls == ["kill", "wait"]
    assert not list(take.parent.glob("*.audio.raw"))


@pytest.mark.parametrize("audio", [False, True])
def test_record_success(take, monkeypatch, capsys, audio):
    def capture(cmd, **kwargs):
        sound = "-Out" in cmd
        Path(cmd[-1]).write_bytes(b"sound" if sound else b"video")
        return SimpleNamespace(stdin=io.StringIO() if sound else io.BytesIO(), stdout=io.StringIO('{"rate":48000}'),
                               wait=lambda timeout: 0, returncode=0)

    monkeypatch.setattr(win.subprocess, "Popen", capture)
    monkeypatch.setattr(win.subprocess, "run", lambda *a, **k: SimpleNamespace(returncode=0))
    take.with_suffix(".mkv").write_bytes(b"older")
    if audio:
        cli.main(["win", "record", "--out", str(take), "--pid", "123", "--seconds", "0.001"])
    else:
        record(take)
    assert "recorded" in capsys.readouterr().out
    meta = json.loads(take.with_suffix(".json").read_text())
    assert meta["video"] == str(take) + ".mkv"
    assert Path(meta["video"]).read_bytes() == b"video"
    if audio:
        assert Path(meta["audio"]).read_bytes() == b"sound"
        assert meta["rate"] == 48000 and "audio_offset_s" in meta
    else:
        assert list(meta) == ["video"]


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="needs ffmpeg")
@pytest.mark.parametrize("corrupt", [False, True])
def test_synthetic_video(take, capsys, corrupt):
    rec = win.Recorder(out=str(take), audio=False).start()
    assert rec.video.wait(timeout=20) == 0
    if corrupt:
        # Keep a Matroska container and video stream, but damage the encoded packets.
        video = Path(rec.video.args[-1])
        broken = take.parent / "broken.mkv"
        subprocess.run(["ffmpeg", "-v", "error", "-i", video, "-c", "copy", "-bsf:v", "noise=amount=1", broken],
                       check=True, timeout=20)
        broken.replace(video)
        with pytest.raises(SystemExit):
            rec.stop()
        assert "decode" in capsys.readouterr().err
        assert not take.with_suffix(".json").exists()
    else:
        assert rec.stop() == {"video": str(take) + ".mkv"}
        assert take.with_suffix(".mkv").stat().st_size > 0
