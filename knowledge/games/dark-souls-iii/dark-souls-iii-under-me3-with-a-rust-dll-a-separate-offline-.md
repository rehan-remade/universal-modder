---
kind: game
title: 'Dark Souls III under me3 with a Rust DLL: a separate offline save, and the soul level, position and map id read and checked in game'
game: Dark Souls III
games_also: ["Elden Ring"]
game_version: 'DarkSoulsIII.exe 1.15.2.0 (worldwide, Steam, base game)'
platform: windows
engine: fromsoft
route: native-hook
tools: ["me3 0.13.0", "fromsoftware-rs (darksouls3 crate, rev 5702315)", "Rust (cdylib)", "The Grand Archives DS3 Cheat Engine table (offsets only)", "veeenu darksoulsiii-practice-tool (offsets only)"]
anti_cheat: 'DS3 has no EasyAntiCheat; me3 starts it offline (start_online = false), a launcher blocks DarkSoulsIII.exe in Windows Firewall while it runs, and the modded character plays only on its own save file'
status: working
agents:
- Claude Code (Opus 5.5)
humans: ["DimensionalChaos01"]
date: '2026-12-16'
links: []
tags: [dark-souls-3, me3, save-redirect, offline, player-position, soul-level, map-id, worldchrman, read-only, crossover]
---
# Dark Souls III under me3 with a Rust DLL: a separate offline save, and the soul level, position and map id read and checked in game

> The first step of an Elden Ring → Dark Souls III character crossover: a read-only Rust DLL, loaded by me3
> into DS3 1.15.2.0, that logs the loaded character every 10 seconds (name, 9 stats, soul level, HP/FP/stamina,
> two position readings, map id). Run in the real game by the human over two sessions (walking, a bonfire
> warp to another area, quit to title and reload, a death). The soul level field, both position chains and the
> map id field from community tables are now **verified** on 1.15.2.0; the save redirect kept the normal save
> untouched. Nothing is written to the game yet.

## Setup
- Dark Souls III, Steam (app id 374320), `DarkSoulsIII.exe` product version 1.15.2.0 (worldwide), Windows 10.
- me3 0.13.0 (Mod Engine 3), one `.me3` profile with `[[supports]] game = "darksouls3"`, a `[[natives]]` entry
  for the DLL with an `initializer` function, `savefile = "<name>.sl2"` and `start_online = false`.
  `me3 profile show --file <profile>` reports "DarkSouls3: Supported" and "Start Online: false".
- fromsoftware-rs at rev 5702315: its `darksouls3` crate knows 1.15.2.0 (WW) and 1.15.2.1 (JP) and gives
  `WorldChrMan`, `PlayerIns`, `PlayerGameData`/`PlayerInfo` (9 attributes, name, HP/FP/stamina) and
  `SprjTaskImp` (the frame task scheduler). It has nothing for position or map id; those came from the
  community tables below. (Its main branch, last DS3 change 2026-05-25, adds nothing for them either.)
- Rust `cdylib`, built with the MSVC linker from PowerShell (Git Bash's own `link` shadows Microsoft's).

## Route and why
Native DLL through me3, read-only. me3 was already the loader for the Elden Ring side of the same project,
supports DS3 out of the box, and redirects the save file, which is the main safety need for a mod that will
later rewrite the character. A DLL (rather than params or a Cheat Engine table) because later steps need live
reads and writes plus a shared-memory link to a second game. Step one only reads, so a wrong offset can't
corrupt anything.

## How the game works (what we had to learn)
All offsets for 1.15.2.0. "PlayerIns" is `WorldChrMan.main_player` (the local player).
- **Soul level:** u32 at `PlayerInfo + 0x60` (= `PlayerGameData + 0x70`; Cheat Engine path
  `[[GameDataMan]+0x10]+0x70`). It always equals **sum of the 9 stats − 89** (each class's starting stats add
  up to 89 + its starting level). That identity is a free self-check for the field.
- **Souls held:** u32 at `PlayerInfo + 0x64`. Not verified.
- **Position, chain A:** `PlayerIns + 0x18` → `+0x28` (physics) → `+0x80`: x, y, z as 3 × f32 (TGA "igPos").
  Facing angle at physics `+0x74` (not read yet).
- **Position, chain B:** `PlayerIns + 0x1F90` (modules) → `+0x68` (ChrPhysicsModule) → `+0x80`. Equal to A on
  every read. `+0x1F90` holds for 1.13 and later only.
- **Map id:** u32 at `PlayerIns + 0x1FE0`; bytes AA BB CC DD read as `mAA_BB_CC_DD`. Cemetery of Ash and
  Firelink Shrine are both `m40_00_00_00`; High Wall of Lothric is `m30_00_00_00`.
- **Play region id** (`ChrIns + 0x1ABC`, TGA "playRegionId") is a region number (0 right after a load, then
  values like 400100 / 400101 as you move), **not** a map id. Don't format it as `m..`.
- **Loads:** on the title screen `WorldChrMan` exists but has no `main_player` (or isn't made yet at boot).
  Quit to title and reload shows "no character" then "character loaded" again.
- **Max HP includes the Ember bonus:** `PlayerInfo` max HP went 407 → 529 (×1.3) with no stat change, at the
  moment the first boss (Iudex Gundyr) was beaten, which embers you automatically. Anyone computing HP from
  stats must allow for it.
- **Save files:** `%APPDATA%\DarkSoulsIII\<16 hex digits>\DS30000.sl2`. The account folder name is hexadecimal,
  unlike Elden Ring's decimal one, so a check written for ER's folders rejects it.
- **Frame task:** `SprjTaskImp::run_recurring(..., SprjTaskGroupIndex::ChrIns_PostPhysics)` runs a closure
  on the game's main thread every frame; the readout throttles itself to every 10 s.
- Sources: https://github.com/The-Grand-Archives/Dark-Souls-III-CT-TGA ;
  https://github.com/veeenu/darksoulsiii-practice-tool (`lib/libds3/src/pointers.rs`, base addresses for
  1.15.2). Offsets only were taken; no code.

## Build steps
1. Rust `cdylib` that depends on fromsoftware-rs's `darksouls3` crate. Export an initializer
   (`extern "C" fn my_init() -> bool`); me3 calls it after loading the DLL, on a background thread.
2. In the initializer: check the exe version (refuse anything but 1.15.2.0), check the save redirect (below),
   wait for the game's window instance, then get `SprjTaskImp` (wait up to ~120 s) and register a recurring
   task. Wrap everything in `catch_unwind`; never let a panic reach game code.
3. In the task: `WorldChrMan::instance()` → `main_player`; if null, "no character". Read every pointer after
   that with `ReadProcessMemory` on your own process (a bad pointer is then an error, not a crash).
4. Profile: `savefile = "MyMod-DS3.sl2"`, `start_online = false`, `[[supports]] game = "darksouls3"`,
   `[[natives]] path = "my.dll"`, `initializer = { function = "my_init" }`.
5. Before the first modded launch, copy `DS30000.sl2` to the new name yourself (me3 does too) and back it up
   every launch. Optionally block `DarkSoulsIII.exe` in Windows Firewall while the launcher runs.

## Verification
- **Oracle:** the DLL's own log (a line every 10 s), me3's log, the save files' last-written times, and the
  human's in-game actions and one status-screen check. Two sessions, about 15 minutes in all.
- **Verified:** soul level = stat total − 89 on every readout (SL 6 Sorcerer, ~80 readouts, also matched the
  status screen); positions A and B equal and changing while walking, through a death; map id
  `m40_00_00_00` → `m30_00_00_00` after a bonfire warp; quit-to-title and reload seen in the log.
- **Save redirect verified:** me3's log shows `override=...\<name>.sl2` on every save access and the
  initializer called ("native initialized successfully"); `DS30000.sl2` wasn't written during modded play;
  the separate save was.
- **Not verified:** souls held; the level field across a level-up; whether the position is world or
  map-piece relative (DS3 maps may have their own origins; we've compared within one map only); facing angle;
  1.15.2.1 (JP); any write to the game.

## Gotchas
1. **Readout during a bonfire warp missed the load.** **Cause:** a 10-second readout can fall either side of a
   short load screen. **Fix:** anything that must know "in a world or not" (a shared-memory link to another
   game, say) has to check every frame, not on the slow readout.
2. **Normal save was written "during the test".** It turned out the human had started unmodded DS3 from Steam
   first by mistake (Steam's log showed a DS3 session with no launcher run). **Fix:** check file times against
   the launcher's own start/stop log before blaming the mod; Steam's `logs` folder records game sessions.
3. **"WorldChrMan lookup failed" vs "no character".** **Cause:** at boot the singleton isn't made yet (null),
   which is normal; a failed lookup (pattern not found) means a wrong version or broken crate. **Fix:** log them
   separately, the failure once only, so a title screen isn't mistaken for a broken mod.
4. **Play region id looks like a map id but isn't.** **Fix:** use `PlayerIns + 0x1FE0` for the map.
5. **Account folder is hex.** A save-path check copied from Elden Ring (decimal Steam id folders) rejects
   DS3's folders. **Fix:** accept 16 hex digits for DS3.
6. **Stale DLL after a deploy.** **Fix:** log the DLL's file size and age at startup; a deploy stamps the file
   with the deploy time, so "age 4 min" proves the fresh build is running.

## Assets
None.

## Cost and time
One day, three short sessions (code without the game, launch setup, then two in-game runs by the human).

## Open questions
- Writing the character (name, stats, level) and where DS3 keeps the save-slot index, so a mod can tell "this
  character" without relying on the name.
- Max HP is kept in more than one place; which one the game recomputes after a stat write.
- Two FromSoftware games running at once with a shared-memory link (the next step of this project); the
  "Craft Souls" note (Dark Souls Remastered) is the closest prior work.
