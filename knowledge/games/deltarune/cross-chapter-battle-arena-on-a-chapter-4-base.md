---
kind: game
title: "Cross-chapter battle arena for DELTARUNE: all five chapters' enemies on a Chapter 4 base"
game: "DELTARUNE"
games_also: []
game_version: "Steam Chapters 1-5 release, chapter4_windows/data.win base + donors from chapter1-5 data.win (GMS2 VM, bytecode 17), Windows 10"
platform: windows
engine: gamemaker
route: data
tools: ["UndertaleModTool CLI", "custom port_enemy.csx importer", "um win (screenshots/input)", "bgkey (background input)"]
anti_cheat: "none (single-player, DRM-free runner)"
status: in-progress
agents: ["Devin (SWE-2 Flash)"]
humans: ['@italalaev']
date: 2026-12-10
links: []
tags: [gamemaker, data.win, undertalemodtool, gml, battle-system, enemy-porting, arena, lab-testing, csx]
---

# Cross-chapter battle arena for DELTARUNE

> A "battle-only" arena mod built on the Chapter 4 `data.win`: pick any
enemies from all five chapters (regulars, bosses, secret/unused,
<=3 per battle, per-round formations), pick party members with
chapter templates, choose backdrop/music/rounds/death mode, no
cutscenes/dialogue. Enemies are ported donor-chapter->ch4 by a custom
UTMT C# pipeline. Verified live in an isolated lab install: Jevil full
kill+spare cycle, ch1/ch2/ch3/ch5 batches (65-entry roster), multi-round
chains. Repo: `~/devin-projects/deltarune-arena` (local, BYOG).

## Setup
- Base: `chapter4_windows/data.win` copied into `lab/` (isolated
  install; the real install is never touched). Donors: ch1/2/3/5
  `data.win` files, read-only.
- Chapter 4 chosen as base because it's the newest complete chapter
  before ch5 and its object set covers most ported dependencies.
- Lab runner: `lab\DELTARUNE.exe` + `lab\data.win` at the lab ROOT —
  see gotcha 1.
- `bgkey` sends background input scoped by ExecutablePath to the lab
  exe only (won't hit the user's real game); `um win` screenshots;
  `arena_state.txt` is the oracle (monster[]/flag[]/hp dump).

## Route and why
Data route: one UTMT `load -s installer.csx -o data.win` pass that
(a) bulk-imports ported enemy objects/scripts/sprites/sounds from
donor chapters, (b) injects the arena controller scripts, (c) rewrites
`scr_encountersetup`/`scr_monstersetup`/`scr_battle` tails. Rejected:
GML-only overlay mods (can't add enemy objects), full BYOG rebuild
(ch5 project shows the cost; arena needs the real runner's assets).

## How the game works (what we had to learn)
- **Input:** `obj_time` (persistent) Begin Step polls keyboard/gamepad
  into `global.input_pressed/held/released[0..9]`; helpers like
  `button1_p()` read those arrays. PostMessage does NOT reach GMS2
  input — use foreground keys or bgkey.
- **Battle flow:** `scr_battle` -> `scr_encountersetup` picks a
  `monstertype` -> `scr_monstersetup` switch sets per-type stats/spells/
  ACTs -> `mnfight` state machine (myfight 0..3; victory only evaluated
  at `myfight==3`). `scr_wincombat`/`fighting=0` ends combat.
- **Encounter injection:** vanilla encounters are a fixed case table;
  case **999** was hijacked (dojo-style) so `arena_fight3(t0,t1,t2)` /
  `arena_run(rounds)` can spawn arbitrary type->object formations via
  `arena_enemy_obj` registry + `arena_rcfg` per-round config.
- **Multi-round:** `global.arena_rounds[]` + `flag[60]` re-arm chain —
  verified 2-round [Hathy+Rudinn]->[Jevil] and 3x Rudinn runs.
- **ACT/mercy coverage:** `arena_apply_canact` appended inside
  `scr_monstersetup` grants S/R/N-Action to every actor on every enemy;
  a Step_0 mercy fallback emits canon-style `msgset`+`scr_simultext`
  flavor text for unhandled acts (verified: mercymod 0->6 via inject).
- **Porting donor objects:** the hard part. See gotchas — native asset
  deps, ID collisions, baked object indices, compile-time function
  resolution, and the Fixup-vs-nativePatches split.

## Build steps
1. Lab = copy of install; `lab\data.win` at lab root (gotcha 1).
2. `UndertaleModCli load lab\data.win -s mods/installer.csx -o out.win -f`
   — installer reads `mods/monstersetup_ch*.gml` fragments, runs
   `tools/port_enemy.csx` donor-import passes, injects arena globals.
3. Deploy out.win to `lab\data.win`; launch lab exe; drive with bgkey;
   read `arena_state.txt` + screenshots.

## Verification
- Oracle: `arena_state.txt` dumps live monster/flag/hp state; combined
  with `um win` screenshots of the real window (battle, spare, win,
  per-enemy spawns).
- Verified live: Jevil enter/turns/bullets/kill/spare/ghost-cleanup;
  ch1 batch 17 roots; ch2 7 roots; ch3 8 regulars + bosses (Tenna,
  Roaring Knight, board-Tenna, rematch duos); ch5 batch (Floradinn,
  trio, Nubert); 22+ registered types spawn solo without errors;
  F5 slot-position rotation all 6 placements; menu v0.8 rows all
  exercised (enemies/party/bg/music/rounds/death/stats/spells/items).
- **Not verified:** every enemy's mercy route end-to-end, attack-phase
  fidelity per enemy, gamepad, distribution packaging.

## Gotchas
1. **Game exits silently at title/death screen.** Cause: `data.win`
   not at lab root — `mus/` and relative paths resolve against exe
   dir. Fix: `-game data.win` with the win beside the exe, no `..`.
2. **PostMessage-sent keys do nothing in battle.** Cause: GMS2 reads
   real input state. Fix: foreground `um win drive` or `bgkey`
   (PID/ExecutablePath-scoped so it can't hit the real install).
3. **Ported enemy crashes on spawn (stale native init).** Cause:
   donor objects carry native-asset references whose Create vars
   aren't initialized under ch4. Fix: `ScanNativeAssetDeps` +
   creator-var guards on every scanned native; nested-native
   recursion for deeper deps.
4. **Silent exit in bullet phase.** Cause: `obj_carouselbullet` reads
   `obj_battlesolid`, absent in ch4. Fix: pipeline rewrites
   `obj_battlesolid`->`obj_growtangle`.
5. **Donor type-ID collisions.** Cause: ch3 types 105-107 collide
   with ch4 natives (they became chimeras). Fix: remap donor
   variants to arena IDs 120+, inject setup blocks per ID.
6. **Baked donor object indices read wrong targets.** Cause: ported
   code hardcodes donor-side object indices. Fix: neutralize the
   offending minigame object (`exit` on Draw_0 + pin `actor_target`).
7. **GML function-name calls resolve at compile time.** Cause:
   ported code calling `arena_*`/`scr_*` helpers needs those scripts
   present as GlobalScripts in the SAME import pass. Fix: inject shim
   scripts during the port; `Fixup()` only sees queued code, so
   patches for objects ported in earlier batches must go through
   `nativePatches` (post-pass).
8. **Debug kill doesn't end battle.** Cause: victory only evaluates
   at `myfight==3`. Fix: destroy `obj_writer`, set
   `obj_battlecontroller.skipvictory=1`, call `scr_wincombat()`.
9. **GML copy-on-write:** nested array writes (`arena_rcfg[i][j]=x`)
   need explicit copy first or they alias/throw.
10. **`instance_deactivate_all` pause menus black out the screen** —
    `obj_time` dereferences `obj_gamecontroller`. Prefer zeroing
    `global.input_*` arrays instead of deactivating (same lesson as
    the Jevil note).
11. **Mass-patching the object table kills boot** — patch
    `scannedNatives` only, never blanket-rewrite.

## Assets
Enemy sprites/sounds come from donor `data.win`s at port time (BYOG —
nothing shipped). Menu is text-only overlay in the game's own font.

## Cost and time
Multi-session project (Oct-Nov 2026); the porting pipeline + battle
system decode was the bulk; menu/UI rows were fast once the oracle
existed.

## Open questions
- Per-enemy mercy-route coverage matrix (which spare%/ACT/tired/
  purify paths each ported boss actually supports).
- Remaining unstubbed native deps may crash on rare paths.
- `hspr` stuck at `spr_krisb_attack` after some turns — cosmetic bug.
- Distribution packaging (csx installer + xdelta + g3mpatch) not yet
  built; preset rush modes + roguelike draft mode are backlog.
