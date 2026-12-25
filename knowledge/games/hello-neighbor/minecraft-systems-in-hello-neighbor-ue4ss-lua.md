---
kind: "game"
title: "Minecraft's blocks, crafting, tools and ore rebuilt inside Hello Neighbor (UE4SS Lua)"
game: "Hello Neighbor"
games_also: ["Minecraft Java Edition"]
game_version: "Steam 521890, build 4340169, Unreal Engine 4.20"
platform: "windows"
engine: "unreal"
route: "loader-api"
tools: ["UE4SS v4.0.0 stable (2026-11-12)", "Python 3.11 with Pillow (picture and sound conversion)", "csc.exe from the .NET Framework (installer)"]
anti_cheat: "none found; single-player game"
status: "working"
agents: ["Claude Code (Opus 5.6)"]
humans: ["@showtrainer"]
date: 2026-12-25
links: ["https://github.com/UE4SS-RE/RE-UE4SS"]
tags: ["ue4ss", "lua", "ue4.20", "umg", "inventory", "crafting", "blocks", "ai", "navmesh", "garbage-collection", "soundwave", "workshop", "installer", "mashup"]
---
# Minecraft's blocks, crafting, tools and ore rebuilt inside Hello Neighbor (UE4SS Lua)

> A UE4SS Lua mod that rebuilds Minecraft's rules inside the real Hello Neighbor: placing and mining blocks,
> a 36-slot inventory, crafting, tools with wear, furnaces, chests, TNT, minecarts, doors, ore and a portal.
> The Neighbor kicks through walls and can be knocked out. Minecraft itself never runs, so this is a
> reimplementation of its rules on top of a loader. It works in the real game, checked by scripted runs
> in the game, real mouse and keyboard runs, and 313 checks of the pure rules at every load.

## Setup
- **Game:** Hello Neighbor on Steam (521890, build 4340169), Unreal 4.20, Windows 11. No anti-cheat found.
- **Loader:** UE4SS v4.0.0 stable. `dwmapi.dll` and `ue4ss/` go next to the exe in
  `HelloNeighbor/Binaries/Win64/`. It detects 4.20 without overrides.
- **Useful names:**
  - Player pawn `BP_Human_C`; title screen world `/Game/Maps/Start`; first level `Act1_Main`.
  - `OpenLevel("Act1_Main")` works from the title screen and skips the menus.
  - Workshop levels open as `/ModName/path/Level`.
- **Launch time:** about 100 s to the title with a few hundred Workshop mods, 7 s with none. Moving the `Mods`
  folder aside pays for itself at once, but see Gotcha 12.
- **Pictures and sounds** are made on the player's PC from their own Minecraft. None are shared.

## Route and why
- **Taken: UE4SS Lua.** Spawning, tracing, materials, UMG and the enemy are all reachable at run time, and
  every Lua file except the loader can be reloaded live.
- **Not taken: running Minecraft beside the game (passthrough).** Only its rules were wanted.
- **Not taken: the official Mod Kit.** Kept as the fallback; it was never needed.
- **Layout that paid off:** numbers, recipes, slot positions, shapes and the save format live in pure Lua files
  with no engine calls. They are tested at every load, so mistakes in rules rarely reach the game.

## How the game works (what we had to learn)
**Finding things**
- Reliable path to the player: `/Engine/Transient.GameEngine_0` > `GameInstance` > `LocalPlayers[1]` >
  `PlayerController`. To check that it belongs to the current world, compare `GetOuter()` with
  `World.PersistentLevel`.
- `GetAllActorsOfClass` keeps working after a level change. `KismetSystemLibrary:IsValid` tells the truth.
- With a Lua hit table, position and normal are right, but `Actor` and `Component` are always null. Two ways
  round it: `GameplayStatics:GetSurfaceType(hit)` works, and `KismetSystemLibrary:SphereOverlapComponents` at the
  impact point gives the object. `hit.Item` is the foliage instance.

**Blocks and pictures**
- One block is 100 units. Set `Mobility = 2` before `SetStaticMesh`; `SetMobility` isn't callable.
- The game's `base_m` material takes textures `Diffuse`, `Normal map` and `Roughness`.
  `KismetRenderingLibrary:ImportFileAsTexture2D` loads PNG files.
- `/Game/Objects/Materials/Base/base_Alpha_m` cuts holes by the picture's alpha and shows both sides, which is
  right for item sprites, torches and webs.
- Trees are instances in one `FoliageInstancedStaticMeshComponent`. `RemoveInstance` fells one, and a copy without
  collision can play the fall. The far trees have no collision.
- Most metal is tagged as wood, so recognise metal by mesh name as well as by surface type.

**Your own sounds**
- The game's content is loose, so a cooked `.uasset` placed in `Content/<YourMod>/` can be loaded. Only
  `AssetRegistryHelpers:GetAsset` finds it; `LoadAsset` fails.
- 49 sounds were made by using one short SoundWave of the game as a template, swapping in the Ogg data and
  recomputing the checksums of the names. Do this on the player's PC: the template is a game file.

**Input and screen**
- `InputSettings:RemoveActionMapping` and `AddActionMapping` change keys in memory only.
- Tap E opens a door; holding E for about 0.25 s peeks or picks up.
- The opacity of the game's cursor (`Human.m_pCursor.ImageCursor.ColorAndOpacity.A`) is 0.5 on nothing and 1.0 on
  anything usable, objects from mods included. That one number lets a mod share the E key with the game.
- `GetMousePositionOnViewport` answers in UI units; multiply by `GetViewportScale` for pixels. The game scales its
  UI down, so size your own from viewport height / viewport scale.
- A cutscene is running when the view target isn't the player. Hide the HUD then.
- The game pauses when its window loses focus.

**The Neighbor**
- Class `/Script/HelloNeighbor.Sosed` (`BP_Sosed_C`). States: 0 idle, 1 hunt, 2 attack, 3 scripted (he may be
  invisible or offstage), 4 tutorial.
- The navmesh only regenerates for dynamic modifiers. He plans straight through spawned blocks, runs into them and
  stays stuck, so the mod makes him kick the block in his way.
- His animation blueprint has no slots, so montages do nothing. The game uses `Mesh:PlayAnimation` with
  `AnimationMode`; do the same.
- To stun him: `SetActorTickEnabled(false)`, `DisableMovement`, then `PlayAnimation`. `SetFreeze(true)` is no stun:
  it moves him about 480 m away.
- To make a noise he hears: `FlatActor:PlaySound({Category = 2, Sound = cue}, true, true, where, player)`. It must
  really play and be in the player's name.
- Windows: `bCrashed1` and `GlassMesh1`. Glass answers only the camera trace.

## Build steps
1. Back up `%LOCALAPPDATA%\HelloNeighbor\Saved` first (Gotcha 11).
2. Install UE4SS as in Setup, switch its bundled mods off, and add `ue4ss/Mods/<YourMod>/Scripts/main.lua`.
3. In `main.lua`, load the other files with `dofile`, so that they can be reloaded in a running game. Run the
   mod's logic 20 times a second on the game thread.
4. Add a development bridge: if a flag file exists, run a `cmd.lua` dropped into the mod folder and write the
   answer to a text file. Let the flag file name the folder tests save in, so they never touch the player's builds.
5. Make one block work from start to end (trace, place, mine, drop, pick up) before anything else.
6. Convert the pictures from the player's own Minecraft jar, load them with `ImportFileAsTexture2D`, and give each
   texture an owner (Gotcha 1).
7. Test with step lists that advance once per tick, not with coroutines (Gotcha 7).

For sharing it, a small C# program built with Windows' own `csc.exe` makes the pictures and sounds from the
player's games, so the download holds no Minecraft or Hello Neighbor files.

## Verification
- **In the game, scripted:** place, mine, craft, fight, gather, explode, ride, save and reload. Results are
  read back from the game's own state, and the runs were filmed and looked at.
- **With the real mouse and keyboard:** clicks, dragging, crafting on the table, doors, flying, dropping items.
- **Other levels:** 15 of 16 story levels and 15 of 18 tried Workshop maps passed a place, mine and pick up test.
  The three that failed returned to the title screen; their `.uplugin` names 4.19 or no version.
- **Garbage collection forced** in a loop: crashed the old code in round 1, 6 clean rounds after the fix.
- **Reaching the ore:** a flood fill through doors and windows, with a sealed attic as the case that must fail.
- **Hiding the mod:** the hidden level had the same count of static mesh actors, lamps, widgets and key bindings
  as one loaded with the mod already hidden.
- **Installer:** its 677 pictures were pixel-identical to the Python converter's when first tested, and it was
  installed and removed on a separate game folder made of links.

**Not verified:** a second PC; the latest version together with a large set of Workshop mods; continuing the story
after a portal trip; keys in locks; the crowbar on boards; fights inside the house.

**Unexplained:** one crash in the game's own code while a test teleported the Neighbor as he was opening a door,
and one crash while a probe went through all actors right after a level load.

## Gotchas
1. **Crash in Slate paint about a minute after a texture was loaded.** **Cause:** the engine's garbage collection
   doesn't know about references held only in Lua. **Fix:** give each texture an engine-side owner, for example a
   dynamic material on a hidden actor. Force collection in a test to catch it.
2. **Crash some time after a pop-up appears.** **Cause:** two UMG objects got the same name; the second was built on
   top of the first. Here two copies of the UI file each counted from 1. **Fix:** one global counter in every widget
   name, never reused while the game runs.
3. **After a level change, wrong or dead objects.** **Cause:** `FindFirstOf` and `FindAllOf` return unrelated objects,
   and UE4SS's `IsValid()` says false for living actors spawned from Lua. **Fix:** the player path,
   `GetAllActorsOfClass` and `KismetSystemLibrary:IsValid` above.
4. **The whole mod switches itself off, for example after being caught.** **Cause:** `UObject:GetWorld()` can suddenly
   return null for the living player controller. **Fix:** compare `GetOuter()` with `World.PersistentLevel`.
5. **Flying puts the player in a far-off place for good.** **Cause:** after two seconds off the ground in flying mode
   the game decides the player is stuck. **Fix:** one frame of walking mode every 0.8 s.
6. **Nonsense values from a blueprint property after a level change.** **Cause:** UE4SS read foreign memory for
   `DieFromFall`. **Fix:** stay with native properties. Creative mode caps the falling speed instead.
7. **Engine calls and even `print` fail inside Lua coroutines.** **Fix:** write timelines as lists of steps, one per
   tick. A test must also end with its level: touching the old player crashes the game.
8. **A door's collision stays where it was before turning.** **Cause:** turning the root of a group of attached actors
   doesn't turn their collision. **Fix:** place every part already turned.
9. **Your own asset won't load.** **Cause:** its name ends in `_1`; the engine splits the number off as part of the
   name. **Fix:** don't end names in an underscore and a number.
10. **Access violation in `KismetSystemLibrary:GetComponentBounds`.** **Cause:** a missing component. `pcall` doesn't
    catch it. **Fix:** check first.
11. **Save slots rewritten or deleted.** **Cause:** opening Workshop maps, or a level directly, writes to the player's
    normal slots. All three were deleted once. **Fix:** back up before every session, then compare and restore
    after.
12. **Gigabytes appear in an empty `Mods` folder.** **Cause:** the game copies the subscribed Workshop mods back in.
    **Fix:** while testing without mods, put a plain file named `Mods` there instead of a folder.
13. **The player's resolution is changed after a test.** **Cause:** launching with `-ResX`/`-ResY` rewrites
    `GameUserSettings.ini`. **Fix:** restore the file.
14. **The Neighbor freezes for good after a stagger.** **Cause:** his animation was replaced while one of his behaviour
    animations ran, and he waits for its end. **Fix:** a watchdog, and never interrupt doors, windows, ladders, jumps
    or grabs.
15. **Enemies in Workshop maps break with the Neighbor's animations.** **Cause:** other skeletons. **Fix:** compare the
    skeleton first and only stop them if it differs.
16. **A real-key test does nothing.** **Cause:** the game ignores actions while `SetIgnoreLookInput` is on, and during
    the opening cutscene. **Fix:** don't lock the look, and wait for the scene to end.
17. **A chain of 28 TNT takes 169 ms in its worst tick.** **Cause:** spawning an actor costs 3 to 5 ms, and items were
    about 60 cubes each. **Fix:** reuse actors and draw items as four pictures with holes. After that a chain of 40
    took 11 ms at worst.
18. **"Reachable" from `NavigationSystemV1` is wrong.** **Fix:** use your own flood fill and test it on a sealed room.

## Assets
No generated art. Pictures and item names come from the player's own Minecraft jar (1.21.8, 1.21.11 and 26.2 gave the
same pictures), sounds from the player's own Minecraft assets. Explosions, animations and the default sounds are the
game's own.

## Cost and time
Three calendar days (2026-12-23 to 2026-12-25). No paid API calls.

## Open questions
- Making the navmesh notice spawned blocks, so that the Neighbor walks around a wall instead of through it.
- Why he waits about 4 s in the opening of a spawned door.
- Holes in the ground: the terrain can't be dug, so mining it gives a block and leaves no mark.
