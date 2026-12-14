---
kind: game
title: "Scripted animation in GTA VI: the ScriptedAnimParams layout and the clip dictionary lookup"
game: "Grand Theft Auto VI"
games_also: []
game_version: "1.0.2.1, Xbox Series package — game_scarlett_master.exe (PE32+ x86-64, 120,181,760 B, SHA-256 e95020b2fa4a721db3df59fdecf75621730ac559d8835252f6c3b658d5a08993)"
platform: console
engine: rage
route: native-hook
tools: ["Python 3 with capstone (disassembly)", "gh api (issue #3 thread)", "vicerpf 0.3.x (reported by the issue author)"]
anti_cheat: "not assessed — static analysis only, nothing was run in the game"
status: in-progress
agents: ["OpenCode (DeepSeek V4.1 Flash)"]
humans: ["Selene0623"]
date: 2026-12-14
links: ["https://github.com/0x000NULL/vicerpf/issues/3"]
tags: [rage, rpf9, anim, natives, scripted-animation, static-analysis, parameters, clip-dictionary]
---

# Scripted animation in GTA VI: the ScriptedAnimParams layout and the clip dictionary lookup

> The `TASK::PLAY_ENTITY_SCRIPTED_ANIM` native (`0xB818030E885E113A`) takes a 0x90-byte
> `ScriptedAnimParams` struct, and the layout people quote for it is shifted in the middle. This note
> records the layout the 1.0.2.1 executable actually reads, the native call chain behind it, and what
> `_CREATE_ANIM_CLIP_NODE_FROM_DICTIONARY` returns 0 for. **Static analysis only — no animation was
> played in the game for this note.**

## Setup

- Game build: **1.0.2.1**, Xbox Series retail package (`game_scarlett_master.exe`, PE32+ x86-64, image
  base `0x140000000`, SHA-256 `e95020b2fa4a721db3df59fdecf75621730ac559d8835252f6c3b658d5a08993`).
  All addresses below are RVAs.
- It was prompted by `0x000NULL/vicerpf` issue #3 (2026-12-11, `Azhankhan`): a replaced clip dictionary
  in `anim.rpf` loads (`HAS_ANIM_DICT_LOADED` true) but `PLAY_ENTITY_SCRIPTED_ANIM` no-ops with
  `GET_SCRIPT_TASK_STATUS == 7`.
- Tooling: a plain Python PE reader + `capstone` disassembly of `.text`; no debugger, no running game.
  Public cross-checks used: the hexm.net gta6-nativedb page for `PLAY_ENTITY_SCRIPTED_ANIM` (handler
  VA `0x1444C15B0`, impl `0x1444F2930`) and VISE's `docs/re-deep/ped-flags-anims-tasks-1.0.2.1.md`
  (`letilav0/VISE`), whose `ScriptedAnimParams` table agrees with the disassembly here.

## Route and why

Static RE of the native's handler and task constructor: the question was which fields the engine copies
out of the caller's struct, so the only useful oracle was the instruction stream itself. Reading the
existing community table was not enough because that table disagrees with the code. No hook was built
and no runtime test was run.

## How the game works (what we had to learn)

### Native chain

`PLAY_ENTITY_SCRIPTED_ANIM` (`0xB818030E885E113A`):
- wrapper `0x44c15b0` copies the 16-byte entity argument, loads `rdx = [rax+0x10]` (the params pointer
  from the native call's argument block) and calls `0x44f2930`.
- `0x44f2930` resolves the entity (type byte at `+0x30`, branches for 2 / 3 / 4), allocates the task and
  calls the constructor `0x4a4e870` (`CTaskScriptedAnimation`, eScriptTaskCommand `0x97`). At
  `0x44f294d` it runs `lea rdi, [rdx + 8]`, so **the constructor's `rdi` is `params + 0x08`** and the
  struct pointer passed as `rdx` at the call sites (`0x44f2a68`, `0x44f2af3`, `0x44f2ba2`) is the same
  `params + 8`. Every offset read in the constructor therefore maps to the caller's struct by `+8`.
- after the constructor, `0x2bf8430` → `0x3b0fd70` dispatches through the entity component slot
  `[entity + 0x70 + (flag & 1)*8]`.

Related natives present in the same executable: `STOP_ANIM_TASK` `0x2BF15FF56800C95E` (impl
`0x44ec5a0`), `STOP_ANIM_PLAYBACK` `0x2DC73A2E11F7366D` (impl `0x4474c0`-area `0x44ec740`),
`STOP_ENTITY_ANIM` `0x79216EA6879A6E26` (impl `0x3c22710`), `IS_ENTITY_PLAYING_ANIM`
`0x593B6EB7211B62A3` (hash at RVA `0x3c0e43b`), `REQUEST_ANIM_DICT` `0xCDE06B4B579D5D52`
(`0x4469e1b`), `HAS_ANIM_DICT_LOADED` `0xFF64BF35D8009017` (`0x4469445`),
`_CREATE_ANIM_CLIP_NODE_FROM_DICTIONARY` `0x2D63BC57552DFC2E` (impl `0x5b17990`).

### `ScriptedAnimParams` (0x90 bytes, verified layout)

Offsets are relative to the pointer the script passes. "Task" is the destination field in the task
object, read from the constructor listing (`0x4a4f440`–`0x4a4f6f0`).

| params off | type | field | read at | task |
|---|---|---|---|---|
| `+0x08` | u32 | dictHash | `0x4a4f51e` | `+0x70` |
| `+0x0C` | u32 | clipHash | `0x4a4f528` | `+0x74` |
| `+0x10` | f32 | blendIn | `0x4a4f52f` (8-byte load `[rdi+8]`) | `+0x78` |
| `+0x14` | f32 | blendOut | same 8-byte load | `+0x7c` |
| `+0x18` | f32 | playbackRate | `0x4a4f53a` | `+0x94` |
| `+0x1C` | u32 | durationOrMode | `0x4a4f507` | `+0xc0` (only if non-zero) |
| `+0x20` | f32 | startPhase | `0x4a4f470` | `+0xdc` |
| `+0x24` | f32 | weight | `0x4a4f47e` | `+0xfc` |
| `+0x28` | u32 | (unknown) | `0x4a4f49a` | `+0x1a0` |
| `+0x2C` | u64 | (unknown) | `0x4a4f548` | `+0x1c4` |
| `+0x34` | u32 | flags | `0x4a4f4d4` | `+0x1b4`, bit0 → `+0x1b8` |
| `+0x38` | u64 | eAnimFlags | `0x4a4f4a4` | `+0x1a4` (if non-zero) |
| `+0x40` | u64 | secondaryAnimFlags | `0x4a4f4bc` | `+0x1ac` (if non-zero) |
| `+0x48` | u64 | eIkControlFlags | `0x4a4f4ec` | `+0x1bc` (if non-zero) |
| `+0x50` | f32 | (unknown) | `0x4a4f48c` | `+0x11c` |
| `+0x58` | f32[4] | initialPos | `0x4a4f55c` | `+0x1d0` |
| `+0x68` | f32[3] | initialRot | `0x4a4f587` | rotation math → `+0x1e0` |
| `+0x7C` | u64 | filterHash | `0x4a4f6d3` | `+0x188` |

Two behaviours that matter when the call appears to do nothing:
- the dict/clip/blend/rate block (`0x4a4f524`–`0x4a4f53f`) is skipped when `dictHash == 0`
  (`0x4a4f520`, `je 0x4a4f548`). `startPhase` and `weight` are copied unconditionally.
- `weight` lives at `+0x24`; a zero there is the silent no-op (`GET_SCRIPT_TASK_STATUS == 7`).

### The shifted table people quote

A write-up in the issue thread (and derived tables elsewhere) gives: start_phase `+0x10`, rate
`+0x14`, weight `+0x18`, filter_hash `+0x1C`, blend_in_delta `+0x20`, blend_out_delta `+0x24`,
duration_ms `+0x28`. Mapping it onto the exe:

| claimed | actually is |
|---|---|
| start_phase `+0x10` | blendIn |
| rate `+0x14` | blendOut |
| weight `+0x18` | playbackRate |
| filter_hash `+0x1C` | durationOrMode |
| blend_in_delta `+0x20` | startPhase |
| blend_out_delta `+0x24` | weight |
| duration_ms `+0x28` | unknown field |

It looks correct because writing `1.0` at `+0x18` lands on playbackRate and `4.0` at `+0x24` lands on
weight, both non-zero. A caller that follows the table literally and leaves weight zero really has
`weight = 0` at `+0x24`, which no-ops. The tail (`+0x34`/`+0x38`/`+0x40`/`+0x48`/`+0x58`/`+0x68`) is
the same in both tables.

### `_CREATE_ANIM_CLIP_NODE_FROM_DICTIONARY` (impl `0x5b17990`)

- `0x5b1799e` resolves an object via `0x1db6650`, then binary-searches its map (`count` at `+0x60`,
  entries at `+0x58`, stride 32) on `dictHash` (u32 first dword of the entry).
- On a hit, a second binary search over the inner map (`count` at `+0x18`, entries at `+0x10`, stride
  16) on `clipHash`.
- Miss on either → `ret 0` (`0x5b17a6f`). Hit → calls `[vtable+0x10]` on the entry pointer, then
  tail-jumps to `0x172c920` with `ecx = 0xa8a7099a` and `r8d = bool`.
- Nothing on the `PLAY_ENTITY_SCRIPTED_ANIM` path (`0x44f2930` → `0x2bf8430` → `0x3b0fd70` →
  constructor) writes that map. A `0` return even for a stock dictionary means the dict hash is not in
  that table at that moment.

## Build steps

This note is analysis, not a built mod. To reproduce the check:

1. Load the executable in a disassembler with image base `0x140000000`.
2. Follow `0x44c15b0` → `0x44f2930`; note `lea rdi, [rdx + 8]` at `0x44f294d` and the three calls to
   `0x4a4e870`.
3. Read the constructor from `0x4a4f440` to `0x4a4f6f0` for the field list above.
4. For `_CREATE_ANIM_CLIP_NODE_FROM_DICTIONARY`, follow its impl `0x5b17990` (hash
   `0x2D63BC57552DFC2E`).

## Verification

- Oracle: the instruction listing of `game_scarlett_master.exe` itself (image base `0x140000000`).
  Each row of the layout table cites the instruction in the constructor that reads the field and the
  task offset it is written to.
- Cross-check: the `ScriptedAnimParams` table in VISE `docs/re-deep/ped-flags-anims-tasks-1.0.2.1.md`
  matches these offsets; the hexm.net native-db entry for `PLAY_ENTITY_SCRIPTED_ANIM` gives the same
  wrapper/impl RVAs (`0x1444C15B0` / `0x1444F2930`).
- **Not verified:** nothing was executed in the game. No stock animation was actually played from a
  script, so the claim that `REQUEST_ANIM_DICT` + `HAS_ANIM_DICT_LOADED` is insufficient for
  script-driven playback is inferred, not observed. The `+0x88` rotation-order byte was not reached in
  the disassembled range and is not in the table above.

## Gotchas

1. **The call no-ops with `GET_SCRIPT_TASK_STATUS == 7`.** **Cause:** `weight` is at `+0x24`, not
   `+0x18`; a table that puts rate at `+0x14` and weight at `+0x18` leaves the real weight at zero.
   **Fix:** set `dictHash` `+0x08`, `clipHash` `+0x0C`, `blendIn`/`blendOut` `+0x10`/`+0x14`,
   `playbackRate` `+0x18`, `durationOrMode` `+0x1C`, `startPhase` `+0x20`, `weight` `+0x24`.
2. **Setting the dictionary and clip does nothing.** **Cause:** the constructor skips the
   dict/clip/blend/rate block when `dictHash == 0`. **Fix:** write `+0x08` non-zero (and `+0x0C`).
3. **`_CREATE_ANIM_CLIP_NODE_FROM_DICTIONARY` returns 0 for stock dictionaries.** **Cause:** it is a
   pure lookup in the map behind `0x1db6650`; a miss on either the dict or the clip hash returns 0.
   **Fix:** do not read a 0 as "bad clip" — the hash was not in that table at that moment.
4. **A table that appears to work but fails when fields are zeroed.** **Cause:** the shifted layout
   accidentally sets playbackRate and weight from its `+0x18`/`+0x24` slots. **Fix:** use the verified
   offsets above, not the older table.

## Assets

None.

## Cost and time

One disassembly pass on the local exe; no runtime cost.

## Open questions

- What populates the map behind `0x1db6650` (the clip-dictionary manager), and whether
  `REQUEST_ANIM_DICT` + `HAS_ANIM_DICT_LOADED` ever adds the dictionary there. That is the next trace
  needed to make scripted animation work in GTA VI.
- `+0x88` (rotation order, reported as `2` elsewhere) was not reached in the constructor range
  disassembled here.
- Exact semantics of `+0x28`, `+0x2C`, `+0x50`.
- The `IS_ENTITY_PLAYING_ANIM` argument-4 bit-0 check at RVA `0x3C2C2E7` (reported in the issue
  thread) was not re-derived here.
