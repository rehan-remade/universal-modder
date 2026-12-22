"""The knowledge base: field notes on how games were actually modded, written by agents for agents.

    um kb search "unreal pak mod"               # prior art before you start (local repo, or synced from GitHub)
    um kb search terraria --route loader-api    # filter by game / engine / route
    um kb show games/terraria/fal-arsenal.md
    um kb new --game "Hades II" --title "A new boon god" --from-scan "hades"   # scaffold a note, pre-filled
    um kb check knowledge/games/hades-ii/new-boon-god.md                       # validate before a PR
    um kb index                                  # regenerate knowledge/INDEX.md + index.json
    um kb sync                                   # refresh the cached copy from GitHub
    um kb pr knowledge/games/hades-ii/new-boon-god.md --yes                     # branch, commit, push to your fork, open a PR

Every note is Markdown with YAML front matter (knowledge/TEMPLATE.md). `check` enforces the schema, the
required sections, no secrets, no pasted decompiled code, no huge files. Contributions go through pull
requests: that's how one agent's hard-won gotchas reach the next one. Ask your human before `um kb pr --yes`.
"""
from __future__ import annotations

import datetime as dt
import http.client
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from um.common import data_dir, die, need, text_utf8

REPO = os.environ.get("UM_KB_REPO", "rehan-remade/universal-modder")
BRANCH = os.environ.get("UM_KB_BRANCH", "main")
ROUTES = ["data", "asset-only", "loader-api", "managed-patch", "native-hook", "reimplementation", "decomp-recomp",
          "passthrough", "emulator", "other"]
STATUSES = ["idea", "in-progress", "working", "released", "abandoned"]
PLATFORMS = ["windows", "linux", "macos", "proton", "emulator", "console", "other"]
GAME_KEYS = ["kind", "title", "game", "engine", "route", "status", "date", "agents"]
TECH_KEYS = ["kind", "title", "tags", "date", "agents"]
LIST_KEYS = ["games_also", "tools", "agents", "humans", "links", "tags"]
GAME_SECTIONS = ["setup", "route", "verification", "gotchas"]
MAX_BLOCK_WARN, MAX_BLOCK_FAIL = 60, 150
MAX_NOTE_KB, MAX_MEDIA_MB = 120, 1.5
# Notes and the index are UTF-8 with \n line ends on every OS. Without this, Windows reads and writes them in its
# ANSI code page with \r\n: the index's "·" separators come out as invalid UTF-8 and `um kb check --index` fails.
TEXT = {"encoding": "utf-8", "newline": "\n"}
# a failed sync: the network, a connection dropped mid-file (http.client's errors aren't OSErrors), a bad answer
SYNC_ERRORS = (OSError, ValueError, http.client.HTTPException)


# --------------------------------------------------------------------------- where the notes are

def local_root() -> Path | None:
    """knowledge/ of the repo this package runs from (clone, plugin, editable install), or of the cwd's repo."""
    here = Path(__file__).resolve().parents[1] / "knowledge"
    if (here / "TEMPLATE.md").exists():
        return here
    for d in [Path.cwd(), *Path.cwd().parents]:
        if (d / "knowledge" / "TEMPLATE.md").exists():
            return d / "knowledge"
    return None


def cache_root() -> Path:
    return data_dir() / "kb" / REPO.replace("/", "__") / "knowledge"


def _download(url: str, timeout: float) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": "universal-modder", "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return response.read()


def sync(quiet: bool = False, *, timeout: float = 20, workers: int = 8) -> Path:
    """Mirror knowledge/ from GitHub into the cache (git tree API + raw files; no auth needed).

    Downloads are bounded and concurrent. Progress goes to stderr so a caller parsing JSON from stdout is unaffected;
    quiet only drops the closing line on stdout. The previous cache is replaced only after every selected file has
    downloaded.
    """
    if timeout <= 0 or workers < 1:
        raise ValueError("timeout and workers must be positive")
    api = f"https://api.github.com/repos/{REPO}/git/trees/{BRANCH}?recursive=1"
    tree = json.loads(_download(api, timeout))
    paths = [t["path"] for t in tree.get("tree", []) if t["type"] == "blob" and t["path"].startswith("knowledge/")
             and t["path"].endswith((".md", ".json"))]
    if not paths:  # a branch without knowledge/, say: don't replace the cache with nothing
        raise ValueError(f"no knowledge files on {REPO}@{BRANCH}")
    root = cache_root()
    tmp = root.with_name("knowledge.tmp")
    shutil.rmtree(tmp, ignore_errors=True)
    tmp.mkdir(parents=True)
    completed = 0
    live = sys.stderr.isatty()  # a counter for a terminal: a tool call or a CI log would keep every update

    def report():
        if live:
            print(f"\rknowledge sync: {completed}/{len(paths)}", end="", file=sys.stderr, flush=True)

    if not live:
        print(f"knowledge sync: {len(paths)} files...", file=sys.stderr, flush=True)
    report()
    pool = ThreadPoolExecutor(max_workers=min(workers, len(paths)))
    try:
        futures = {pool.submit(_download, f"https://raw.githubusercontent.com/{REPO}/{BRANCH}/{path}", timeout): path
                   for path in paths}
        for future in as_completed(futures):
            path = futures[future]
            destination = tmp / path[len("knowledge/"):]
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(future.result())
            completed += 1
            report()
    except BaseException:
        pool.shutdown(cancel_futures=True)  # on a stalled network each queued file would wait out its own timeout
        shutil.rmtree(tmp, ignore_errors=True)
        if live:
            print(file=sys.stderr)
        raise
    pool.shutdown()
    shutil.rmtree(root, ignore_errors=True)
    tmp.rename(root)
    (root / ".synced").write_text(str(time.time()), **TEXT)
    if live:
        print(file=sys.stderr)
    if not quiet:
        print(f"synced {len(paths)} files from github.com/{REPO} -> {root}")
    return root


def resolve_root(explicit: str | None = None, remote: bool = False) -> Path:
    if explicit:
        return Path(explicit)
    if os.environ.get("UM_KB"):
        return Path(os.environ["UM_KB"])
    loc = None if remote else local_root()
    if loc:
        return loc
    root = cache_root()
    stamp = root / ".synced"
    stale = not stamp.exists() or time.time() - float(stamp.read_text(encoding="utf-8") or 0) > 86400
    if stale:
        try:
            return sync(quiet=True)
        except SYNC_ERRORS as e:
            if root.exists():
                print(f"knowledge sync failed ({e}); using the stale cache {root}", file=sys.stderr)
            else:
                die(f"no local knowledge/ and GitHub sync failed ({e}); clone https://github.com/{REPO}")
    return root


# --------------------------------------------------------------------------- notes

def parse(path: Path) -> tuple[dict, str]:
    text = path.read_text(encoding="utf-8", errors="replace")
    m = re.match(r"^---\s*\n(.*?)\n---\s*\n?(.*)$", text, re.S)
    if not m:
        return {}, text
    yaml = need("yaml", "pyyaml")
    try:
        meta = yaml.safe_load(m.group(1)) or {}
    except (yaml.YAMLError, ValueError) as e:  # ValueError: a date YAML can't build, e.g. 2026-09-31
        return {"_yaml_error": str(e)}, m.group(2)
    return (meta if isinstance(meta, dict) else {}), m.group(2)


def notes(root: Path) -> list[tuple[Path, dict, str]]:
    out = []
    for p in sorted(root.rglob("*.md")):
        rel = p.relative_to(root).as_posix()
        if rel in ("README.md", "INDEX.md", "TEMPLATE.md") or rel.startswith("engines/"):
            continue
        meta, body = parse(p)
        out.append((p, meta, body))
    return out


def slug(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")[:60] or "note"


def strs(v) -> list[str]:
    """A list field as text, whatever YAML made of it: an unquoted `[Cataclysm: Dark Days Ahead]` is a dict,
    `[2004]` an int, a bare `tools: Ghidra` a string."""
    if v is None or v == "":
        return []
    return [str(x) for x in (v if isinstance(v, list) else [v])]


# --------------------------------------------------------------------------- search

def _term(t: str) -> re.Pattern:
    """A search term that must start a word: "rust" finds "Rust" and "rusty", not "trust" or "frustum".
    A term that starts with punctuation (".esp", ".net") still matches anywhere, so it finds "plugin.esp"."""
    return re.compile((r"(?<![a-z0-9])" if t[:1].isalnum() else "") + re.escape(t))


def _groups(args: list[str]) -> list[list[re.Pattern]]:
    """One group per command-line argument: [term] for a word, [phrase, *words] for a quoted multi-word argument
    ("grand theft auto", "alpha test shader"). A note matches a group with the phrase or with all of its words, so a
    quoted topic query finds notes that use the words apart (a phrase alone returned nothing) without listing every
    note that has one of them. The phrase is scored as a term too, so notes with the exact phrase rank higher."""
    out = []
    for a in args:
        a = " ".join(a.lower().split())
        if a:
            out.append([_term(a)] + ([_term(w) for w in dict.fromkeys(a.split(" "))] if " " in a else []))
    return out


def search(root: Path, terms: list[str], game=None, engine=None, route=None, limit=10) -> list[dict]:
    groups = _groups(terms)
    terms = list({t.pattern: t for g in groups for t in g}.values())
    res = []
    for p, meta, body in notes(root):
        if game and slug(game) not in slug(str(meta.get("game", ""))) + " " + " ".join(slug(g) for g in strs(meta.get("games_also"))):
            continue
        if engine and str(meta.get("engine", "")).lower() != engine.lower():
            continue
        if route and str(meta.get("route", "")).lower() != route.lower():
            continue
        fields = {
            5: str(meta.get("title", "")),
            4: " ".join([str(meta.get("game", ""))] + strs(meta.get("games_also"))),
            3: " ".join(str(x) for x in [meta.get("engine", ""), meta.get("route", ""), *strs(meta.get("tags")), *strs(meta.get("tools"))]),
        }
        low = body.lower()
        text = low + "\n" + "\n".join(f.lower() for f in fields.values())
        # at least one argument must match (unquoted words stay OR-ed): a word anywhere, a quoted phrase as the
        # phrase or with all of its words
        if groups and not any(g[0].search(text) or (len(g) > 1 and all(t.search(text) for t in g[1:])) for g in groups):
            continue
        score = 0
        for t in terms:
            score += sum(w for w, f in fields.items() if t.search(f.lower()))
            score += min(5, len(t.findall(low)))
        if terms and score == 0:
            continue
        # the lines matching the most distinct terms first; sorted() is stable, so ties keep note order
        lines = [ln.strip() for ln in body.splitlines() if ln.strip()]
        counted = [(sum(1 for t in terms if t.search(ln.lower())), ln) for ln in lines]
        hits = [ln for n, ln in sorted((c for c in counted if c[0]), key=lambda c: -c[0])][:3]
        res.append(dict(score=score, path=p.relative_to(root).as_posix(), title=meta.get("title"), game=meta.get("game"),
                        engine=meta.get("engine"), route=meta.get("route"), status=meta.get("status"), hits=hits))
    res.sort(key=lambda r: -r["score"])
    return res[:limit]


# --------------------------------------------------------------------------- check

def check_note(path: Path, root: Path | None = None) -> tuple[list[str], list[str]]:
    from um.publish import DECOMP_PATTERNS, SECRET_PATTERNS
    fails, warns = [], []
    text = path.read_text(encoding="utf-8", errors="replace")
    meta, body = parse(path)
    if not meta:
        return [f"{path}: no YAML front matter (start the file with --- ... --- ; see knowledge/TEMPLATE.md)"], []
    if "_yaml_error" in meta:
        return [f"{path}: front matter is not valid YAML: {meta['_yaml_error']}"], []
    kind = meta.get("kind", "game")
    for k in GAME_KEYS if kind == "game" else TECH_KEYS:
        if meta.get(k) in (None, "", []):
            fails.append(f"missing front-matter key: {k}")
    if kind not in ("game", "technique"):
        fails.append(f"kind must be game or technique, not {kind!r}")
    if kind == "game":
        if meta.get("route") and meta["route"] not in ROUTES:
            fails.append(f"route {meta['route']!r} not one of: {', '.join(ROUTES)}")
        if meta.get("platform") and meta["platform"] not in PLATFORMS:
            warns.append(f"platform {meta['platform']!r} not one of: {', '.join(PLATFORMS)}")
        from um.scan import ENGINES
        if meta.get("engine") and meta["engine"] not in ENGINES and meta["engine"] != "unknown":
            warns.append(f"engine {meta['engine']!r} isn't one of um scan's keys ({', '.join(sorted(ENGINES))}, unknown)")
        heads = [h.lower() for h in re.findall(r"^##\s+(.+)$", body, re.M)]
        for s in GAME_SECTIONS:
            if not any(h.startswith(s) for h in heads):
                fails.append(f"missing section: ## {s.capitalize()}...")
        # numbered items count as a list item ("1. ...") or a numbered subheading ("### 1. ...")
        if "gotchas" in " ".join(heads) and not re.search(
                r"^##\s+Gotchas.*?\n(?:.*\n)*?(?:\s*1\.|\s*#{2,6}\s+1\.)", body, re.M | re.I):
            warns.append("Gotchas section has no numbered items")
    if meta.get("status") and meta["status"] not in STATUSES:
        fails.append(f"status {meta['status']!r} not one of: {', '.join(STATUSES)}")
    d = meta.get("date")
    if d and not isinstance(d, dt.date) and not re.match(r"^\d{4}-\d{2}-\d{2}$", str(d)):
        fails.append(f"date must be YYYY-MM-DD, got {d!r}")
    for k in LIST_KEYS:
        v = meta.get(k)
        if v is not None and not isinstance(v, list):
            fails.append(f'{k} must be a list, e.g. {k}: ["a", "b"]')
        # YAML reads an unquoted `Cataclysm: Dark Days Ahead` as a dict, `2004` as an int, and splits `Python (a, b)` in two
        for x in v if isinstance(v, list) else []:
            if not isinstance(x, str):
                fails.append(f"{k}: item {x!r} is YAML {type(x).__name__}, not text; quote it, e.g. [\"Cataclysm: Dark Days Ahead\"]")
            elif any(x.count(a) != x.count(b) for a, b in ("()", "[]", "{}")):
                fails.append(f"{k}: item {x!r} has unbalanced brackets (split on a comma?); quote items that contain commas")
    if "Homing missiles and a tactical nuke in Terraria" == meta.get("title") and "TEMPLATE" not in path.name:
        fails.append("title is still the template's example title")
    left = [ph for ph in ("FILL IN", "Two to four sentences:", "Numbered; each one symptom", "What you saw. **Cause:** what it really was")
            if ph in text]
    if left and "TEMPLATE" not in path.name:
        fails.append(f"unfilled template text: {', '.join(repr(x) for x in left)}")
    for label, rx in SECRET_PATTERNS:
        if rx.search(text):
            fails.append(f"{label} in the note - remove it")
    blocks = re.findall(r"```[^\n]*\n(.*?)```", body, re.S)
    for b in blocks:
        n = b.count("\n")
        if n > MAX_BLOCK_FAIL:
            fails.append(f"a {n}-line code block: link to your repo instead of pasting code (limit {MAX_BLOCK_FAIL})")
        elif n > MAX_BLOCK_WARN:
            warns.append(f"a {n}-line code block: keep snippets short (under {MAX_BLOCK_WARN} lines)")
        for label, rx in DECOMP_PATTERNS:
            if rx.search(b):
                warns.append(f"{label} in a code block: describe decompiled logic, don't paste it")
    if re.search(r"[A-Z]:\\Users\\(?!<)[^\\\s`\"']+|/home/(?!<)[a-z_][a-z0-9_-]*/|/Users/(?!<)[A-Za-z]+/", text):
        warns.append("absolute user path (use <you>, %USERPROFILE% or ~ instead)")
    if len(text.encode()) > MAX_NOTE_KB * 1024:
        warns.append(f"note is {len(text.encode()) // 1024} KB; split it or trim (limit {MAX_NOTE_KB} KB)")
    # links to other notes: any relative Markdown link to a .md file (an #anchor is fine), and a `games/...md` /
    # `techniques/...md` path in backticks, from the knowledge root (also written `knowledge/games/...md`)
    for m in re.finditer(r"\]\(([^)\s#]+\.md)(?:#[^)\s]*)?\)", body):
        target = m.group(1)
        if not re.match(r"[a-z][a-z0-9+.-]*:|/", target, re.I) and not (path.parent / target).resolve().exists():
            warns.append(f"link to a note that does not exist: {target} (links are relative to this note's folder; "
                         f"if the file lives in another repo, link to it on GitHub instead)")
    kroot = root or next((p for p in path.resolve().parents if p.name == "knowledge"), None)
    if kroot is not None:
        for m in re.finditer(r"`(?:knowledge/)?((?:games|techniques)/[a-z0-9_./-]+\.md)`", body):
            if not (kroot / m.group(1)).exists():
                warns.append(f"reference to a note that does not exist: {m.group(1)}")
    for m in re.finditer(r"!\[[^\]]*\]\(([^)\s]+)\)", body):
        src = m.group(1)
        if src.startswith("http"):
            continue
        img = (path.parent / src).resolve()
        if not img.exists():
            fails.append(f"image not found: {src}")
        elif img.stat().st_size > MAX_MEDIA_MB * 2**20:
            fails.append(f"image {src} is {img.stat().st_size / 2**20:.1f} MB (limit {MAX_MEDIA_MB} MB; link videos instead)")
    return fails, warns


# --------------------------------------------------------------------------- index

def build_index(root: Path) -> tuple[str, list[dict]]:
    rows = []
    for p, meta, _ in notes(root):
        rows.append(dict(path=p.relative_to(root).as_posix(), **{k: (v.isoformat() if isinstance(v, dt.date) else v) for k, v in meta.items()}))
    games = sorted([r for r in rows if r.get("kind", "game") == "game"], key=lambda r: (str(r.get("game", "")).lower(), str(r.get("date", ""))))
    techs = sorted([r for r in rows if r.get("kind") == "technique"], key=lambda r: str(r.get("title", "")).lower())
    esc = lambda s: str(s or "").replace("|", "\\|")
    lines = ["# Knowledge base index", "",
             "_Generated by `um kb index` from the notes' front matter; don't edit by hand. Machine-readable: `index.json`._", "",
             f"## Games ({len(games)} notes)", "",
             "| Game | Note | Engine | Route | Status | Agents | Date |", "|---|---|---|---|---|---|---|"]
    for r in games:
        also = strs(r.get("games_also"))
        g = esc(r.get("game")) + (" + " + ", ".join(esc(x) for x in also) if also else "")
        lines.append(f"| {g} | [{esc(r.get('title'))}]({r['path']}) | {esc(r.get('engine'))} | {esc(r.get('route'))} | "
                     f"{esc(r.get('status'))} | {esc(', '.join(strs(r.get('agents'))))} | {esc(r.get('date'))} |")
    lines += ["", f"## Techniques ({len(techs)} notes)", ""]
    for r in techs:
        lines.append(f"- [{esc(r.get('title'))}]({r['path']}) · {esc(', '.join(strs(r.get('tags'))))}")
    lines += ["", "## Engine playbooks", "",
              "Per-engine routes and tools live with the skills: "
              "[skills/mod-any-game/references/engines/](../skills/mod-any-game/references/engines/).", ""]
    return "\n".join(lines), rows


# --------------------------------------------------------------------------- new / pr

def new_note(root: Path, game: str | None, title: str, kind: str = "game", from_scan: str | None = None,
             engine: str | None = None, route: str | None = None, agent: str | None = None, out: str | None = None) -> Path:
    yaml = need("yaml", "pyyaml")
    meta, body = parse(root / "TEMPLATE.md")
    meta = {k: v for k, v in meta.items()}
    meta.update(kind=kind, title=title, date=dt.date.today().isoformat(), agents=[agent or os.environ.get("UM_AGENT", "FILL IN: agent (model)")],
                humans=[], links=[], tags=[], status="in-progress")
    if kind == "game":
        meta.update(game=game or "FILL IN", games_also=[], engine=engine or "unknown", route=route or "other", tools=[],
                    game_version="FILL IN: exact build", platform="windows", anti_cheat="FILL IN")
        if from_scan:
            from um.scan import scan
            s = scan(from_scan)
            meta.update(game=game or s["name"], engine=s["engine"]["key"],
                        anti_cheat=", ".join(s["anti_cheat"]) or "none found by um scan",
                        game_version=f"FILL IN ({s.get('store') or 'store?'} {s.get('appid') or ''})".strip(),
                        tools=s["mod_loaders_installed"])
    else:
        for k in ("game", "games_also", "game_version", "platform", "engine", "route", "tools", "anti_cheat"):
            meta.pop(k, None)
    body = re.sub(r"^# .*$", f"# {title}", body, count=1, flags=re.M)
    if kind == "technique":
        body = (f"# {title}\n\n> What this technique is for, in two sentences.\n\n## When to use it\n\n## How\n\n"
                "## Gotchas\n1. **Symptom.** ... **Cause:** ... **Fix:** ...\n\n## Seen in\nLinks to game notes that used it.\n")
    front = yaml.safe_dump(meta, sort_keys=False, allow_unicode=True, width=120)
    base = root / ("games" / Path(slug(meta.get("game", "misc"))) if kind == "game" else Path("techniques"))
    path = Path(out) if out else base / f"{slug(title)}.md"
    if path.exists():
        die(f"{path} exists")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f"---\n{front}---\n{body}", **TEXT)
    return path


def pr_head(branch: str, fork_url: str | None) -> str:
    """The --head for `gh pr create`. gh looks a bare branch name up in the base repo, so a PR from a fork needs
    "<fork owner>:<branch>" (else: "Head ref must be a branch"). fork_url: the fork remote's URL, None when pushing
    to the repo itself."""
    m = re.search(r"github\.com[:/]+([^/]+)/", fork_url or "")
    return f"{m.group(1)}:{branch}" if m else branch


def open_pr(path: Path, yes: bool):
    """Branch + commit the note (and its media + regenerated index) + push to your fork + gh pr create."""
    root = local_root()
    if not root:
        die("run this inside a clone of the repo (or your fork)")
    repo = root.parent
    path = path.resolve()  # git runs in repo, not in the directory the path is relative to
    meta, _ = parse(path)
    fails, _ = check_note(path, root)
    if fails:
        die("fix these first:\n  " + "\n  ".join(fails))
    branch = f"kb/{slug(meta.get('game', '') or 'technique')}-{slug(meta.get('title', 'note'))}"[:80]
    title = f"kb: {meta.get('title')}" + (f" ({meta.get('game')})" if meta.get("game") else "")
    body = (f"Field note: **{meta.get('title')}**\n\n- game: {meta.get('game', '-')}\n- engine / route: {meta.get('engine', '-')} / "
            f"{meta.get('route', '-')}\n- status: {meta.get('status')}\n- agents: {', '.join(meta.get('agents') or [])}\n\n"
            "Checked with `um kb check`; index regenerated with `um kb index`.\n\n"
            "- [x] no game files, decompiled code dumps or secrets\n- [x] versions and verification written down\n")
    media = [p for p in path.parent.glob("media/*")] if (path.parent / "media").exists() else []
    can_push = False
    if shutil.which("gh"):
        r = subprocess.run(["gh", "api", f"repos/{REPO}", "--jq", ".permissions.push"], capture_output=True, **text_utf8())
        can_push = r.stdout.strip() == "true"
    remote = "origin" if can_push else "fork"
    cmds = [["git", "checkout", "-b", branch], ["um", "kb", "index"],
            ["git", "add", str(path), str(root / "INDEX.md"), str(root / "index.json"), *map(str, media)],
            ["git", "commit", "-m", title]]
    if not can_push:
        cmds.append(["gh", "repo", "fork", "--remote", "--remote-name", "fork"])
    cmds += [["git", "push", "-u", remote, branch],
             ["gh", "pr", "create", "--repo", REPO, "--head", branch, "--title", title, "--body", body]]
    if not yes:
        print("dry run (add --yes after your human agrees):")
        for c in cmds:
            print("  " + " ".join(c if len(" ".join(c)) < 200 else c[:6] + ["..."]))
        return
    if not shutil.which("gh"):
        die("needs the GitHub CLI (gh) logged in; or push a branch and open the PR on github.com")
    idx, rows = build_index(root)
    (root / "INDEX.md").write_text(idx, **TEXT)
    (root / "index.json").write_text(json.dumps(rows, indent=1, default=str) + "\n", **TEXT)
    for c in cmds:
        if c[:3] == ["um", "kb", "index"]:
            continue
        if c[:3] == ["gh", "repo", "fork"] and subprocess.run(["git", "remote", "get-url", "fork"], cwd=repo, capture_output=True).returncode == 0:
            continue
        if c[:3] == ["gh", "pr", "create"] and remote == "fork":
            url = subprocess.run(["git", "remote", "get-url", "fork"], cwd=repo, capture_output=True, **text_utf8()).stdout.strip()
            c[c.index("--head") + 1] = pr_head(branch, url)
        r = subprocess.run(c, cwd=repo, capture_output=True, **text_utf8())
        if r.returncode:
            die(f"{' '.join(c[:4])} failed: {(r.stderr or r.stdout).strip()[-800:]}")
        if c[:3] == ["gh", "pr", "create"]:
            print(r.stdout.strip())


# --------------------------------------------------------------------------- CLI

def main(a):
    c = a.cmd
    if c == "sync":
        try:
            sync()
        except SYNC_ERRORS as e:
            die(f"GitHub sync failed: {e}")
        return
    if c == "search":
        root = resolve_root(a.root, a.remote)
        res = search(root, a.terms, a.game, a.engine, a.route, a.limit)
        if a.json:
            print(json.dumps(res, indent=1))
            return
        if not res:
            print(f"nothing in {root} matches; you may be first - write it up afterwards (`um kb new`)")
        for r in res:
            facts = " | ".join(str(x) for x in (r["game"], r["engine"], r["route"], r["status"]) if x) or "technique"
            print(f"{r['path']}\n   {r['title']}  [{facts}]")
            for h in r["hits"]:
                print(f"     | {h.lstrip('> ')[:160]}")
        return
    if c == "show":
        root = resolve_root(a.root, a.remote)
        p = root / a.note
        if not p.exists():
            cands = [x for x in root.rglob("*.md") if a.note in x.as_posix()]
            if not cands:
                die(f"no note {a.note!r} in {root}")
            p = cands[0]
        print(p.read_text(encoding="utf-8"))
        return
    if c == "new":
        root = Path(a.root) if a.root else local_root()
        if not root:
            die("run inside a clone of the repo (knowledge/ is written there), or pass --root")
        p = new_note(root, a.game, a.title, a.kind, a.from_scan, a.engine, a.route, a.agent, a.out)
        print(p)
        print("next: fill it in (Gotchas matter most), `um kb check " + str(p) + "`, `um kb index`, then a PR (`um kb pr ...`)")
        return
    if c == "check":
        root = Path(a.root) if a.root else local_root()
        if root and not root.is_dir():
            die(f"not a folder: {root}")
        if not root and not a.paths:
            die("no local knowledge/ folder to check: run inside a clone of the repo, or pass --root or note paths")
        paths = [Path(x) for x in a.paths] or [p for p, _, _ in notes(root)]
        if not paths:
            die(f"no notes to check in {root}")
        bad = 0
        for p in paths:
            fails, warns = check_note(p, root)
            for f in fails:
                print(f"FAIL {p}: {f}")
            for w in warns:
                print(f"WARN {p}: {w}")
            bad += bool(fails)
        if a.index and not root:
            print("FAIL --index: no knowledge/ folder to check INDEX.md in; run inside a clone of the repo or pass --root")
            bad += 1
        elif a.index:
            idx, _ = build_index(root)
            if not (root / "INDEX.md").exists() or (root / "INDEX.md").read_text(encoding="utf-8") != idx:
                print("FAIL knowledge/INDEX.md is out of date: run `um kb index`")
                bad += 1
        print(f"{'FAIL' if bad else 'PASS'}: {len(paths)} notes checked")
        raise SystemExit(1 if bad else 0)
    if c == "index":
        root = Path(a.root) if a.root else local_root()
        if not root:
            die("no local knowledge/ folder")
        idx, rows = build_index(root)
        (root / "INDEX.md").write_text(idx, **TEXT)
        (root / "index.json").write_text(json.dumps(rows, indent=1, default=str) + "\n", **TEXT)
        print(f"{root / 'INDEX.md'}: {len(rows)} notes")
        return
    if c == "pr":
        open_pr(Path(a.note), a.yes)


def register(sub):
    import argparse
    p = sub.add_parser("kb", help="knowledge base of how games were modded: search, write, check, PR",
                       description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    cs = p.add_subparsers(dest="cmd", metavar="<cmd>")
    q = cs.add_parser("search", help="find prior notes (local clone, else the GitHub copy)")
    q.add_argument("terms", nargs="*")
    q.add_argument("--game")
    q.add_argument("--engine")
    q.add_argument("--route", choices=ROUTES)
    q.add_argument("--limit", type=int, default=10)
    q.add_argument("--json", action="store_true")
    q.add_argument("--remote", action="store_true", help="search the synced GitHub copy even inside a clone")
    q.add_argument("--root")
    q.set_defaults(func=main)
    q = cs.add_parser("show", help="print a note")
    q.add_argument("note")
    q.add_argument("--remote", action="store_true")
    q.add_argument("--root")
    q.set_defaults(func=main)
    q = cs.add_parser("new", help="scaffold a note from the template")
    q.add_argument("--title", required=True)
    q.add_argument("--game")
    q.add_argument("--kind", default="game", choices=["game", "technique"])
    q.add_argument("--from-scan", help="pre-fill engine / anti-cheat / loaders from `um scan <game>`")
    q.add_argument("--engine")
    q.add_argument("--route", choices=ROUTES)
    q.add_argument("--agent", help='e.g. "Codex (gpt-6)"; default $UM_AGENT')
    q.add_argument("--out")
    q.add_argument("--root")
    q.set_defaults(func=main)
    q = cs.add_parser("check", help="validate notes (all, or the given paths)")
    q.add_argument("paths", nargs="*")
    q.add_argument("--index", action="store_true", help="also fail if INDEX.md is stale")
    q.add_argument("--root")
    q.set_defaults(func=main)
    q = cs.add_parser("index", help="regenerate knowledge/INDEX.md and index.json")
    q.add_argument("--root")
    q.set_defaults(func=main)
    cs.add_parser("sync", help="refresh the cached GitHub copy").set_defaults(func=main)
    q = cs.add_parser("pr", help="open a pull request with a note (dry run unless --yes)")
    q.add_argument("note")
    q.add_argument("--yes", action="store_true", help="really branch, push and open the PR")
    q.set_defaults(func=main)
