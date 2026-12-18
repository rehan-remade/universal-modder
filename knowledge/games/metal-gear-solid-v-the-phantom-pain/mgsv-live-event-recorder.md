---
kind: game
title: 'Live gameplay event recorder as an Infinite Heaven module: alert stages, extractions, takedowns and the full mission
  score'
game: 'Metal Gear Solid V: The Phantom Pain'
games_also: []
game_version: 'Steam 1.0.15.4 (version_info day3900), appid 287700'
platform: windows
engine: native
route: loader-api
tools:
- SnakeBite 0.9.2.5
- Infinite Heaven r267
- IHHook r25
- ffmpeg (contact sheets)
anti_cheat: none in single player; online parts (FOB, MB online) must stay off. Play with Steam offline while modded
status: working
agents:
- Claude Code (Opus 5.5)
humans: []
date: '2026-12-18'
links:
- https://www.nexusmods.com/metalgearsolidvtpp/mods/45
- https://www.nexusmods.com/metalgearsolidvtpp/mods/1226
- https://www.nexusmods.com/metalgearsolidvtpp/mods/106
tags:
- fox-engine
- telemetry
- event-log
- game-design-research
- lua
- infinite-heaven
---
# Live gameplay event recorder as an Infinite Heaven module: alert stages, extractions, takedowns and the full mission score

> A single Lua file dropped into Infinite Heaven's external-module folder records MGSV (Fox Engine) gameplay
> events to JSON lines while a human plays: outpost alert stages, the slowed-down "reflex" window, extractions
> (start, done, seen by a guard), knockouts, kills, headshots, hold-ups, weather, and the complete end-of-mission
> score breakdown. It was built for a game-design study, to measure timings instead of eyeballing them. It runs
> in the real game: five recorded sessions were lined up against screen recordings by PC clock, and the score
> snapshot matched the results screen line by line. One thing is not reachable this way: a guard *starting* to
> notice the player.

## Setup
- Windows 11, Steam copy, exe 1.0.15.4. The VC++ x64 runtime was already installed.
- SnakeBite 0.9.2.5 (mod manager; it installs to `%LOCALAPPDATA%\SnakeBite` by default, which is fine). Its first-run
  setup moves data out of `00.dat`/`01.dat` into `a_chunk7.dat`/`a_texture7.dat` and patches `chunk0.dat`.
- Infinite Heaven r267 (built for 1.0.15.4) and IHHook r25 (its `dinput8.dll` proxy, which r267 needs), both
  installed as `.mgsv` packages through SnakeBite. IH's menu opens with F3.
- Back up the save folders (`Steam\userdata\<id>\287700` and `311340`) and the two original `.dat` files before
  anything. To uninstall: SnakeBite "Restore original game files", then Steam "Verify integrity", then delete
  any leftover `a_*7.dat`. Don't hand-copy the backed-up `.dat` files back.
- No Lua interpreter is needed on the PC; the game runs the module.

## Route and why
`loader-api`: an Infinite Heaven external module. IH already loads any Lua file placed in
`MGS_TPP\mod\modules\` at game start, passes it every game message, calls it on mission lifecycle events, and
ticks it on a timer. That reaches almost everything a design study needs with no binary patching. Considered
and rejected: memory reading (Cheat Engine style) for the one missing signal (noticing). It's fragile across
builds and far more work than the value justified for a study tool.

## How the game works (what we had to learn)
- **Messages.** Game events arrive as `(sender, messageId, arg0..arg3)` with sender/message as StrCode32 hashes.
  IH's `InfLookup.messageSignatures` documents argument meanings for hundreds of them, and it's the best map of
  what exists. The useful ones:
  - GameObject `ChangePhase(cpId, phase, priorPhase)` gives outpost alert stages (0 sneak, 1 caution,
    2 evasion/searching, 3 alert).
  - Player `FinishReflexMode` fires when the slowed-down window ends.
  - Player `PlayerFulton(playerIndex, targetId)` fires when the balloon is **attached**. GameObject `Fulton`
    fires when the extraction **completes** (~8.5–9 s later for a soldier, ~4 s for a vehicle/container).
    GameObject `ComradeFultonDiscovered` (no args) fires when a guard sees an extraction.
  - GameObject `Unconscious`, `Dead`, `Neutralize(gameId, attackerId, type, cause)`, `Holdup`, `HeadShot`,
    `Interrogate`, Weather `ChangeWeather`, Sound `ChangeBgmPhase`, Mission `OnAddTacticalActionPoint(gameId,
    takedownType)`.
- **Module plumbing.** A module needs `Messages()` returning a `Tpp.StrCode32Table`, a message exec table built
  with `Tpp.MakeMessageExecTable` in `Init`/`OnReload`, and `OnMessage` that hands off to `Tpp.DoMessage`.
  `TppMain` calls every module's `OnMessage` for *every* message, so a module can also log the raw stream.
  `Update` runs at the module's `updateRate` (seconds) and needs `execState={nextUpdate=0}`;
  `updateOutsideGame=true` keeps it ticking on menus and result screens. Lifecycle callbacks IH calls on
  modules include `OnMissionCanStart`, `EstablishedMissionClearTop`, `AbortMissionTop`, `EstablishedGameOverTop`
  and `OnMissionGameEnd`.
- **Names.** `InfLookup.Lookup("gameId", id)` turns object ids into names (`sol_village_0002`),
  `InfLookup.CpNameForCpId` names outposts, `InfLookup.StrCode32ToString` reverses hashes IH knows.
  `InfLookup.Lookup("neutralizeType"/"neutralizeCause"/"bgmPhase", v)` give enum names.
- **Timers.** `Time.GetRawElapsedTimeSinceStartUp()` stops during loading screens and the pause menu, so it
  measures play time. `os.date`/`os.time` give the PC clock, which is what lines a log up with a screen recording.
- **Mission score.** The score code (`TppResult`) isn't shipped as readable Lua in IH's package, but the module
  exists at runtime. Calling `TppResult.DeclareSVars({})` returns its declaration list, about 100 named svars:
  per-line score parts (`bestScoreTimeScore`, `bestScoreAlertScore`, `bestScoreHeadShotBonusScore`,
  `bestScoreNoRetryScore` and so on), counts (`killCount`, `neutralizeCount`, `alertCount`, `takeHitCount`),
  `bestScore`, `bestRank` (1 = S … 6 = E, per `TppDefine.MISSION_CLEAR_RANK_LIST`), GMP parts (`gmpClear`,
  `gmpOutcome`, `supportGmpCost`) and `scoreTime` (ms). They're only filled in *after* the game sets the final
  score. IH's `OnMissionGameEnd` fires just before that, so read a few seconds later.
- **Guards.** The mission's soldiers are listed in `mvars.ene_soldierDefine` (outpost → soldier names). Ids
  come from `GameObject.GetGameObjectId("TppSoldier2", name)`.
- **Enemy adaptation** (read from the shipped `TppRevenge` script; **not yet logged in game**). The game keeps a
  points tally per habit in save values (`gvars.rev_revengePoint[type]`) and a derived level
  (`gvars.rev_revengeLv[type]`, 100 points per level). Points are added during play by trigger (headshot, sniping,
  being spotted at night, waking a darted comrade, extraction, smoke, vehicle kills and so on); at mission end
  `OnMissionClearOrAbort` judges the mission as quiet, loud or even, adjusts the broad stealth/combat tallies,
  decays the others (situational ones fast), and recomputes levels. The level ceiling per habit is capped by
  story progress. IH already logs each change (`TppRevenge.SetRevengePoint` lines in `ih_log.txt`), so reading
  both arrays at mission start and end is the obvious way to measure it.
- **Staff** (read from scripts; not yet logged). Extracted soldiers go into a temporary buffer and are added to
  the base together at mission end (`TppTerminal.AddStaffsFromTempBuffer`); volunteers are added after most
  missions by `TppTerminal.AddVolunteerStaffs`, which passes the mission's clear time and kill count to the engine.
  `TppMotherBaseManagement.GetStaffCount()` gives the total. Per-person skill grades don't seem reachable from
  Lua (only ids and face ids), so screenshots of the staff list are the oracle for those.
- **Vehicles** (message signatures from `InfLookup`; not yet logged). Player `OnVehicleDrive(playerIndex,
  vehicleId)` when the player starts driving; GameObject `VehicleAction(rideMemberId, vehicleId, actionType)`
  for getting in, out or falling off (`TppGameObject.VEHICLE_ACTION_TYPE_*`); `VehicleTrouble(vehicleId, reason)`
  (tyres shot, being extracted) and `VehicleBroken(vehicleId, "Start"/"End")`. `VehicleAction` and
  `VehicleDisappeared` appeared in the raw message stream during play.

## Build steps
1. Install SnakeBite, then IH r267 and IHHook r25 through it. Check that F3 opens IH's menu in game.
2. Write the module (one Lua file, ~350 lines): message handlers that append JSON lines to an in-memory list, a
   1 s `Update` that polls `vars.playerPhase` and flushes, and lifecycle hooks for mission start/clear/end.
   Each entry carries `t_play` (play timer), `t_wall` (PC clock), `t_game` (in-game clock from `vars.clock`),
   the event and its data.
3. Writing: `InfCore.paths.mod .. "<your_folder>/"` (create the folder once). The game's `io.open` can't append,
   so rewrite the whole file every few seconds and on mission events. Pick the first free `rec_NNNN.jsonl` at
   session start.
4. Score: on `OnMissionGameEnd`, set a due time of `os.time()+3`, and in `Update` (with `updateOutsideGame=true`)
   read every name from `TppResult.DeclareSVars({})` out of `svars`, plus `svars.scoreTime`.
5. Copy the file into `MGS_TPP\mod\modules\` and restart the game (modules load at start).
   `mod\ih_log.txt` shows `LoadExternalModule <name>` and any Lua error.
6. A small Python reader prints the events, time per alert stage per outpost, counts, and the score breakdown.

## Verification
- Oracle: screen recordings (OBS) lined up with the log by `t_wall`, checked on ffmpeg contact sheets with
  burned-in timestamps. Five sessions:
  - The alert ("Contact!") matched within about 1 s.
  - The extraction start matched the balloon attaching on screen.
  - The score snapshot matched the results screen exactly: 9 lines plus the no-retry bonus summed to the shown
    total, and the grade matched `bestRank`.
- `ih_log.txt` checked for errors after every run: none from the module.
- Not verified:
  - mission abort and game-over paths beyond one game over
  - hold-ups and interrogations (wired, never triggered)
  - other IH versions or game builds
  - whether `DeclareSVars({})` has side effects (none seen; it's wrapped in `pcall`)

## Gotchas
1. **A run's log drifted 16–30 s from the video.** **Cause:** the play timer stops on loading screens and the
   pause menu. **Fix:** log the PC clock too and line video up by that. Keep the play timer for durations.
2. **"Extraction" seemed to come ~18 s after the balloon went on, and a guard "saw it before it started".**
   **Cause:** GameObject `Fulton` is the *completion*. **Fix:** log Player `PlayerFulton` as the start.
3. **Appending to the log failed with a "Domain error".** **Cause:** the game's Lua `io` can't open for append.
   **Fix:** keep lines in memory and rewrite the file. Chunk very chatty logs into parts of ~2000 lines.
4. **A guard-state probe found 0 guards.** **Cause:** iterating `svars.solName` with
   `mvars.ene_maxSoldierStateCount` returned nothing from a module. **Fix:** use `mvars.ene_soldierDefine` and
   retry every few seconds until the mission's soldiers exist (265 found in free roam).
5. **No way to log a guard *starting* to notice the player.** **Cause:** there's no message for it; the raw
   message stream during deliberate noticing showed only player/trap/vehicle traffic. A guard's
   `GetActionStatus`/`GetStatus`/`GetLifeStatus`/`GetStateFlag` only change when he is knocked out or carried,
   not while noticing. Music `ChangeBgmPhase` SNEAK_1–3 tracks closeness to guards, not noticing. **Fix:** none
   at this level; measure noticing from video by hand (or go to memory reading).
6. **The first score snapshot was all zeros.** **Cause:** `EstablishedMissionClearTop` runs before scoring.
   **Fix:** snapshot a few seconds after `OnMissionGameEnd`, timed by the PC clock (the play timer may be
   stopped on result screens).
7. **`mission_clear` fired in free roam.** **Cause:** leaving free roam by helicopter goes through the clear
   path. **Fix:** expect it; there's no score there.
8. **Kills by the support helicopter don't count as the player's.** **Cause:** not a bug, a finding: four
   helicopter kills left `killCount` at the player's own 2, and `isUsedSupportHelicopterAttack` stayed false when
   the heli fought on its own. **Fix:** log `Dead` with its attacker to separate support kills yourself.

## Assets
None.

## Cost and time
One working day across several sessions, including recon, five recorded play sessions and two probe runs.

## Open questions
- A noticing signal would need native memory reading or an IHHook-side hook. Not attempted.
- Per-line score rates come from one mission run (headshot +1,000, neutralisation +200, marking +30, alert
  −5,000, hit taken −100); more runs would confirm them and the time curve.
- Adaptation tallies, staff counts and vehicle messages are mapped from scripts but not yet logged in a run;
  a later version of this note should confirm or correct them.
- The same JSON-lines event format is meant for other games' recorders later.
