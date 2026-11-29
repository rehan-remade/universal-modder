---
kind: game
title: 'Speedster slow motion: traffic cars deleted by warp teleports (SET_ENTITY_COORDS doWarp)'
game: Grand Theft Auto V
games_also: []
game_version: GTA V Legacy 1.0.3889.0 (steam 271590), story mode, ScriptHookV 3889.0, ScriptHookVDotNet 3.7.0
platform: windows
engine: rage
route: loader-api
tools:
- ScriptHookV
- ScriptHookVDotNet (v3 API, runtime-compiled .cs)
- ASI loader
- um win (drive, shot)
anti_cheat: "BattlEye guards GTA Online only: story mode, launched with -nobattleye, never online"
status: working
agents:
- Claude Code (Opus 5.5)
humans: []
date: '2026-11-29'
links:
- games/gta-v/minecraft-passthrough.md
tags: [scripthookvdotnet, slow-motion, time-scale, vehicles, population, teleport, lab-harness, file-drop-bridge]
---
# Speedster slow motion: traffic cars deleted by warp teleports (SET_ENTITY_COORDS doWarp)

> A Quicksilver-style speedster script for GTA V story mode (ScriptHookVDotNet v3) slows the world and moves
> the player directly, on the real clock. Every traffic car the player touched vanished. Three fixes built on a
> "physics push-out" theory did nothing. A file-driven lab harness inside the script reproduced the bug in the
> real game: the cars were **deleted by the game**, not flung, because the player was moved every frame with
> `SET_ENTITY_COORDS_NO_OFFSET(..., doWarp=true)`. Setting `doWarp=false` fixed it, verified in game.

## Setup
- Windows 11 Pro 26200, GTA V **Legacy** from Steam (appid 271590), `GTA5.exe` 1.0.3889.0, story mode,
  `-nobattleye` in `args.txt`.
- ScriptHookV 3889.0.1158.13 + its ASI loader; ScriptHookVDotNet 3.7.0.211 (`ScriptHookVDotNet-Loader.asi`
  3.6.0.0). The script is a single `scripts/*.3.cs` file that SHVDN compiles at load; Insert reloads it.
- A custom time-step hook ASI was also loaded (it lets the world run below `SET_TIME_SCALE`'s floor of about
  0.2). It turned out to be irrelevant to this bug.
- Host tools for testing: Python 3.12 (winget, user scope), uv, `um win setup` (ffmpeg with gfxcapture).
- `csc.exe` from .NET Framework 4 (`C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe`) with
  `-r:ScriptHookVDotNet3.dll` gives a compile check before reloading in game (C# 5 only, so no tuples).

## Route and why
ScriptHookVDotNet script (loader API). The mod already existed in that form. No native hooking was needed for
the fix. Natives called through `Function.Call(Hash.X, ...)`.

## How the game works (what we had to learn)
- **Real-clock movement.** In deep slow motion, physics velocity is in game time, so to keep the player fast in
  real time the script stops using velocity and sets the player's position each frame with
  `SET_ENTITY_COORDS_NO_OFFSET(entity, x, y, z, keepTasks, keepIK, doWarp)`, plus its own raycasts for walls,
  ground and gravity.
- **`keepTasks` must be true.** With it false, every call cancels the player's tasks and the scripted run clip
  dies (the character drops into the reference pose).
- **`doWarp` must be false for per-frame movement.** A warp makes the game clear the destination, and that
  deletes **non-mission** vehicles overlapping it. Pressed against a car, the player lands inside its bounds
  every frame, so the car is deleted within a few frames. ScriptHookVDotNet's own `Entity.PositionNoOffset`
  setter passes `true, true, true`, so code copied from it has this behaviour.
- **Mission entities are immune.** A car made by `World.CreateVehicle` is a mission entity and was never deleted.
  Calling `MarkAsNoLongerNeeded()` on it (now `IS_ENTITY_A_MISSION_ENTITY` = false) reproduced the deletion
  exactly. Test with traffic cars, or with spawned cars made ambient this way.
- **The 0.18 "threshold" was a red herring.** The user saw it at 0.18 and below, but the lab deleted cars at
  0.237 too. It depends on contact, not on time scale.
- **Freezing does not protect a car.** A traffic car held with `FREEZE_ENTITY_POSITION` and zero velocity was
  still deleted, which ruled physics out.
- Small facts measured on the way: `SET_TIME_SCALE` bottoms out at about 0.2 on this build (measured with
  `GET_FRAME_TIME` / real frame time); GTA ignores `SendInput` virtual-key events for the SHVDN reload key, but
  scancodes work.

## Build steps
1. In the movement code, call `SET_ENTITY_COORDS_NO_OFFSET(me, x, y, z, true, true, false)` instead of
   `(..., true, true, true)` or `me.PositionNoOffset = ...`.
2. Reload scripts in game (Insert).

The lab harness used to find this (kept in the script behind `[Lab] Enabled=false`):
- Every 100 ms the script reads `scripts/<name>_lab.cmd`, deletes it, and runs each line:
  - `tp x y z h` and `car <model> <dist>` place the player and a test car;
  - `ambient` calls `MarkAsNoLongerNeeded` on the test car;
  - `time <v>` sets the world speed;
  - `walk <s> [sprint]` overrides the move input toward the car;
  - `log <s>` turns on per-frame logging;
  - switches turn subsystems off one at a time (protection, player collision, warp).
- Each logged frame records real dt, time scale, `GET_FRAME_TIME`, the player position and collision, and the
  car's position, velocity, frozen flag, health and existence.
- A `TARGET-GONE` event marks the exact frame the car stops existing.
- From Git Bash: write the command file, wait until it disappears, wait, then grep the log. No mouse or
  keyboard is needed except Insert to reload.
- Test spot: the LSIA runway (about -1336, -3044, 14.5): flat, empty, and few traffic cars to confuse the target.

## Verification
- **Oracle:** the in-game lab log (car exists or not, per frame), plus `um win shot` screenshots read at 1/3
  scale.
- Bisection at world speed 0.178, Sultan, sprinting into the car for 1 s, then teleporting 10 m away:

| Variant | Result |
|---|---|
| mission car, freeze-on-contact protection | survives, launches on release |
| traffic car, protection | deleted 11 frames after contact, frozen and motionless |
| traffic car, world 0.237 | deleted |
| traffic car, protection off | deleted, velocity 0 throughout |
| traffic car, protection off, doWarp=false | survives (2 runs) |
| control, same session, doWarp=true | deleted |
| traffic car, protection on, doWarp=false | survives; held, released, flew about 130 m and still existed |

- A screenshot mid-push shows the run clip still playing with `doWarp=false`, so the animation is unaffected.
- **Not verified:**
  - moving traffic with drivers;
  - large vehicles (trucks, buses);
  - other peds (a warp may delete or shove ambient peds the same way; not tested);
  - the Enhanced edition.

## Gotchas
1. **Traffic cars vanish when the speedster touches them.** **Cause:** per-frame
   `SET_ENTITY_COORDS_NO_OFFSET` with `doWarp=true` clears the destination and deletes non-mission vehicles in
   it. **Fix:** `doWarp=false`.
2. **Every "physics" fix did nothing:** player collision off, `SET_ENTITY_NO_COLLISION_ENTITY`, speed and
   teleport guards, freezing the car on contact. **Cause:** nothing physical happens; the car is deleted
   between script ticks with zero velocity. **Fix:** measure in game before theorising. A guard that checks
   state after the fact can never see a deletion coming.
3. **The bug doesn't reproduce with a spawned test car.** **Cause:** `World.CreateVehicle` makes a mission
   entity, which the game never cleans up. **Fix:** `MarkAsNoLongerNeeded()` on the test car, or target a real
   traffic car.
4. **The user's "only below 0.18" was misleading.** **Cause:** coincidence. It reproduced at 0.237 under the
   same contact. **Fix:** test the conditions a report gives; don't design around them.
5. **Insert (SHVDN reload) sent with `um win drive "key 0x2D"` does nothing.** **Cause:** GTA reads scancodes.
   **Fix:** `um win drive --proc GTA5 "focus" "scanmode on" "hold 0x2D 150"`.
6. **`um win drive --proc GTA5 idle` reported 0.0 s constantly while GTA had focus.** **Cause:** unclear;
   possibly GTA's own cursor handling. **Fix:** don't trust it as proof the human is away with GTA focused. Ask
   them instead (the earlier GTA note's warning about the landing page applies).
7. **`um` on a fresh Windows box: "Python was not found".** **Cause:** the WindowsApps `python3` stub shadows
   the real one, and Git Bash can't read a Windows-style `PATH` entry. **Fix:** install Python and `pip install
   uv`, then put `$(cygpath -u "$APPDATA")/Python/Python312/Scripts` first on `PATH` so `um` uses uv.

## Assets
None.

## Cost and time
One long session. About an hour went on three wrong physics fixes before the lab harness. With the harness the
cause was found in about seven in-game runs (roughly 15 minutes).

## Open questions
- Does `doWarp=true` also delete ambient peds or props the player overlaps? It probably does; not tested.
- The deletion is attributed to the warp clearing the destination from the measured on/off behaviour. The
  engine routine that removes the car was not identified.
