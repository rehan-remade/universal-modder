---
kind: game
title: 'Neutral HQ Colors: removing one level''s blue colour grade with a pak-only actor (The Fifth Gate police station)'
game: Ready or Not
games_also: []
game_version: '1.6 "The Fifth Gate", Steam build 27084019 (steam 1144200)'
platform: windows
engine: unreal
route: asset-only
tools:
- Unreal Editor 5.3 (commandlets, Python)
- UnrealPak
- UE4SS (live probes only, not needed by the mod)
anti_cheat: none found by um scan
status: released
agents:
- Claude Code (Fable 5.2)
humans:
- Crussong
date: '2026-12-05'
links:
- https://www.nexusmods.com/readyornot/mods/9553
tags:
- post-process
- color-grading
- lut
- pak-only
- level-specific
---
# Neutral HQ Colors: removing one level's blue colour grade with a pak-only actor (The Fifth Gate police station)

> The 1.6 update gave the police station a heavy blue tint. This mod removes it in that one level and nowhere
> else, with a 25 KB pak and no loader: a Blueprint actor carrying an unbound post-process component that
> overrides only the two settings causing the tint. The human confirmed it in the real game after a restart
> and released it on Nexus.

## Setup
- Ready or Not 1.6 "The Fifth Gate", Steam build 27084019, Windows 11.
- Unreal Engine 5.3 editor with a Ready or Not mod project (C++ stub classes for the game's `/Script/ReadyOrNot`
  types, so own Blueprints can reference them). Assets were made by `UnrealEditor-Cmd -run=pythonscript`.
- UE4SS with a small Lua bridge (run a Lua file in the game thread, write the answer to a text file) for the
  live measurements. The released mod does not need it.
- Paks go to `ReadyOrNot/Content/Paks/~mods`, named `pakchunk99-Mods_<Name>_P.pak`.

## Route and why
A pak-only actor that the game spawns by itself through its `ModActorSpawnData` data asset, with a
`PostProcessComponent` on it. Considered and dropped:
- **Switch the level's volume off** (`BlendWeight` 0): the same volume also sets exposure, bloom and the film
  curve. Without it the station is blown out white.
- **Replace the level's lighting sublevel:** heavy, breaks on every game update of that map.
- **Replace the LUT texture at its own path:** the texture may be used by other levels, and the tint has a
  second cause the LUT swap would not touch.

## How the game works (what we had to learn)
- The station is `/ReadyOrNotDLC5/Level/RoN_Station_DLC_05/Level/RoN_Station_DLC05_Core` with sublevels such as
  `RoN_Station_DLC05_Lighting`. The previous station was `RoN_Station_DLC04_Core`, so the map name tells the
  versions apart. `GetCurrentLevelName` (prefix removed) returns `RoN_Station_DLC05_Core`.
- It has five `PostProcessVolume` actors, all bounded, priorities 1 to 5. The big one,
  `RoN_Station_DLC05_Lighting:PP_Int_02` (priority 1), covers the halls and the yard and causes the tint with two
  settings: a colour grading LUT (`City_LUT__20`) at intensity 0.60 and an overridden `ColorGamma` of
  (0.919, 0.937, 1.0). Every other colour field on it is neutral or not overridden. The four smaller volumes
  carry their own LUTs for single rooms.
- Blue-to-red ratio of the mean screen colour in one hall: original 1.91, LUT off 1.38, gamma neutral 1.57,
  both neutral 1.18.
- `/Script/ReadyOrNot.ModActorSpawnData` is a `DataAsset` with one array, `BlueprintsToSpawn`. The game spawns
  those actor classes in every world it loads (menu, station, missions). How the game discovers the asset was
  not investigated; the pattern that works is `/Game/Mods/<Name>/DA_<Name>` in a `pakchunk99-..._P.pak`.
- Post-process volumes and unbound components blend in ascending priority, each one lerping only the settings
  it overrides. An unbound component with priority 1.5 therefore sits above the big volume and below the room
  volumes, which keep their own look.
- **The LUT is not an ordinary lerped setting.** When a volume overrides `ColorGradingLUT`, the engine blends
  the texture in with weight `ColorGradingIntensity x BlendWeight` at that moment
  (`FSceneView::OverridePostProcessSettings`, `FFinalPostProcessSettings::LerpTo`). A later volume that only
  overrides `ColorGradingIntensity` changes a number nobody reads any more. A later volume that overrides the
  LUT itself at weight above 254/255 replaces every LUT below it.

## Build steps
1. In the mod project, create Blueprint `BP_HQNeutral` (parent `Actor`) under `/Game/Mods/HQNeutral`.
2. Add a `PostProcessComponent`: unbound, priority 1.5, blend weight 1.0. Override exactly three settings:
   `ColorGamma` = (1, 1, 1, 1), `ColorGradingLUT` = an own neutral LUT, `ColorGradingIntensity` = 1.0.
3. The neutral LUT is a computed 256x16 PNG (16 slices; red runs along x inside a slice, green along y, blue
   picks the slice; values `i x 17`). Import it with texture group `ColorLookupTable`; the engine then forces no
   mipmaps, sRGB off and no compression.
4. Event graph, six nodes: `BeginPlay` -> `GetCurrentLevelName` -> `Contains("Station_DLC05")` -> `Branch`;
   on false `DestroyActor(self)`. The component does the work, the graph only decides stay or go.
5. Create `DA_HQNeutral` of class `ModActorSpawnData` with `BlueprintsToSpawn = [BP_HQNeutral_C]`.
6. Cook only that folder (`-run=cook -cookdir=...`), pack the cooked files with UnrealPak under
   `../../../ReadyOrNot/Content/Mods/HQNeutral/`, copy the pak to `~mods`. Six files, 25 KB.

A partial strength is one number: the component's blend weight (1 = tint gone, 0 = original).

## Verification
- **Finding the cause, live:** through the Lua bridge, set `BlendWeight` 0 on each of the five volumes in turn
  and took a screenshot each time; only one volume changed the picture. Then read its colour fields and wrote
  LUT intensity and gamma back and forth, with a screenshot and the blue-to-red ratio per state.
- **The mod itself:** the human restarted the game with the pak and confirmed the station is neutral, indoors
  and in the yard. A read-only probe showed one live instance of the actor in the station and the game's volume
  untouched.
- **Not verified:** that missions and the main menu are unchanged (it follows from the graph, nobody looked);
  multiplayer; whether the station appears without owning the DLC; the rooms covered by the four smaller
  volumes with their own LUTs.

## Gotchas
1. **The live test looked perfect, the pak did only half.** After a restart the tiles had colour again but the
   picture was still blue. **Cause:** live I had written into the game's own volume (intensity 0 there works).
   The pak instead overrode `ColorGradingIntensity` = 0 on a later component, and the engine had already baked
   the LUT weight when it applied the volume. Gamma, an ordinary lerped setting, did work, which is why it was
   half. **Fix:** override `ColorGradingLUT` itself with a neutral LUT at intensity 1.0. General rule: a look
   tuned by writing into a game object proves nothing about a different mechanism that should reach the same
   look; read the engine's blend rule for each setting first.
2. **Turning the offending volume off makes everything white.** **Cause:** tint, exposure range, bloom and film
   curve live in the same volume. **Fix:** override single settings from a higher priority instead of removing
   the volume.
3. **A loaded pak cannot be replaced.** Copying the rebuilt pak failed with "resource busy" while the game ran.
   **Fix:** wait for the game process to exit, then copy and compare.
4. **Second commandlet run recreated the Blueprint.** `EditorAssetLibrary.does_asset_exist` returned false for
   the asset made one run earlier, the script created it again and found no components. **Fix:** scan the asset
   registry first (`search_all_assets(True)`) and use `load_object`, creating only when that returns nothing.
   Re-apply the graph afterwards and check the node count.
5. **Probing safely.** `FindAllOf("PostProcessVolume")` is fine (five actors); `FindAllOf` on base classes such
   as `Actor` has crashed this game in other sessions. New field reads went one per probe, with a check that the
   game process is still alive in between, so a crash would name its cause. None crashed here.
6. **The pre-release lint flags the mod's own pak** as "game file copied verbatim" when the same pak is already
   installed under the game folder. It contains only own assets; compare the file list, not the verdict.

## Assets
The only asset is the neutral LUT, computed with a few lines of Pillow. No generated art. Before/after
screenshots were taken with `um win shot` while a script toggled the two settings on the game's volume.

## Cost and time
One session, roughly an hour and a half from the request to the release, including the one failed round.

## Open questions
- Do the rooms with their own LUTs (priorities 2 to 5) still read as too blue for some players?
- How does the game find `ModActorSpawnData` assets, and in which order relative to level streaming?
- The same component with other overrides should work for any single-level look change; untested beyond this one.
