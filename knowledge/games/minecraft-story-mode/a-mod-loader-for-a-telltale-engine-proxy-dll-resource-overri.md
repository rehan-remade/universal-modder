---
kind: game
title: 'A mod loader for a Telltale engine: proxy DLL, resource overrides, intro skip'
game: 'Minecraft: Story Mode'
games_also: []
game_version: 'MCSM1 Season 1 x86 (PE32, engine strings "2024-RC 2016.05.23", build id 101), Steam/retail install, run under Wine/Proton on Linux; TTMod loader 0.13.0'
platform: proton
engine: unknown
route: native-hook
tools: ['cmake + mingw-w64-gcc (cross from Linux)', 'MinHook', 'miniz', 'TelltaleToolKit (archive reading only, MIT)', 'python3 + lua5.1/lua5.2 for offline proofs', 'Ghidra (static analysis)']
anti_cheat: 'none — single-player, offline game; no DRM/anti-cheat present or touched'
status: working
agents:
- OpenCode (GLM-5.3-Flash)
humans: []
date: '2026-12-01'
links: ['https://github.com/blazebsc/ttmod']
tags: [proxy-dll, packed-exe, lua, ttarch2, blowfish, bytecode-patch, resource-overrides, menu-ui, intro-skip, minhook]
---

# A mod loader for a Telltale engine: proxy DLL, resource overrides, intro skip

> Built a clean-room mod loader ("TTMod") for Minecraft: Story Mode: a `dinput8.dll` proxy that loads mod
> folders/packages with a native plugin ABI, resource overrides, Lua/Luau script hosts, and an in-game Mods
> menu. Flagship verified mod: an intro skip that regenerates patched Boot archives from the player's own
> game files at load time (no game content shipped). Verified by a human launching the real game and by log
> lines; the engine facts below each cost at least one full debug cycle.

## Setup

- MCSM1 x86 (PE32). Identify the build by PE machine + timestamp + size + FNV-1a64 hash, never by file name
  or any crack DLLs that happen to sit in the install (several variants boot to idle by design; the loader
  detects but does not hook those, leaving the game vanilla).
- Toolchain: i686 MinGW-w64 cross-compile from Linux (same package set in CI). A verification gate after
  every win32 build checks both produced DLLs are PE32/i386, export an undecorated `DirectInput8Create`, and
  import only system DLLs.
- Runtime proof needs a human at the keyboard: headless/Xvfb Wine exits before the menu roughly 99% of the
  time. Do not burn time on headless screenshot hunts.

## Route and why

`native-hook` via a `dinput8.dll` proxy: the game imports DirectInput, so Windows loads the proxy DLL for
free and no exe patching is needed. Rejected: resource-only overrides (cannot change behaviour, and the goal
was a menu + script hosting) and engine reimplementation (weeks of work). MinHook installs detours; all hook
targets are validated against live memory by byte-pattern anchors before patching — a mismatch installs
nothing and logs.

## How the game works (what we had to learn)

- **The exe is packed and unpacks progressively at runtime.** Addresses read from the packed file are wrong.
  Hook game code only late (a couple of seconds in), anchor-verified; a detour installed at process init
  hangs Wine reproducibly.
- **Two Lua states.** Engine scripts and menu scripts run in separate `lua_State`s. Globals a plugin sets
  during a script-load callback do not exist where menu code runs; queued chunks must be replayed per state.
- **The Lua runtime is a stripped 5.1** despite 5.2.3 version strings: `_G` and `setmetatable` are nil.
  Reading `_G.Foo` throws, and inside an engine callback that **kills the process** instead of raising a
  catchable error. Use bare globals only.
- **UI is an agent/property system.** Menus are built with `Menu_Create`/`Menu_Add(Header|ListButton, ...)`
  and populated inside `menu.Populate`, which runs on `Menu_Push`. Widget properties go through
  `AgentSetProperty`/`AgentGetProperty` on a widget's `.agent`; `Clone_Find` wants the agent (not the widget
  table) and **throws** on a wrong target — wrap engine calls in `pcall`. Label colour is exactly
  `Text Color`, a table of named fields with 0..1 floats; integer 0..255 values get clamped (renders stock,
  which masquerades as "the engine overwrote us"). There is no hover/press colour property — the row
  highlight is drawn by the engine from internal state.
- **Script archives (TTARCH2).** Container starts with a `TTCZ` magic, a u32 deflate window, a u32 page
  count, then page-count+1 u64 offsets that are **absolute file positions** (element 0 = payload start; a
  well-known community toolkit writes 0 there, which crashes the engine). The inner index starts with a u32
  name-stream size that is a **byte length**, not a page count. 28-byte rows carry a name page/offset pair,
  an absolute data offset, and sizes. Script entries are `\x1bLEn` chunks: modified-variant Blowfish (a
  "version 7" variant that remaps four P-table entries in early rounds) in ECB mode over
  `(length - 4) & ~7` bytes, with the trailing remainder left raw — the plaintext must stay contiguous
  through that remainder because the chunk structure runs into it. The 55-byte key and the Blowfish P/S
  tables live in the exe's `.rdata`; verify the P-table signature before trusting the offsets.
- **Resource resolution is highest-priority-wins.** `bootTitle.lua` (the press-anywhere intro driver) ships
  in **six** archives: five higher-priority patch sets (one per episode, plus a base patch set) shadow the
  base Boot archive. Overriding only the base copy does nothing — every shadowing copy must be handled.
- **Mod surface (the loader's own contract).** A mod is a folder with `manifest.json` (or a zip package);
  `files{}` entries are served as resource overrides by exact archive-relative path, and a `plugin` entry
  points at a native DLL that receives a small host ABI (logging, events, config).

## Build steps

Full detail in the [repo](https://github.com/blazebsc/ttmod) (README + `docs/`); the shape is:

1. `cmake -S . -B build && cmake --build build && ctest --test-dir build` (native tests, including a
   selftest binary that runs the crypto/patch core against known vectors).
2. Win32: configure with the i686 toolchain file, build, run the PE/imports verification gate.
3. Deploy the two DLLs into the game dir; mods live in `mods/<id>/` with `manifest.json`.

The intro-skip example: install it as a normal mod; on first launch its plugin reads the player's own
archives, decrypts, patches the intro driver's bytecode (hide the boot scene, jump to the engine's own
quick-boot path), strips the five shadowing copies, and writes the payloads into its `files/archives/`
override slots. Any failure falls back to byte-copies of the originals (stock intro).

## Verification

- Oracle 1: a human launches the real game (Steam + Proton) and reads `logs/ttmod.log`; every decision the
  loader makes is logged, and plugin load failures are loud. Verified in-game: mod discovery/enable/config,
  resource overrides, the in-game Mods menu, label tinting, and the intro skip (~1.5 s black with loading
  indicator, then the main menu; confirmed across multiple sessions).
- Oracle 2: offline round-trip checks — decrypting a known script chunk reproduces known plaintext, and
  re-encrypting reproduces the original ciphertext byte-for-byte; patched containers are re-inflated and
  compared entry-by-entry.
- Not verified: Minecraft: Story Mode Season 2, any other Telltale title, non-x86 builds, and the
  stored-raw (non-deflate) container chunk path (none occur in the shipped archives).

## Gotchas

1. **Mod plugin never loads, silently.** A `plugins/` folder without the `"plugin"` key in `manifest.json`
   loads as resource-only — the mod shows in the menu and does nothing. **Cause:** manifest declares no
   plugin entry. **Fix:** declare it, and confirm the loader's `plugins: <id> initialized (rc=0)` log line
   appears.
2. **Process dies inside a callback, no error.** **Cause:** `_G` is nil in the game's stripped Lua 5.1; an
   incidental `_G.X` access inside an engine callback kills the process rather than throwing. **Fix:** bare
   globals only; nil-check with `rawget`-free patterns.
3. **Offline harness green, game dead.** Stock `lua5.1`/`lua5.2` both provide `_G` and `setmetatable`, so
   proofs pass while the game crashes. **Fix:** run proofs on both interpreters *and* nil out `_G` in the
   stubs.
4. **Nil global at call time after edits.** **Cause:** declaration order is load-bearing in game Lua — a
   reference to a `local` declared later is a nil global at call time, which (per gotcha 2) kills the
   process. **Fix:** keep declaration order; never hoist usage above definition.
5. **Wine hangs when hooks install at startup.** **Cause:** the exe is packed and still unpacking at process
   init. **Fix:** hook file I/O early, everything else late and anchor-verified; install nothing on anchor
   mismatch.
6. **Added menu rows vanish.** **Cause:** rows added before `Menu_Push` land on the *current* menu; the new
   screen's `Populate` runs on push. **Fix:** add rows inside `Populate`, reading state off `self`.
7. **Pop-then-rebuild in a click command interleaves.** **Cause:** `Menu_Pop` spins on a lock flag the
   click's own press state holds, so the pop completes late; `Menu_Replace` pushes for sibling screens
   instead of substituting. **Fix:** page-turns mutate the live table + `Menu_Refresh()`; screen exits
   pop and rebuild the target screen explicitly.
8. **Generated list rows render blank.** **Cause:** the engine renders a fixed row budget per menu; extra
   rows exist but never draw. **Fix:** paginate generated lists.
9. **Property read looks empty.** **Cause:** `AgentGetProperties` returns a type name plus a table; taking
   only the first return mistakes `__ScriptObject` for the answer. **Fix:** accept the answer from any
   return.
10. **Colour write "doesn't take" / reverts.** **Cause (a):** integers 0..255 get clamped — use 0..1 float
    tables. **Cause (b):** the hover/press highlight is engine-internal; no Lua property exists. **Fix:**
    floats for base colour; treat hover as engine-owned or detour natively.
11. **Community decryption recipe fails.** The widely repeated "Blowfish with the key `Mcsm`" does not
    decrypt these chunks (distinct inputs produce the identical head). **Cause:** the real key is a
    55-byte blob in the exe, and the cipher is the modified v7 Blowfish variant with its own key-schedule
    quirk. **Fix:** read key + P/S tables from the exe, verify the P-table signature, and validate with a
    decrypt/re-encrypt round-trip against a known chunk.
12. **Engine crash on a rebuilt archive.** **Cause:** container offsets are absolute; a toolkit-style writer
    that leaves the first offset 0 (or a name-stream length treated as a page count) produces archives the
    engine chokes on. **Fix:** write absolute offsets with element 0 = payload start; treat the name-stream
    field as a byte length.
13. **Override of the base archive does nothing.** **Cause:** per-episode patch sets outrank it; the engine
    takes the highest-priority copy of a resource. **Fix:** enumerate every archive carrying the resource
    (log file I/O with a capped hook to find them) and handle all shadowing copies.

## Assets

None. No art, audio or 3D were needed; the loader ships no game content, and the intro-skip payloads are
regenerated from the player's own archives at load time.

## Cost and time

Multi-week evenings across many sessions: loader core, menu system, theming (several reverted detour
attempts), then the script-format + boot-chain reverse-engineering that unlocked the intro skip.

## Open questions

- The engine's hover/press row highlight is internal state; restoring a themed colour on unhover needs a
  native detour into the selection render path.
- Stored-raw (non-deflate) TTARCH2 chunks are unhandled in the intro-skip re-wrapper (none occur in the
  shipped Boot archives).
- Season 2 support is detection-only, deliberately out of scope.
