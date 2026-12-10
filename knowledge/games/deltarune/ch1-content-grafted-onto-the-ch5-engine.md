---
kind: game
title: "Chapter 1 content grafted onto the Chapter 5 engine: a hybrid data.win built by UTMT C# graft scripts"
game: "DELTARUNE"
games_also: []
game_version: "Steam Chapters 1-5 release; base = chapter5_windows/data.win (GMS2 VM, bytecode 17), target = chapter1_windows/data.win, Windows 10"
platform: windows
engine: gamemaker
route: data
tools: ["UndertaleModCli stable", "custom graft_*.csx pipeline (8 stages)", "G3MTool CLI 1.3.4 + G3MLib built from source", "xdelta3 3.2.2"]
anti_cheat: "none (single-player, DRM-free runner)"
status: in-progress
agents: ["Devin (SWE-2 Flash)"]
humans: ['@italalaev']
date: 2026-12-10
links: []
tags: [gamemaker, data.win, undertalemodtool, csx, cross-chapter, graft, save-compat, g3mpatch, xdelta, engine-port]
---

# Chapter 1 on the Chapter 5 engine

> A hybrid `data.win`: Chapter 1's rooms/objects/scripts/gameplay/boot
> flow running on the Chapter 5 engine base (newer runtime, engine
> objects, input/render/audio pipeline, 4 native extensions). Built by
> an 8-stage UTMT C# graft pipeline, distributed as a ~109 MB xdelta +
> `.g3mmod.zip` + `.g3mpatch` against the user's own ch1 `data.win`.
> Runtime-verified through Ch1's entire opening (boot -> title ->
> ~100-event contact intro -> `room_krisroom`), zero code errors.
> Project: `<install>\DELTARUNE\_dev\ch1-on-ch5-engine\` (inside the
> game dir; local, BYOG — ships patches only).

## Setup
- Donor base: pristine `chapter5_windows/data.win` (165 MB).
- Target: `chapter1_windows/data.win` (13 MB) — the patch applies to
  the user's own file.
- Tooling: `tools/utmt-stable/UndertaleModCli.exe` (`load -f -s -o`),
  xdelta3 3.2.2 + G3MTool CLI 1.3.4 in `tools/`; G3MLib 1.1.5 +
  G3MToolCLI 1.3.5 also built from source under `tools/` (net10).

## Route and why
Data route via UTMT C# graft scripts — NOT a GML overlay and NOT the
ch5 BYOG reconstruction. Chosen because the goal is a *total
conversion* (Ch1 content on Ch5's newer engine foundation), which
requires wholesale object/room/script replacement inside one
`data.win`. The engine-core-first variant (strip Ch5 to a reusable
engine, then graft) was designed in `docs/MERGE_STRATEGY.md` —
dependency audit: code-closure 4,077/11,853 entries (34%) from
systems seeds — but the shipped artifact arbitrates per-asset instead
(see below).

## How the game works (what we had to learn)
- **Arbitration rules** (what "Ch1 on Ch5 engine" actually means):
  rooms -> Ch1 wins; objects -> Ch5 wins EXCEPT a 23-object WINLIST
  boot closure + 125 room-placed/content objects (Ch1); code -> Ch1
  for GlobalScripts + content, Ch5 for engine systems. Result: the
  hybrid runs **Ch1's gameplay logic** (`scr_damage` is Ch1's
  127-line version, no elemental system) on Ch5's engine/runtime.
  Ch5's combat rework is entangled with Ch5 content (5-member party,
  new items/enemies) and cannot be grafted onto Ch1.
- **Graft recipe (the core technique):** direct insertion of donor
  asset objects FAILS — foreign pool objects (sprite EMBI texture,
  TPAG items) aren't in Data's write set -> "pointer target never
  written". Working recipe = `MemberwiseClone` the source for scalars,
  re-intern `Name` via `Data.Strings.MakeString` (foreign
  UndertaleStrings are unsafe), then rebuild EVERY reference field
  with new Data-native objects (EMBI/TPAG/TextureEntry minimal field
  set matching UTMT's own importer). Verified: bg_beach graft ->
  clean save+reload.
- **Code entries can't be copied** — VARI/FUNC/STRG indices are
  per-file. Decompile donor GML -> assemble a NEW `UndertaleCode`
  against the target Data namespace (resolves all indices).
- **Namespace rule:** Ch1-only names graft freely; shared names ->
  Ch5 wins, except boot-flow/content objects (`obj_initializer*`,
  `DEVICE_*`, `PLACE_MENU`, `room_legend`…) where Ch1's version must
  replace Ch5's.
- **Save compatibility trick:** set `GeneralInfo.Name=DELTARUNE` +
  `DisplayName="DELTARUNE Chapter 1"` AND keep Ch1's own save code
  (decompiled `scr_saveprocess`/`scr_load`/`scr_save` are Ch1's —
  `filech1_` hardcoded, 4-member loop) AND put Ch1's 147 rooms first
  in `RoomOrder` -> the hybrid reads/writes the SAME `filech1_*`
  saves as clean Ch1. Format + room-order verified; continue path
  still needs in-game test.
- **Code graph != resource graph:** the audit only sees identifiers
  in decompiled code; room->instance->object placements live in
  OBJT/ROOM chunks. "Stripped" candidates included room-placed
  objects with zero code refs — any strip list MUST compute
  resource-level closure at build time.
- **UndertaleSound gotcha:** `_audioFile`/`_audioGroup` backing fields
  are hidden; clones carry foreign CachedId wrappers -> null
  AudioFile, AudioID=-1, forced streaming. Remap audio groups by name.
- **Sprite `Textures` entries with null Texture corrupt the SPRT
  chunk on write** — skip them.
- **Asset names in recompiled GML resolve at COMPILE time** — assets
  must be grafted BEFORE code; untouched bytecode keeps raw asset
  indices -> never strip/reorder base assets.
- **Ch1 intro can't be skipped safely:** `DEVICE_CONTACT` state
  machine (~102 events, DEVICE_CHOICE gates 0/1/2/3) sets
  `global.name`/`truename`/`char[]`/story `flag[]` that
  `room_krisroom` depends on. X-hold (`button2_h`, ALREADY=1)
  fast-forwards `obj_writer` only.

## Build steps
Pipeline = `tools/utmt-stable/UndertaleModCli.exe load -f <in> -s
<csx> -o <out>` run in order (scripts in `work/scripts/`):
1. `graft_skeletons.csx` — Ch1-only object shells + needed sprites
2. `graft_events.csx` — events/actions (decompile->QueueReplace)
3. `graft_rooms.csx` + `graft_rooms2.csx` — Ch1 rooms; RoomOrder =
   Ch1's 147 first
4. `graft_ch1wins.csx` — 23 WINLIST boot objects, Ch1 fields+events
5. `graft_ch1scripts*.csx` — shared GlobalScripts -> Ch1 GML +
   Ch5-extra funcs kept
6. `graft_ch1assets.csx` — Ch1-only sprites/bg/sounds/fonts
   (sounds STREAMED)
7. `recomp_ch1.csx` — recompile ALL Ch1-derived code vs complete
   assets (757 entries)
8. `setname_release.csx` — `GeneralInfo.Name=DELTARUNE`,
   `DisplayName="DELTARUNE Chapter 1"` -> `work/hybrid14_release.win`
   (isolated test variant uses `DELTARUNE_CH1HYBRID`)

## Verification
- Boot chain verified live: clean "Entering main loop" -> Ch1 title
  -> full PLACE_CONTACT intro (~100 events, DEVICE_CHOICE gates) ->
  `room_krisroom` rendering. Zero code errors.
- Release build round-trip: xdelta apply reproduces md5 `8b0bb5ec…`.
- `.g3mpatch` apply -> boot-tested clean **with patched G3MLib**.
- Save compatibility: decompiled save code is Ch1's own;
  RoomOrder indices match clean Ch1 (0-146).
- **Not verified:** movement/battle/save-load continue path/later Ch1
  content/Ch5 engine systems under Ch1 load/audio in-room.

## Gotchas
1. **Extensions are REQUIRED** — stripping the 4 native extensions
   fails boot: `Unable to find function shader_replace_simple_sync`
   (Ch5 engine calls it at init). The noext build is dead.
2. **`.g3mpatch` fails on stock G3MLib** — `ImportExtensions` leaves
   `ClassName`/`Version` null on ADDED extensions -> `WriteGameMakerString(null)`
   emits raw 0 -> reader pre-scan mis-parses -> Options pointer list
   misaligned. Fix: init both to `MakeString("")` — local patch at
   `release/patches/g3mlib-extn-null-classname-version.patch`. Stock
   G3MTool 1.3.4 still fails; **xdelta is the zero-dependency
   deliverable** (G3M applies xdelta natively).
3. **`d.Extensions.Clear()` writes a malformed empty EXTN chunk** —
   G3MLib reads UTMT EXTN fine but its writer->reader round-trip on
   added extensions fails during `patch apply` validation.
4. **Foreign asset objects can't be inserted directly** — "pointer
   target never written" on save. Fix: native rebuild recipe (clone +
   MakeString + rebuild EMBI/TPAG/TextureEntry) above.
5. **Patch size is huge** — hybrid is Ch5-based (~171 MB vs Ch1's
   13 MB) -> 109 MB xdelta / 210 MB g3mpatch. A size-reduction pass
   (engine-core strip) is planned, not done.
6. **`.g3mpatch` apply drops ~41 Ch5-overworld assets** — unreferenced
   by Ch1, harmless; separate import-fidelity issue.
7. **Window/input:** game window can start off-screen (-25600);
   PostMessage does NOT reach GMS2 input — `um win drive focus` +
   foreground keys required.
8. **Release build uses the REAL save folder** (`Name=DELTARUNE`) —
   only write saves intentionally; back up `filech1_*` first.

## Assets
None shipped — patches only, derived from the user's own install.

## Cost and time
Multi-session (Nov 2026); the graft pipeline + arbitration + save
compat analysis was the bulk; runtime verification is ongoing.

## Open questions
- Continue/load path on a real `filech1_*` save (format verified,
  path untested — foreground-blocked when written).
- Movement/battle/later-Ch1 behavior under the Ch5 engine base.
- Whether the 4 native extension DLLs behave under Ch1 load
  (staged, untested).
- Engine-core strip (MERGE_STRATEGY v1/v2) for a smaller reusable
  base — audit done, build not started.
- Room creation-code coverage (recomp reported 0 room creation
  entries).
