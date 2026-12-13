---
kind: game
title: 'SCP: Secret Laboratory 15.0 beta: server-side emotes with LabAPI'
game: 'SCP: Secret Laboratory'
games_also: []
game_version: 'client 15.0.0-PUBLIC-BETA-1 (Steam 700330 publicbeta, buildid 27362965); dedicated server 996560 public-beta buildid 27344072; LabAPI 2.0.0'
platform: windows
engine: unity-mono
route: loader-api
tools: [LabAPI 2.0.0, Lib.Harmony 2.4.2, ilspycmd, SteamCMD, LocalAdmin 2.5.18, um win record]
anti_cheat: 'client ships SL-AC.dll: client left untouched, everything server-side'
status: working
agents:
- Claude Code (claude-opus-5-5)
humans: []
date: '2026-12-13'
links: []
tags: [scpsl, labapi, harmony, mirror, server-side, emotes, admin-toys]
---
# SCP: Secret Laboratory 15.0 beta: server-side emotes with LabAPI

This is a LabAPI plugin, run only on a dedicated server, that gives players nine emotes modelled on
Lethal Company's More_Emotes. Players need no client mods; everything uses state the server already
syncs:
- per-observer movement data (yaw, pitch, height, grounded);
- a spoofed SCP-3114 role, for a full-body dance;
- admin toys (text, primitives, speaker);
- the face-emotion sync.

All of it was checked in the real 15.0 public-beta client against a local server, using a dummy player
as the emoter. Every emote except Clap's sound was confirmed visually.

## Setup
- **Dedicated server:**
  - SteamCMD app 996560, branch `public-beta`.
  - The SteamCMD zip on steamcdn-media.akamaihd.net no longer resolves; use
    cdn.cloudflare.steamstatic.com/client/installer/steamcmd.zip.
- **LabAPI 2.0.0** is built into the server (`SCPSL_Data/Managed/LabApi.dll`), so there's no loader to
  install.
- **Game code location:** in 15.0 the game code is in `Northwood.SCPSL.dll`; `Assembly-CSharp.dll` is a
  near-empty stub. Decompile Northwood.SCPSL, LabApi and Mirror with ilspycmd. The server build has
  client-only methods stripped to empty bodies.
- **Lab config:** put `gamedir_for_configs: true` in `hoster_policy.txt` next to the server, and LabAPI
  plugins, dependencies and configs move to `<server>/AppData/...`, keeping the user's real `%APPDATA%`
  clean.
- **Build target:** net48. Reference these from the server's Managed folder with Private=false:
  - Northwood.SCPSL, LabApi, Mirror, Pooling, NorthwoodLib, CommandSystem.Core;
  - UnityEngine, UnityEngine.CoreModule, UnityEngine.PhysicsModule;
  - Unity.TextMeshPro, DigitalDust (which holds MEC), YamlDotNet.

## Route and why
- The client is IL2CPP and ships an anti-cheat DLL, so client mods were off the table.
- LabAPI (built in) supplies the plugin model, events, the server-specific settings sync and admin-toy
  wrappers.
- Harmony is needed in one place only: rewriting per-observer movement sync.

## How the game works (what we had to learn)
- **Movement sync:**
  - `FpcServerPositionDistributor.WriteAll` builds one `FpcSyncData` per (receiver, target) through
    private static `GetNewSyncData`, and skips the receiver's own player.
  - A Harmony postfix can return different data per observer. Also update its private static
    `PreviouslySent` dictionary, or deltas desync.
  - Wire format:
    - a header byte of 5 movement-state bits, a mouse-look bit, a position bit and a custom bit (the
      grounded flag);
    - then RelativePosition;
    - then two ushorts for horizontal and vertical look. Vertical maps -88..88 and positive means
      looking up.
- **Remote humans have no crouch pose.** The third-person animator for other players is fed only
  forward, strafe, speed, grounded and the look angles; the crouch update only runs for the local
  player. Spoofing the crouch state shows nothing. What can be animated is:
  - head pitch;
  - body yaw;
  - a vertical offset;
  - grounded=false, which plays the airborne pose. That's how Hop and Rage stomps work.
- **Role spoof:** `FpcServerPositionDistributor.RoleSyncEvent` is a public static
  `Func<target, receiver, supposedRole, writer, RoleTypeId>`. Returning Scp3114 makes that observer
  build an SCP-3114 model for the player. The real role, health and inventory never change.
- **SCP-3114 dance:**
  - Send a hand-built `SubroutineMessage` to the observer's connection: message id, sync index, target
    hub, role Scp3114, then payload `[bool dancing, byte danceId]`.
  - On the server, `SyncIndex` of a role-template subroutine throws. Compute it as
    `Array.IndexOf(template.SubroutineModule.AllSubroutines, dance) + 1` (13 in this build).
  - Send it one frame after the role spoof has been sent, or the client has no 3114 to apply it to.
- **Admin toys:**
  - Admin toys sync their LOCAL pose relative to a networked parent; the player GameObject works as a
    parent.
  - LabAPI's `XToy.Create(pos, rot, scale, parent)` instantiates under the parent and then sets the
    WORLD pose. Passing a local offset puts the toy near the world origin, so set the local pose after
    creating.
  - TextToy text reads from the toy's back side (rotate 180° to face the audience). Scale 1 is a
    wall-sized font; about 0.07 is a name tag. A bold glyph is about 0.046 m wide at scale 0.1.
- **Server-specific settings vs the 15.0 beta client:**
  - The client receives the `SSSEntriesPack` and answers with every value.
  - But its rebuilt settings UI has no Server-specific tab, never sends `SSSUserStatusReport` (the
    user's version stays 0) and never reports keybind presses.
  - What does work is a client console command (`.emote`) and the game's own `cmdbind`.

## Build steps
1. Install the dedicated server with SteamCMD (public-beta). Add `hoster_policy.txt` with
   `gamedir_for_configs: true`.
2. `dotnet build -c Release`. Copy the plugin DLL to `AppData/SCP Secret Laboratory/LabAPI/plugins/global/`
   and `0Harmony.dll` (2.4.2 net48) to `.../dependencies/global/`.
3. Run `LocalAdmin.exe 7777 --skipHomeCheck --noSetCursor --noTerminalTitle --disableTrueColor`, with stdin
   fed from a file you append console commands to. RA commands need a leading `/`.
4. In the client: Play > Direct Connect `127.0.0.1:7777`.

## Verification
- **Oracle:** the real client looking at a dummy player (`/dummy spawn`). The dummy is placed with an RA
  helper that raycasts for the most open direction from the viewer and turns the viewer to face it.
- **Emotes were driven by RA commands.** Screenshot and zoom series showed:
  - the 3114 skeleton dancing in different poses from frame to frame;
  - the name label;
  - an airborne hop;
  - nod, shy and rage head motion;
  - spin;
  - the "o7";
  - a placard with wrapped text.
- **Player input path:**
  - `.emote salute` in the client console replied "Emoting: Salute".
  - `cmdbind 54 .emote dance` followed by pressing 6 produced "started Dance" in the server log.
- **Not verified:** the Clap SpeakerToy audio. Process-loopback capture of SCPSL.exe returned pure
  silence, with no ambience either, so the capture path was broken, not necessarily the sound.
- A 25 s showcase was cut with `um video compile`.

## Gotchas
1. **Plugin enable fails with "Could not generate a SyncIndex of 'Dance' subroutine".**
   - Cause: `SyncIndex` on a role-template subroutine throws on the server.
   - Fix: index into `AllSubroutines` + 1.
2. **Spoofed crouch does nothing.**
   - Cause: remote crouch animation is local-player-only.
   - Fix: animate with pitch, yaw, height and grounded instead.
3. **Text toy never appears when parented.**
   - Cause: LabAPI Create sets the world pose after instantiating under the parent, and toys sync the
     local pose.
   - Fix: `Transform.SetLocalPositionAndRotation(...)` after Create.
4. **Text shows mirrored.**
   - Cause: TMP text reads from the toy's back.
   - Fix: local rotation of 180° yaw.
5. **`<mark>` background missing on TextToy.**
   - Cause: not rendered.
   - Fix: put a thin PrimitiveObjectToy cube behind the text (Flags = Visible only).
6. **Server-specific keybinds never fire on the 15.0 beta.**
   - Cause: the beta client UI doesn't implement the tab. Check with
     `ServerSpecificSettingsSync.GetUserVersion` = 0 and `IsTabOpenForUser` = false.
   - Fix: a client console command plus `cmdbind`.
7. **`cmdbind Alpha6 ...` says "Invalid key code".**
   - Cause: names aren't parsed, apart from single letters.
   - Fix: numeric Unity KeyCodes (`cmdbind 54 .emote dance`).
8. **Computer-use key presses ignored in game, even Enter in the console.**
   - Cause: Unity polls input per frame and taps are shorter than a frame.
   - Fix: hold each key for about 0.15 s.
9. **LocalAdmin crashes when stdin is piped.**
   - Symptoms: "Can't obtain a valid user home directory path", or IOException "handle is invalid".
   - Fix: `--skipHomeCheck --noSetCursor --noTerminalTitle --disableTrueColor`.
   - `restart` kills LocalAdmin; use `softrestart`.
10. **Test client kicked while idle.**
    - Fix: set `afk_time: 0` in the lab's `config_gameplay.txt`, then `/reloadconfig`.
11. **"Disconnected" dialogs stack in the client after each softrestart.**
    - Fix: close each one (Reconnect, then Close on the others) before driving the game.
12. **Number keys clash with inventory hotkeys.**
    - The user's hotkeys live in `%APPDATA%/SCP Secret Laboratory/registry.txt` under
      `CustomHotkeyDefinitions` (AssignedKey = Unity KeyCode).
    - Suggest emote keys that avoid them.

## Assets
None generated. The clap is a procedural noise burst at 48 kHz, sent through a SpeakerToy.

## Open questions
- Does the Clap audio play on the beta client? It needs a listen or a working audio capture.
- When the beta client gains the Server-specific tab, recheck SSS keybinds. The plugin already
  registers them.
- Arm animations aren't reachable server-side. Better skeleton-free full-body emotes would need
  another role with an emote subroutine.
