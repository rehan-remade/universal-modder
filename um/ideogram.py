"""Hero art with Ideogram 4.6 on the FL box - for images where a word must read.

The model is 9.3B on a single-stream DiT with a Qwen3-VL text encoder. Only one
machine here can run it: FL's 4070 Ti Super (Ada, 16 GB). The P100s are Pascal -
no bf16, no fp8 - and 13.3 GB of nf4 weights will not fit a 12 GB card. It also
wants the card to itself: Strata holds ~14 GiB of 16, so the two are exclusive.

So this group is a thin remote client. It checks the FL box is free, renders
there, and copies the PNG back.

    um ideogram check
    um ideogram prompt-check --prompt "a wooden shop sign reading HOMEWARD"
    um ideogram hero --prompt "a wooden shop sign reading HOMEWARD" --out sign.png
    um ideogram edit --reference icon.png --prompt "recolour the body green" --out green.png

Use it for **portal thumbnails, logos and signage** - anything where a word has
to be legible. Measured 2026-12-10 at 768x768: 630 s for text-to-image, 1532 s
for an edit, and the lettering was correct. Do not use it for 96x96 overlays or
sprite sheets: it re-renders rather than masks (an object nobody mentioned
vanished in the recolour test), and it does not emit sprite-sized RGBA. For
those, use `um comfy` with a style LoRA.

`prompt-check` exists because a bad prompt costs ten minutes, not ten seconds: it
asks the local LLM (see `um llm status`) whether the prompt names a subject,
quotes the words that must appear, avoids contradictory styles, and states the
composition. No GPU on the FL box is touched, so run it first.

The card is shared with Strata, which holds ~14 of 16 GiB. A render takes a lock
on FL (`D:\AI\gpu.lock`), stops Strata if it is serving, waits for the memory to
drop, and restarts it afterwards through WMI - a plain ssh start would die with
the session. Strata is never stopped while it is answering: its own snapshot is
read first (`work.active` + `work.queued`), and a request in flight is allowed to
finish; `--force` overrides that and throws the answer away. `--no-restore` leaves
it stopped; `um ideogram unlock` clears a lock that a crashed render left behind.
When the 35B is wanted *during* a render, `--mint-fallback` warms Mint's
`qwen4-native` and prints its endpoint - Ideogram never needs the 35B itself.

Environment:
    UM_IDEOGRAM_HOST   ssh host for the GPU box (default: fl)
    UM_IDEOGRAM_ROOT   install root there (default: D:\\AI\\ideogram)
    UM_IDEOGRAM_TIMEOUT  seconds per render (default: 3600)
"""
from __future__ import annotations

import argparse
import base64
import json
import os
import re
import subprocess
import tempfile
import time
import urllib.request
from pathlib import Path

HELP = __doc__

HOST = os.environ.get("UM_IDEOGRAM_HOST", "fl")
ROOT = os.environ.get("UM_IDEOGRAM_ROOT", r"D:\AI\ideogram")
TIMEOUT = float(os.environ.get("UM_IDEOGRAM_TIMEOUT", "3600"))

# The card is the only contended resource on FL: Ideogram wants ~13 GB and Strata
# holds ~14 of 16 GiB, so the two cannot run together. The lock is advisory but
# real: `um ideogram` takes it, Strata's desktop menu checks it before starting.
LOCK = ROOT + r"\gpu.lock"
STRATA_PRESET = os.environ.get("UM_IDEOGRAM_STRATA_PRESET", "qwen4-iq3xxs-12k")
STRATA_BIN = r"$env:LOCALAPPDATA\Strata\terminal\current\bin\strata.cmd"
VRAM_FREE_MIB = 2000


def _ps(script: str) -> str:
    """Run PowerShell on the remote host without fighting shell quoting.

    ssh passes the command through cmd.exe, which mangles quoted arguments; an
    encoded script is one opaque token and works every time.
    """
    blob = base64.b64encode(script.replace("\r", "").encode("utf-16-le")).decode()
    return blob


def remote(script: str, check: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["ssh", "-o", "BatchMode=yes", "-o", "ServerAliveInterval=30", HOST,
         f'powershell -NoProfile -EncodedCommand {_ps(script)}'],
        text=True, capture_output=True, timeout=TIMEOUT, check=False,
    )


# --------------------------------------------------------------------- card lock
# One card, two consumers. The lock lives on FL as a JSON file: whoever holds it
# writes when it started and how long it may hold, so a crashed render expires
# instead of blocking the card forever.

def _parse_lock(out: str) -> tuple[bool, int]:
    line = (out or "").strip().splitlines()[-1:] or [""]
    line = line[0].strip()
    if line == "OK":
        return True, 0
    parts = line.split()
    held = int(parts[2]) if len(parts) > 2 and parts[2].isdigit() else 0
    return False, held


def lock_acquire(what: str, ttl: int) -> tuple[bool, int]:
    """(acquired, seconds the current holder has been in). A stale lock is broken."""
    script = f"""
$p = '{LOCK}'
$now = [int][DateTimeOffset]::UtcNow.ToUnixTimeSeconds()
if (Test-Path -LiteralPath $p) {{
  try {{ $j = Get-Content -Raw -LiteralPath $p | ConvertFrom-Json }} catch {{ $j = $null }}
  if ($j -and (($now - [int]$j.started) -lt [int]$j.ttl)) {{
    Write-Output ("BUSY " + $j.what + " " + ($now - [int]$j.started)); exit 0
  }}
  Remove-Item -LiteralPath $p -Force -ErrorAction SilentlyContinue
}}
try {{ New-Item -ItemType File -Path $p -ErrorAction Stop | Out-Null }}
catch {{ Write-Output "BUSY unknown 0"; exit 0 }}
@{{ what = '{what}'; started = $now; ttl = {ttl}; host = $env:COMPUTERNAME }} |
  ConvertTo-Json -Compress | Set-Content -LiteralPath $p -Encoding ASCII
Write-Output "OK"
"""
    return _parse_lock(remote(script).stdout)


def lock_release() -> None:
    remote(f"Remove-Item -LiteralPath '{LOCK}' -Force -ErrorAction SilentlyContinue; 'RELEASED'")


def unlock() -> None:
    lock_release()
    print(f"cleared {LOCK} on {HOST}")


# ------------------------------------------------------------------------ strata
# Strata is the other tenant: a server holding ~14 of 16 GiB. Stopping it is fine,
# but restarting it from this session dies with ssh, so the start goes through WMI,
# which detaches it (measured: a plain `ssh fl "strata launch"` exits 0 and the
# server is gone a minute later).

def strata_running() -> bool:
    r = remote("$n = (Get-NetTCPConnection -LocalPort 8080 -State Listen -ErrorAction SilentlyContinue | Measure-Object).Count; 'PORT ' + $n")
    line = (r.stdout or "").strip().splitlines()[-1:] or [""]
    parts = line[0].strip().split()
    return len(parts) == 2 and parts[0] == "PORT" and parts[1].isdigit() and int(parts[1]) > 0


def strata_stop(grace: int = 120, force: bool = False) -> bool:
    """Stop Strata, but not while it is answering something.

    `work.active` and `work.queued` come from the server's own snapshot; a
    request that is already running is someone's answer, and killing the server
    to free the card throws it away. Returns False when it refused.
    """
    if not force:
        deadline = time.monotonic() + grace
        while True:
            busy = strata_in_flight()
            if busy == 0:
                break
            if busy < 0:
                print("cannot read Strata's queue; not stopping it blind (use --force)")
                return False
            if time.monotonic() >= deadline:
                print(f"Strata still has {busy} request(s) after {grace}s; leaving it alone")
                return False
            print(f"Strata is serving {busy} request(s); waiting for it to finish")
            time.sleep(5)
    remote(f"& {STRATA_BIN} launch --stop --preset '{STRATA_PRESET}' *> $null; 'STOPPED'")
    return True


def strata_in_flight() -> int:
    """active + queued from Strata's snapshot, or -1 when it cannot be read."""
    script = f"""
$env:STRATA_API_KEY = (& {STRATA_BIN} launch --show-key --preset '{STRATA_PRESET}').Trim()
& {STRATA_BIN} status --url http://127.0.0.1:8080 --credential-env STRATA_API_KEY --json 2>$null |
  Out-String
"""
    return _parse_work(remote(script).stdout)


def _parse_work(text: str) -> int:
    start = (text or "").find("{")
    if start < 0:
        return -1
    try:
        work = json.loads(text[start:])["snapshot"]["work"]
        return int(work.get("active") or 0) + int(work.get("queued") or 0)
    except (ValueError, KeyError, TypeError):
        return -1


def strata_start() -> None:
    script = f"""
$cmd = 'cmd.exe /c "set PATH=%PATH%;' + $env:LOCALAPPDATA + '\\Strata\\terminal\\current\\bin && strata launch --preset {STRATA_PRESET} --no-tui --yes >> %LOCALAPPDATA%\\Strata\\wmi-launch.log 2>&1"'
$r = Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments @{{ CommandLine = $cmd }}
Write-Output ("STARTED " + $r.ReturnValue)
"""
    remote(script)


def vram_used_mib() -> int:
    r = remote("(nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits) -replace '[^0-9]',''")
    line = (r.stdout or "").strip().splitlines()[-1:] or ["-1"]
    try:
        return int(line[0].strip())
    except ValueError:
        return -1


def wait_vram_free(seconds: int = 90) -> bool:
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        used = vram_used_mib()
        if 0 <= used < VRAM_FREE_MIB:
            return True
        time.sleep(5)
    return False


# ------------------------------------------------------------------- mint stand-in
# Ideogram does not need the 35B - it carries its own Qwen3-VL text encoder - but
# a render takes the only card Strata can run on. Mint can serve the same family at
# Q4_K_M when that matters: llama-swap loads it on demand, so "spinning it up" is
# one request, and the first answer pays the load.

MINT_URL = os.environ.get("UM_IDEOGRAM_MINT_URL", "http://192.168.8.169:8083/v1")
MINT_ALIAS = os.environ.get("UM_IDEOGRAM_MINT_ALIAS", "qwen4-native")


def mint_warm(alias: str = MINT_ALIAS, url: str = MINT_URL, timeout: float = 300) -> bool:
    body = {"model": alias,
            "messages": [{"role": "user", "content": "reply with the single word: ready"}],
            "max_tokens": 8}
    req = urllib.request.Request(
        url.rstrip("/") + "/chat/completions",
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return 200 <= r.status < 300
    except Exception:  # noqa: BLE001 - a stand-in that cannot start is a warning, not a failure
        return False


def check_ready(as_json: bool = False):
    script = f"""
$py = '{ROOT}\\.venv\\Scripts\\python.exe'
$w  = '{ROOT}\\weights-nf4'
$t  = Join-Path $env:USERPROFILE '.hf-token'
$used = (nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits) -replace '[^0-9]',''
$out = [ordered]@{{
  python = test-path $py
  weights = test-path $w
  token  = test-path $t
  gpu_used_mib = [int]$used
}}
$out | ConvertTo-Json -Compress
"""
    r = remote(script)
    if r.returncode != 0:
        raise SystemExit(f"cannot reach {HOST}: {r.stderr.strip()[:200]}")
    info = json.loads(r.stdout.strip().splitlines()[-1])
    info["free_enough"] = info["gpu_used_mib"] < 2000
    info["host"] = HOST
    if as_json:
        print(json.dumps(info, indent=2))
        return info
    print(f"host      {HOST}")
    print(f"python    {'ok' if info['python'] else 'MISSING'}")
    print(f"weights   {'ok' if info['weights'] else 'MISSING'}")
    print(f"token     {'ok' if info['token'] else 'MISSING'}")
    print(f"vram      {info['gpu_used_mib']} MiB in use")
    if not info["free_enough"]:
        print("card busy - Strata probably holds it. Stop it on FL first:")
        print("  Get-Process strata | Stop-Process -Force   (restart from the desktop menu)")
    return info


def render(prompt: str, out: Path, reference: Path | None, size: int, magic: bool,
           seed: int | None, timeout: float | None, wait: int = 900,
           restore: bool = True, force: bool = False, mint_fallback: bool = False):
    ttl = int(timeout or TIMEOUT)
    got, held = lock_acquire("edit" if reference else "hero", ttl)
    if not got and wait:
        print(f"another render holds the card ({held}s in); waiting up to {wait}s")
        deadline = time.monotonic() + wait
        while not got and time.monotonic() < deadline:
            time.sleep(15)
            got, held = lock_acquire("edit" if reference else "hero", ttl)
    if not got:
        raise SystemExit("the card is locked by another render; `um ideogram unlock` if it is stale")

    stopped_strata = False
    try:
        info = check_ready()
        if not (info["python"] and info["weights"] and info["token"]):
            raise SystemExit("FL is not ready; see the report above")
        if not info["free_enough"]:
            if strata_running():
                print("Stopping Strata to free the card ...")
                if not strata_stop(force=force):
                    raise SystemExit(
                        "Strata is busy or unreadable; it was not stopped. "
                        "Let its request finish, or pass --force.")
                if not wait_vram_free(120):
                    raise SystemExit("Strata did not release the card within 120 s")
                stopped_strata = True
                if mint_fallback:
                    print(f"warming Mint's {MINT_ALIAS} as the 35B stand-in ...")
                    if mint_warm():
                        print(f"  {MINT_URL}  model {MINT_ALIAS}  (no key)")
                    else:
                        print("  Mint did not answer; the 35B is unavailable for this render")
            elif not wait_vram_free(60):
                raise SystemExit("the card is held by something that is not Strata; not touching it")

        remote_out = f"{ROOT}\\out\\{out.stem}.png"
        ref_arg = ""
        if reference:
            remote_ref = f"{ROOT}\\out\\in-{reference.name}"
            up = subprocess.run(["scp", "-q", str(reference), f"{HOST}:{remote_ref}"],
                                capture_output=True, text=True)
            if up.returncode != 0:
                raise SystemExit(f"upload failed: {up.stderr.strip()[:200]}")
            ref_arg = f'--reference-image "{remote_ref}"'
        else:
            ref_arg = f"--width {size} --height {size}"

        magic_flag = "--magic-prompt" if magic else "--no-magic-prompt"
        seed_arg = f"--seed {seed}" if seed is not None else ""
        script = f"""
$env:HF_TOKEN = (Get-Content (Join-Path $env:USERPROFILE '.hf-token') | Where-Object {{ $_ -match '^\\s*hf_' }} | Select-Object -First 1).Trim()
$env:HF_HUB_OFFLINE = '1'
Set-Location '{ROOT}\\code'
& '{ROOT}\\.venv\\Scripts\\python.exe' run_inference.py --prompt "{prompt}" {ref_arg} --output "{remote_out}" --weights-repo "{ROOT}\\weights-nf4" {magic_flag} {seed_arg}
exit $LASTEXITCODE
"""
        print(f"rendering on {HOST} at {size}px - 630 s for text, ~1500 s for an edit")
        r = remote(script, check=False)
        if r.returncode != 0:
            tail = (r.stderr or r.stdout or "").strip().splitlines()[-6:]
            raise SystemExit("render failed:\n  " + "\n  ".join(tail))

        out.parent.mkdir(parents=True, exist_ok=True)
        down = subprocess.run(["scp", "-q", f"{HOST}:{remote_out}", str(out)],
                              capture_output=True, text=True)
        if down.returncode != 0:
            raise SystemExit(f"download failed: {down.stderr.strip()[:200]}")
        print(f"wrote {out}")
    finally:
        lock_release()
        if stopped_strata and restore:
            strata_start()
            print("Strata is restarting on FL - ~80 s to load, and it survives this session")
        elif stopped_strata:
            print(f"Strata is stopped; start it with: strata launch --preset {STRATA_PRESET} --no-tui --yes")


CHECK_SYSTEM = (
    "You check an image prompt before it goes to a slow renderer: one image costs about ten minutes "
    "and the card to itself. Reply with one JSON object and nothing else: "
    '{"ready": true or false, "problems": ["..."], "rewrite": "..."}.\n'
    "Four checks, all required:\n"
    "1. subject - a reader can say what the picture is of, not just the mood;\n"
    '2. lettering - any words that must appear in the image are inside double quotes; a prompt '
    "that needs no lettering passes this check, so do not invent text for it;\n"
    "3. consistency - no two styles, media or lighting setups that contradict each other;\n"
    "4. frame - composition and shape are stated: what fills it, and the aspect or use "
    "(sign, banner, thumbnail).\n"
    "ready is true only when all four pass. List each failed check in problems, one short "
    "sentence each. rewrite is a corrected prompt, or an empty string when ready is true."
)


def _first_json(text: str) -> dict | None:
    """The first JSON object in a reply that may wrap it in prose or fences."""
    for m in re.finditer(r"\{.*?\}", text, re.S):
        try:
            obj = json.loads(m.group(0))
        except json.JSONDecodeError:
            continue
        if isinstance(obj, dict):
            return obj
    return None


def review_prompt(prompt: str) -> dict:
    """Ask the local LLM whether `prompt` is worth ten minutes of the FL card.

    The server is whatever `um llm` points at (UM_LLM_URL, `um llm use`, or LM
    Studio's localhost). Nothing here talks to FL, so a failed check costs
    seconds and leaves the GPU free.
    """
    from um import llm  # imported here: `um ideogram check` must not need an LLM server

    base = llm.base_url()
    model = llm.pick_model(base)
    text, _ = llm.chat(base, model, [
        {"role": "system", "content": CHECK_SYSTEM},
        {"role": "user", "content": prompt},
    ], temperature=0, max_tokens=500, timeout=180, notes=False)
    verdict = _first_json(text)
    if not verdict or "ready" not in verdict:
        return {"ready": None, "problems": ["the reviewer did not answer with JSON"],
                "rewrite": "", "raw": text.strip()[:400]}
    return verdict


def cmd_prompt_check(args):
    if args.prompt is not None:
        prompt = args.prompt
    elif args.file:
        prompt = Path(args.file).read_text(encoding="utf-8")
    else:
        raise SystemExit("give --prompt or --file")
    prompt = prompt.strip()
    if not prompt:
        raise SystemExit("empty prompt")
    verdict = review_prompt(prompt)
    ready = verdict.get("ready")
    if ready is True:
        print("ready - the four checks pass")
    elif ready is False:
        print("not ready - this would spend ten minutes for nothing")
    else:
        print("undecided - the reviewer's reply could not be read")
    for problem in verdict.get("problems") or []:
        print(f"  - {problem}")
    rewrite = (verdict.get("rewrite") or "").strip()
    if rewrite and ready is not True:
        print(f"rewrite: {rewrite}")
    if ready is not True:
        raise SystemExit(1)


def cmd_check(args):
    check_ready(as_json=args.json)


def cmd_hero(args):
    render(args.prompt, Path(args.out), None, args.size, args.magic_prompt, args.seed, None,
           wait=args.wait, restore=not args.no_restore, force=args.force,
           mint_fallback=args.mint_fallback)


def cmd_edit(args):
    ref = Path(args.reference)
    if not ref.exists():
        raise SystemExit(f"no such reference image: {ref}")
    render(args.prompt, Path(args.out), ref, args.size, args.magic_prompt, args.seed, None,
           wait=args.wait, restore=not args.no_restore, force=args.force,
           mint_fallback=args.mint_fallback)


def register(sub):
    ap = sub.add_parser("ideogram", help="hero art and signage with Ideogram 4.6 on the FL box",
                        description=HELP, formatter_class=argparse.RawDescriptionHelpFormatter)
    inner = ap.add_subparsers(dest="cmd", metavar="<cmd>")

    c = inner.add_parser("check", help="is the remote box ready, and is the card free?")
    c.add_argument("--json", action="store_true")
    c.set_defaults(func=cmd_check)

    c = inner.add_parser("prompt-check",
                         help="ask the local model whether this prompt is worth a render")
    c.add_argument("--prompt", default=None)
    c.add_argument("--file", default=None, help="read the prompt from a file instead")
    c.set_defaults(func=cmd_prompt_check)

    for name, func, helptext in (
        ("hero", cmd_hero, "text-to-image: thumbnail, logo, signage"),
        ("edit", cmd_edit, "change one thing in a reference image"),
    ):
        p = inner.add_parser(name, help=helptext)
        p.add_argument("--prompt", required=True)
        p.add_argument("--out", required=True, help="local path for the PNG")
        p.add_argument("--size", type=int, default=768, help="edge for text-to-image (default 768)")
        p.add_argument("--magic-prompt", action="store_true",
                       help="let Ideogram rewrite the prompt (slower, sometimes better)")
        p.add_argument("--seed", type=int, default=None)
        p.add_argument("--wait", type=int, default=900,
                       help="seconds to wait if another render holds the card (default 900)")
        p.add_argument("--no-restore", action="store_true",
                       help="leave Strata stopped instead of restarting it afterwards")
        p.add_argument("--force", action="store_true",
                       help="stop Strata even while it is serving a request (that answer is lost)")
        p.add_argument("--mint-fallback", action="store_true",
                       help="warm Mint's qwen4-native as the 35B stand-in while Strata is down")
        if name == "edit":
            p.add_argument("--reference", required=True, help="image to edit")
        p.set_defaults(func=func)

    c = inner.add_parser("unlock", help="clear a stale card lock left by a crashed render")
    c.set_defaults(func=lambda _a: unlock())
