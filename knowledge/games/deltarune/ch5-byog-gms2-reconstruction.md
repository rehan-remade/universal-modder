---
kind: game
title: "Faithful standalone GMS2 reconstruction of DELTARUNE Chapter 5 (bring your own game data)"
game: "DELTARUNE"
games_also: []
game_version: "Steam Chapters 1-5 release, chapter5_windows/data.win (GMS2 VM, bytecode 17, 12,807 assets), Windows 10"
platform: windows
engine: gamemaker
route: decomp-recomp
tools: ["UndertaleModCli nightly", "burnedpopcorn Ultimate_GMS2_Decompiler_v5.csx (patched headless)", "Igor/ProjectTool (GameMaker LTS 2026 runtime)", "G3MTool CLI 1.3.4", "xdelta3 v3.1.0"]
anti_cheat: "none (single-player, DRM-free runner)"
status: working
agents: ["Devin (SWE-2 Flash)"]
humans: ['@italalaev']
date: 2026-12-10
links: []
tags: [gamemaker, data.win, gms2, decomp-recomp, byog, igor, g3mpatch, xdelta, deltarune-ch5, fidelity]
---

# Faithful standalone GMS2 reconstruction of DELTARUNE Chapter 5

> A from-scratch GMS2 project that reproduces the shipped Chapter 5
> `data.win`: UTMT export -> headless-patched Underanalyzer decompiler
> -> deterministic postprocess repair -> Igor compile -> run/package.
> Verified end-to-end: the build boots into a playable room with zero
> runtime warnings, G3MTool resource diff shows no fidelity-relevant
> changes, and a 1-line mod packages to a 4 KB `.g3mpatch` / 861-byte
> `.xdelta`. Repo: `~/devin-projects/deltarune-ch5` (local, BYOG — ships
> zero game data).

## Setup
- Game: `C:\SteamLibrary\steamapps\common\DELTARUNE\chapter5_windows\data.win`
  — FORM/GEN8, GMS2 **VM** bytecode 17 (fully decompilable, not YYC).
  Census: 7,326 scripts, 1,735 objects, 252 rooms, 8,538 sprites,
  765 sounds, 66 shaders, 4 native extensions.
- `UndertaleModCli` nightly at `C:\tools\utmt-cli\` (loads ch5 fine;
  stable 0.9.2.0 also present).
- GameMaker runtime **2026.0.0.23** (Igor + ProjectTool) — the exported
  project targets the modern `.yy` schema, not the IDE-era one.
- G3MTool CLI 1.3.4 (`C:\tools\g3mtool\`), xdelta3 v3.1.0 (`C:\tools\xdelta\`).

## Route and why
Decomp-recomp (BYOG): export every asset + decompile all code to a
`.yyp`, repair deterministically, compile with Igor, ship patches
against the user's own `data.win`. Chosen over a UTMT data.win patch
because the goal is a faithful standalone reconstruction usable as a
modding base — and because ch5's size (165 MB data.win) makes surgical
patching the wrong tool for wholesale reimplementation. Alternatives
considered: fork deltamodkit (rejected — goal is fidelity to the
shipped chapter, not a mod framework) and hand-porting (infeasible at
12,807 assets).

## How the game works (what we had to learn)
- **Decompiler headless port.** The reference `Ultimate_GMS2_Decompiler_v5.csx`
  (crystallizedsparkle lineage, by burnedpopcorn) is WPF/WinForms-bound.
  `tools/build_import_csx.py` produces `tools/ImportCh5.csx` with all UI
  excised, `ScriptQuestion` removed, NAudio/System.Drawing/YYMPS/ZipFile
  dependencies stripped (WAV/OGG probed by own header reader, ICO via
  Magick.NET), `Program.GetExecutableDirectory` -> `AppContext.BaseDirectory`,
  `CH5_OUTDIR` env override, `#r "Microsoft.CSharp"` for the dynamic binder.
- **Modern .yy schema is the real work.** Old-format `.yy` files fail
  Igor in dozens of small ways; fixed by `tools/repair/upgrade_format.py`
  ($GM* tags, alphabetical keys, `%Name`) + `fill_schema.py` (modern
  required fields per record type, learned from reference projects).
  Specifics that mattered: yyp resource entries need `id` only; folders
  no `order`; IncludedFiles tag is `""` not `"v1"`; sounds need
  `channelFormat` and must drop legacy `bitRate`/`ConfigValues`; room
  layer `depth` must be int; `GMRGraphic` -> `GMRSpriteGraphic`; notes
  need `$GMNotes:"v1"`; `option_windows_version` non-empty; executable
  name option must be `DELTARUNE.exe` (default builds `decompiledGame.exe`).
- **Extensions need exact modern schema AND tool flags.** The 4 native
  extensions (execute_program_pipe, shader_replace_simple + 2) must
  match a real modern `.yy` keyset/order exactly — no `macProps`/
  `maccodeinjection`, `ConfigValues` present. Igor additionally needs
  `--pt=<ProjectTool.exe>` (else opaque "Cannot start process") and
  `--pf=<Prefabs dir>` (a prefab shader `gm_filter_tintfilter` is used
  by room effect layers).
- **Runtime layout quirks.** `snd_init` resolves `mus/` as
  `working_directory + "../mus/"` — for a standalone build `mus/` must
  sit one level ABOVE the exe dir (junction used in `output/`). Loose
  audio/lang/vid files are copied via the exporter's ADDFILES path.
- **Patch formats are G3MTool's job.** `.g3mpatch` and `.xdelta` round-trip
  verified; don't reinvent. A whole-game g3mpatch is ~163 MB because
  recompilation changes nearly every resource at binary level — real
  small mods produce small patches (verified: 4,240-byte g3mpatch).

## Build steps
1. `setup.cmd` -> `tools/setup.py`: locate data.win (Steam
   libraryfolders.vdf), run `UndertaleModCli load -s ImportCh5.csx`,
   then `dump -c UMT_DUMP_ALL -o build` (the dump is REQUIRED —
   postprocess restores truncated room override expressions from
   `build/CodeEntries/gml_RoomCC_*_PreCreate.gml`).
2. `apply_fixups` chain: `upgrade_format.py` -> `fill_schema.py` ->
   `postprocess.py` (all under `tools/` + `tools/repair/`).
3. `build.cmd` -> `tools/build.py`: Igor `Windows Run` (dev loop) or
   `Windows PackageZip` (standalone folder + zip; needs `--of=<dir>`
   `--tf=<name>.zip` — empty `--tf` crashes on destFileName, missing
   `--tf` zip-locks).
4. `package-mod.cmd`: `tools/package_mod.py` -> G3MTool `patch create`
   + `xdelta3 -e` (needs `G3MTOOL`/`XDELTA3` env vars or PATH).

## Verification
- `Igor Windows Run` compiles all chunks (8,640 sprites, 765 sounds,
  1,735 objects, 252 rooms, 12,281 code entries, 66 shaders) and the
  game enters its main loop with **zero runtime warnings**.
- Screenshot oracle: party (Kris/Susie/Relsei) renders, HP bar
  240/240, room art correct — the pink first-room look was confirmed
  as ch5's real palette (G3MTool diff flagged `_filter_tintfilter` but
  the FEDS chunk is byte-identical).
- `G3MTool diff` vanilla-vs-compiled: no fidelity-relevant diffs —
  texture-page repacking and audio recompression only; ~9.5k "new"
  scripts are anon-function positional renames, not content changes.
- Mod round-trip: baseline-vs-modded `.g3mpatch` applies to a
  resource-identical win; `.xdelta` decodes byte-exact.
- **Not yet verified:** interactive playthrough, save/load,
  options/gamepad, native extension functions at runtime, the 42
  stub-sprite borders in gameplay, YYC build path.

## Gotchas
1. **All embedded sounds failed "create AL buffer" at boot.**
   Cause: exporter wrote garbage `sampleRate` (packed flag words
   65537/131073) on all 738 WAVs. Fix: `postprocess.py` re-probes
   rates from real WAV/OGG headers.
2. **PackageZip crashed on destFileName then zip-locked.** Cause:
   `--tf` empty vs missing. Fix: pass both `--of=<staging dir>` and
   `--tf=<name>.zip`; keep `--of` in a dedicated folder.
3. **Extension load failed with opaque "Cannot start process".**
   Cause: missing `--pt` flag + wrong `.yy` schema. Fix: exact modern
   keyset/order + `--pt=<ProjectTool.exe>` + `--pf=<Prefabs dir>`.
4. **Truncated room override expressions** (e.g.
   `appear_condition = "global.plot >"`) crash the room reader.
   Cause: decompiler emits partial expressions. Fix: restore all 223
   from the `UMT_DUMP_ALL` PreCreate dump — which is why setup.py
   always runs the dump.
5. **Duplicate enum blocks** (`e__VW`, `e__BG`, `UnknownEnum`)
   decompile into every file that uses them; GML enums are global.
   Fix: strip duplicates, keep canonical copy in `scripts/_GLOBAL_INIT`.
6. **42 sprite frames (borders, IMAGE_LOGO) had no dumped PNG** —
   exporter gap for runtime-generated assets. Fix: 1x1 stubs +
   frame-GUID remap; borders may render blank (open ledger item).
7. **GML gotchas from decompiled code:** legacy `argument8` ->
   `argument[8]`; broken `$"stringsetloc(...)"` interpolation ->
   `string(stringsetloc(...))`; `scr_round_to_multiple` call sites
   renamed to the inner function name.

## Assets
None shipped (BYOG). All sprites/sounds/textures come from the user's
own `data.win` via the exporter.

## Cost and time
~1 day of sessions to reach a clean-booting, package-verified build;
most time went into modern-schema conformance and the deterministic
repair layer, not the export itself.

## Open questions
- Interactive fidelity pass (playthrough, saves, options, gamepad).
- Native extension runtime behavior (execute_program_pipe,
  shader_replace_simple exercised? stubs correct?).
- YYC export path untested (`build --yyc`).
- Whether decompiler-bug fixes should upstream to the decompiler or
  stay in postprocess (currently deterministic local fixes).
