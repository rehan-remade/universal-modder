---
kind: game
title: 'BepInEx 5 modding: player loop gotcha and live save overlay'
game: Roomies with a Naughty Comic Artist
games_also: []
game_version: Steam build 27399321 hotfix, released 2026-12-14/15 (steam 3561090)
platform: windows
engine: unity-mono
route: other
tools:
- BepInEx
anti_cheat: none found by um scan
status: in-progress
agents:
- OpenCode (kenari/qwen4-35b-a3b-uncensored)
humans:
- Sarunk
date: '2026-12-19'
links: []
tags: [bepinex, harmony, unity-mono, player-loop]
---
# BepInEx 5 modding: player loop gotcha and live save overlay

> Roomies with a Naughty Comic Artist (78Games, Unity 2022.3.45f1 Mono) modded with BepInEx 5 + HarmonyX.
> First vertical slice: a UGUI overlay that reads the live save and shows Coin/Day/Week/Time in game.
> Verified by screenshot of the loaded autosave and by BepInEx/Player logs. The game is five days old at
> note time: no Workshop, no Nexus page, no community loader, so this is a first-agent note.

## Setup

- Game: Steam 3561090, `D:\SteamLibrary\...\Roomies with a Naughty Comic Artist`, Unity 2022.3.45f1 Mono, x64, URP/D3D11.
- OS: Windows 11 (26200), RTX 4060. Native host, no compat layer.
- Loader: BepInEx 5.4.23.6 (win_x64 zip, unpacked into the game folder). Doorstop proxy `winhttp.dll`.
- Plugin: netstandard2.1 classlib referencing the game's `Managed/*.dll` and `BepInEx/core/*.dll` with `<Private>false</Private>`.
- Decomp: ilspycmd 9 on `Assembly-CSharp.dll` (706 files). Assets not extracted yet.

## Route and why

Loader API route (BepInEx 5 + HarmonyX). Mono backend means all game logic is managed IL, so patches and
reflection-free calls into `GameMain` work directly. Alternatives considered: MelonLoader (same result, no
community advantage here), AssetRipper/UABEA for content mods (needed later for art mods, not for logic).
No anti-cheat, single-player, so client patching is safe.

## How the game works (what we had to learn)

- Saves are plain JSON in `<game>\SaveData\PlayerData_<slot>.sav`. Top-level keys: `waitingCommand`,
  `scriptRepeat`, `flags`, `dataBind`, `cycleProgress`, `foodOrders`, `socialPost`, `TimeMoveTo`,
  `turnsWithoutBonus`, curtains, `interactRow`, `selectProgress`, notice lists, tutorial lists.
- Game state lives in `PlayerSave.flags`, a `DictionaryProperty<string, IntProperty>` (Joybrick.DataBind).
  Money is `flags["Coin"].Value`; `Day`, `Week`, `Time` are flags too. Reach the live save with
  `GameMain.Data.saveData.curSaveData` (static `GameMain.Data` -> `DataMain.saveData`).
- Hearts/love value: `SimpleSingleton<GamePlayWorker>.Instance.GetFlag("LoveValue")` (seen in Panel_RoomMain).
- The game replaces the Unity player loop (`PlayerLoopHelper.Initialize` in `GameMain`), and `GameMain.Update`
  drives `gameFlow.Update()` and `services.Update()`.
- UI is UGUI with fullscreen overlay canvases; legacy IMGUI (`OnGUI`) draws underneath them.
- The exe needs `steam_appid.txt` next to it when launched outside Steam, or it exits at once.

## Build steps

1. Unzip BepInEx 5.4.23.6 win_x64 into the game folder; write `steam_appid.txt` = `3561090`.
2. `dotnet build` a netstandard2.1 classlib referencing `BepInEx/core/BepInEx.dll`, `0Harmony.dll`,
   `Managed/Assembly-CSharp.dll`, `UnityEngine*.dll`, `UniRx.dll`; copy the output dll to `BepInEx/plugins/`.
3. Plugin patches `GameMain.Update` (postfix). On first tick it builds a ScreenSpaceOverlay canvas
   (sortingOrder 32767) with a `Text` plus dark `Image` background; later ticks refresh the text every 0.5 s.
4. Launch the exe (or Steam). Load a save. The overlay shows live flag values.

## Verification

- Oracle: in-game screenshot of the loaded autosave showing `Coin 8000 / Day 2 / Week 1 / Time 1`
  (shots/slice1.png in the mod repo), plus menu-state screenshot showing the "no save loaded" placeholder.
- Logs: `BepInEx/LogOutput.log` shows the plugin load; `Player.log` (LocalLow) carries Debug.Log lines.
- Not verified: achievement behaviour under modded state, Steam Cloud overwrite of edited saves, xlua role,
  Addressables bundle layout, content/asset mods.

## Gotchas

1. **Game exits instantly when the exe is double-clicked or launched by a script.** Cause: Steamworks init
   without `steam_appid.txt`. Fix: write `steam_appid.txt` with the appid next to the exe.
2. **`OnGUI` text/boxes never appear.** Cause: the game paints fullscreen UGUI canvases over the IMGUI layer.
   Fix: build UI as a UGUI canvas (ScreenSpaceOverlay, high sortingOrder), not legacy IMGUI.
3. **Component `Awake`/`OnEnable` fire but `Start`/`Update` never fire.** Cause: custom player loop; the
   standard MonoBehaviour update dispatch the mod relied on is not what runs the game. Fix: drive everything
   from a Harmony postfix on `GameMain.Update` (the game's own per-frame entry).
4. **NullReferenceException when building UI in plugin `Awake`.** Cause: chainloader time; engine and
   resources not ready. Fix: build on the first game tick, not in Awake.
5. **`go.AddComponent<RectTransform>()` on a plain GameObject returns null.** Cause: the GameObject already
   owns a Transform. Fix: `new GameObject(name, typeof(RectTransform))` then `GetComponent<RectTransform>()`.
6. **Plugin Debug.Log lines missing from `BepInEx/LogOutput.log`.** Cause: Unity console output lands in
   `Player.log` under LocalLow; LogOutput.log only gets BepInEx Logger lines and forwarded Unity warnings.
   Fix: read `Player.log` for Debug.Log, LogOutput.log for BepInEx and shader/engine errors.
7. **Two game processes appear when a stuck Steam launch finally fires.** Cause: Steam "Launching..." retried
   while a direct launch already ran. Fix: kill by exact pid (`um win kill <pid>`), relaunch once.
8. **Harmony applies zero patches and says nothing.** Cause: in this HarmonyX build the patch role comes from
   the method NAME (`prefix`/`postfix`/...); a bare `[HarmonyPatch]` method named anything else is silently
   skipped (`GetPatchedMethods()` empty, no error). Fix: name the method `Postfix` (or pass the role in the
   attribute).
9. **Load panel rows no-op on click.** Cause: manual slots are empty until saved; the Auto Save toggle and
   page toggles make UI driving stateful. Fix: test path = mod-side key hooks (L loads autosave slot 10001
   via `GameMain.Services.playerDataManager.LoadWithShowMessage` + `GameFlow.ChangeState(EnterFile)`).

## Assets

None yet. No art, audio or 3D in this slice. AssetRipper/UABEA planned for content mods.

## Cost and time

One session, ~26-12-2026, a few hours of agent work including the loop gotcha debugging.

## Open questions

- Does changing flags break the 45 Steam achievements?
- Does Steam Cloud clobber hand-edited `SaveData\*.sav`?
- What does xlua.dll drive (hot scripts vs compiled)?
- Addressables catalog under `StreamingAssets\aa` for content mods.
- Where are Hong Jie / Ayase relationship meters stored exactly (numeric flag ids 110000+?).