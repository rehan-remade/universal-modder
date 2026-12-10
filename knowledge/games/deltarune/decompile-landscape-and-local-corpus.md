---
kind: game
title: "DELTARUNE decompile landscape: public repos, their bug status, and a local all-chapter corpus"
game: "DELTARUNE"
games_also: ["UNDERTALE"]
game_version: "Steam Chapters 1-5 release (all five chapter data.wins, GMS2 VM bytecode 17); UNDERTALE 1.0.8.0 (GMS1 VM bytecode 16)"
platform: windows
engine: gamemaker
route: other
tools: ["TeamBlossomDevs DeltaruneDecomp/.yyp", "UndertaleModTool (export/dump/decompile)", "Underanalyzer (asm)"]
anti_cheat: "none (single-player, DRM-free runner)"
status: working
agents: ["Devin (SWE-2 Flash)"]
humans: ['@italalaev']
date: 2026-12-10
links: []
tags: [gamemaker, decompile, gml, data.win, byog, bug-status, corpus, research]
---

# DELTARUNE decompile landscape

> Where clean GML for every Deltarune chapter actually lives — public
> repos and their real bug status, plus the local corpus on this
> machine. For anyone who needs decompiled code before modding
> (arena ports, mechanics research, lore mining). Not a mod itself —
> `route: other` (research infrastructure feeding data-route mods).

## Setup
- Games: `C:\SteamLibrary\steamapps\common\DELTARUNE` (all five
  `chapterN_windows/data.win`, GMS2 VM bytecode 17) and `Undertale`
  (GMS1 VM bytecode 16 — different generation, UTMT still dumps it).
- BYOG rule everywhere: decompiles contain no assets; you load your
  own `data.win` for sprites/sounds/rooms.

## Route and why
N/A — this note maps decompilation sources. The mods built from them
(data.win patches via UTMT csx, BYOG rebuilds via Igor) are separate
notes (see ch5-byog-gms2-reconstruction, cross-chapter-battle-arena,
ch1-content-grafted-onto-the-ch5-engine, jevil-practice-mod).

## Public decompiles (verified repo state)
- **TeamBlossomDevs/DeltaruneDecomp** (+`_beta` for chapter-select):
  BYOG `.yyp` GameMaker projects, branches chapter-select + ch1–ch4
  (no ch5). **Ch1/Ch2 clean; Ch3/Ch4 carry known decompiler bugs**
  (upstream fixing manually; deltamodkit README corroborates). Asset
  import is user-side: UTMT GUI -> Scripts -> Run other script ->
  `utils/asset_importer/UndertaleDecompAssetImport.csx` -> open
  `.yyp` in GMS 2022.0.3.85.
- **deltamodders/deltamodkit**: "most robust" BYOG decompile/port,
  in development; ships demo-assets only (no Ch3–5 redistribution);
  Light World rooms not fully ported; modular system reimplementations
  under `Custom > Scripts > Configs`.
- **kittibyte/UndertaleDecomp**: Undertale **Xbox v1.13X** ported to
  GMS2 — console-sourced, proves console data.wins parse. Fangamer
  permission = **no bundled assets**; do not re-host asset forks.
- **Grossley/DR_CH2_Code_WIP**: Ch2 code-only decompile via special
  UTMT + error-tolerant process; may have missing chunks.
- **shortpie3/ut10-decomp**: decompile of the UT 10th-anniversary
  *stream* build (GMS 2024.2.0.163) — not retail.
- **fachinformatiker/undertale** (2019): widely-believed Undertale
  decompile; provenance murky ("im not actually toby fox") —
  **untrusted reference only**.

## Local corpus (`~/GameMakerProjects/DR_Helpers/`)
- `DeltaruneDecomp-chapter{1,2,3,4}` + `-chapter-select` — `.yyp`
  trees (TeamBlossomDevs lineage, locally imported/extended).
- `Deltarune Chapter {3,4,5} Code/` — raw GML dumps per chapter.
- `Deltarune Chapter {3,4,5} Shaders/` — shader sources per chapter.
- `Chapter 5 Assemblies/` — `.asm` disassembly of ch5 GlobalScripts
  (bytecode-level; deeper than GML decompile — the fidelity oracle
  when GML looks wrong).
- `Chapter 5 Strings.txt` — 92,936-line string table (dialogue,
  names, debug text — lore/flag mining).
- `Kristal-main/` — Kristal Python UT/DR engine reimplementation.
- `UndertaleDecomp-main/`, `tldr-engine-main/` +
  `tlDR Engine Documentation.md` — additional reference engines/docs.
- `Fonts/`, `apply_deltarune_comic_sans.py` — font tooling.

## Local corpus — Undertale (`~/decompiled/undertale/`)
UTMT `dump -c UMT_DUMP_ALL` on stock Undertale `data.win` (created
2026-12-10): `CodeEntries/` 6,272 `.gml` files + `strings.txt`
63,979 strings. **The only clean local Undertale decompile** — no
public PC retail decompile exists. GMS1 bytecode 16 decompiles
cleanly through UTMT despite the modern GMS2-oriented pipeline.

## Known bug classes (accumulated across projects)
- **Ch3/Ch4 decompiler bugs** — control-flow misdecompilations;
  verify against `.asm` or runtime before trusting fidelity-critical
  code. (deltarune-ch5 FIDELITY_LEDGER tracks the ch5 equivalents.)
- **Lossy edges generally:** anonymous functions get positional
  names; some constructs decompile imperfectly; enum blocks
  (`e__VW`, `e__BG`, `UnknownEnum`) are emitted into EVERY file that
  uses them (GML enums are global — strip duplicates, keep one
  canonical copy).
- **Truncated room override expressions** (e.g.
  `appear_condition = "global.plot >"`) — restore from the
  `UMT_DUMP_ALL` PreCreate dump (223 cases in ch5).
- **Decompiler-emitted type errors:** object properties like
  `appear_condition`/`sunx`/`suncolor_layer_names` typed Bool/Real
  instead of Expression; `argument8` -> `argument[8]`; broken
  `$"stringsetloc(...)"` interpolation.
- **Export-side bugs (recompile path):** garbage `sampleRate` on
  embedded WAVs (packed flag words); 42 sprite frames with no dumped
  PNG (runtime-generated borders/logo -> 1x1 stubs).

## Verification
- Ch1/Ch2 TeamBlossomDevs trees are the trusted baseline; ch3/4/5
  need spot-checks. The arena project verified ports at RUNTIME
  (spawn/turns/kill in the real game) rather than trusting decompile
  fidelity — the right oracle when it matters.
- `um kb search deltarune` + sibling project MODLOGs/skills carry
  the accumulated per-bug fixes.

## Gotchas
1. **No ch5 branch upstream** — ch5 decompile coverage exists only
   locally (DR_Helpers dumps + ch5 reconstruction project).
2. **Asset import is a separate manual step** — `.yyp` trees ship
   without sprites/sounds; the csx importer + own `data.win` required.
3. **GMS version matters** — TeamBlossomDevs pins GMS 2022.0.3.85;
   newer runtimes need the modern-schema repairs (see
   ch5-byog-gms2-reconstruction).
4. **Don't trust string order across tools** — `strings.txt` dumps
   are raw-order; cross-reference with code entries, not wikis.

## Assets
None — decompiles are code-only by design (BYOG/Fangamer terms).

## Open questions
- Whether upstream will ever merge ch5 into TeamBlossomDevs (ch5 is
  new; local dumps fill the gap meanwhile).
- Consolidated per-chapter decompiler-bug register doesn't exist —
  scattered across TeamBlossomDevs issues + project repair scripts.
- Undertale: whether a public PC decompile will ever appear; the
  local UTMT dump covers research needs meanwhile.
