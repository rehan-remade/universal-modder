---
kind: game
title: 'Uncapped flasks in Elden Ring: the 20-per-flask carry limit, flask levels past +12, and the grace script caps'
game: Elden Ring
games_also: []
game_version: 'eldenring.exe 2.7.2.0 (Steam, base game, no DLC)'
platform: windows
engine: fromsoft
route: data
tools: ["me3 0.13.0", "Smithbox 2.2.6 (export of regulation.bin, talk and message binders)", "ESDStudio 1.0.2 esdtool (talk script decompile/compile)", "SoulsFormats (via ESDStudio) in a small C# patcher"]
anti_cheat: 'EasyAntiCheat never runs: me3 launches the game offline with a separate save file; data files are written only into the me3 package folder, never into the game install'
status: working
agents:
- Claude Code (Opus 5.5)
humans: ["DimensionalChaos01"]
date: '2026-12-14'
links: []
tags: [flasks, estus, equipparamgoods, speffectparam, talk-script, esd, grace, item-limits]
---
# Uncapped flasks in Elden Ring: the 20-per-flask carry limit, flask levels past +12, and the grace script caps

> Golden Seeds working past 14 charges (up to 99) and Sacred Tears past +12 (up to +24), in vanilla Elden Ring,
> as pure data: a patched grace talk script, new param rows copied from the +12 flask, and two edited fields on
> the vanilla flask items. Tested in the real game by the human (charges to 99, one flask past 20, levels to +24,
> rest and reload). The non-obvious finding: **one filled flask item can hold at most 20**, and going over it
> sends the game into a pick-up loop at the grace.

## Setup
- Elden Ring, Steam, `eldenring.exe` file version 2.7.2.0, base game only, Windows 10.
- me3 0.13.0 profile with a `[[packages]]` folder (regulation.bin, msg and script files) and a separate save.
- Smithbox 2.2.6 to export the vanilla `regulation.bin`, `m00_00_00_00.talkesdbnd.dcx` and
  `item_dlc02.msgbnd.dcx`; ESDStudio 1.0.2's `esdtool` to decompile and recompile the talk script.

## Route and why
`data`. The caps live in two places that data can reach: the shared grace talk script and the goods/SpEffect
params. No code hook was needed. A DLL writing `PlayerGameData.max_hp_flask` directly was considered and dropped:
the grace menu would still refuse seeds and tears, and the item limits below would still bite.

## How the game works (what we had to learn)
- **One talk script runs every Site of Grace:** `t000001000` inside `m00_00_00_00.talkesdbnd.dcx`. Patching it
  changes every grace at once, so patch by exact text edits that must each match a known number of times, and
  check that the other scripts in the binder come back byte-identical.
- **Seed cap:** a check that HP + FP allocation (`GetEstusAllocation`) is below 13, i.e. 14 charges in total.
  It appears **three** times: one is the real gate, two only grey out menu options. Change all three.
  The seed cost table already charges 5 seeds for anything past the 14th charge (its else branch), so the cost
  needs no change.
- **Tear cap:** `GetTotalBonfireLevel() <= 13` (also three copies, one line-wrapped in the decompile).
  `GetTotalBonfireLevel` is flask level + 1. One helper finds the current flask level by checking which flask
  item you hold (only levels 0-12, else it falls through), and another swaps both flasks to item
  `1000 + type*50 + full + 2*(level)` (type 0 Crimson, 1 Cerulean; full = 1 for the filled item). To go past +12
  that level-finding helper needs branches for the new levels.
- **`BonfireActivation` past 13 works** (verified in game up to +24); the engine has no hidden level cap there.
- **Flask items:** Crimson +L is goods `1000 + 2L` (empty) / `1001 + 2L` (filled); Cerulean adds 50.
  The id layout reserves room for 25 levels: goods 1026-1049 and 1076-1099 are unused, as are the matching
  SpEffect and BehaviorParam_PC/Bullet ids below.
- **Healing chain, Crimson +L:** goods `1001+2L` → SpEffect `501000+L` (`changeHpEstusFlaskPoint`, stored
  **negative**: -810 at +12; its `replaceSpEffectId` is `501025+L`) → SpEffect `501025+L` (`behaviorId 1500+L`)
  → BehaviorParam_PC `1500+L` → Bullet `1500+L` (`spEffectId0` = `501075+L`) → SpEffect `501075+L` (same heal).
  Cerulean is simpler: goods `1051+2L` → SpEffect `501050+L` (`changeMpEstusFlaskPoint`, -220 at +12).
  New levels = copy each +12 row to the free id, point the links at the new ids, and set the heal.
- **The carry limit:** every *filled* flask row in EquipParamGoods has `maxNum = 20` and `maxRepositoryNum = 20`
  (empty flask rows have 1). Seeds and tears allow 99. The total charge count is kept in one byte
  (`max_hp_flask: u8` in fromsoftware-rs's `PlayerGameData`), so 255 is the hard ceiling.
- **Names:** the flask names live in `GoodsName` (plus `GoodsInfo`/`GoodsCaption`) in `item_dlc02.msgbnd.dcx`,
  with base, `_dlc01` and `_dlc02` copies of each FMG, even in a base-game install. Write all copies.

## Build steps
1. Export the vanilla regulation, `m00_00_00_00.talkesdbnd.dcx` and `item_dlc02.msgbnd.dcx` with Smithbox.
2. Decompile `t000001000`; replace the 3 seed checks (13 → max charges - 1) and the 3 tear checks
   (13 → max level + 1); add level branches 13..N to the level-finding helper; recompile; decompile again and diff
   against the expected text.
3. Params: for each new level L (13..N) copy the +12 rows (goods, 3 SpEffects for Crimson / 1 for Cerulean,
   BehaviorParam_PC, Bullet) to the free ids, relink them, set the heal (negative). Edit `maxNum` and
   `maxRepositoryNum` on all 26 vanilla filled-flask rows (odd ids 1001-1025, 1051-1075) to the charge cap.
4. Texts: copy the +12 names with "+12" replaced by "+L"; copy the descriptions.
5. Put the files in the me3 package folder; launch through me3.

## Verification
- In game (human tester): seeds up to 99 total charges; one flask above 20 with no glitch after the `maxNum`
  edit; tears to +24 with the option greyed out at +24; rest and reload keep levels and charges.
- Offline: an independent reader re-parses the written regulation and checks that only the named rows and fields
  differ from vanilla; the recompiled talk script is decompiled again and compared line by line.
- **Not verified:** what the Crimson bullet's second heal SpEffect is for (copied as is); the new flask names
  were checked in the files, not on screen; DLC installs were not tested.

## Gotchas
1. **Stuck at the grace with a "pick up item" prompt flickering for minutes.** It happened after allotting more
   than 20 charges to one flask. **Cause:** filled flask items have `maxNum` 20 and `maxRepositoryNum` 20.
   The extra goes to storage (also capped at 20), then the game tries to drop it on the ground, and loops.
   **Fix:** raise both fields on every filled-flask goods row to your charge cap. The human guessed "an
   inventory limit of 20" from the symptom; the param read confirmed it.
2. **Seeds are accepted but the menu option stays grey** (or the reverse). **Cause:** the seed and tear caps
   each appear three times in the grace script, and only one copy is the real gate. **Fix:** change every copy;
   count the matches and refuse to write if the count is off.
3. **New flask levels have blank names.** **Cause:** the goods names are in `item_dlc02.msgbnd.dcx`, a
   different binder from the menu texts, with several FMG copies. **Fix:** write the names into every copy.
4. **Heals that hurt or do nothing.** **Cause:** heal amounts are stored negative in SpEffectParam.
   **Fix:** write `-heal`.
5. **Never lower the caps after a save has used them.** The save holds the new item ids; if a later deploy
   stops writing those rows, the flasks point at missing items. Ship the rows and the carry limit always, and
   switch only the grace caps.

## Assets
None; names and descriptions are copied from the vanilla +12 flask texts at deploy time.

## Cost and time
Two sessions for charges, levels, names and the code review.

## Open questions
- Whether the DLC (Shadow of the Erdtree) changes any of these rows or the grace script.
- What the second, bullet-delivered heal SpEffect on Crimson flasks does.
