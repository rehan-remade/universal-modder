---
kind: game
title: "Driving Workbench from the command line and testing mods in the real game: dialogs, compile checks, resource overrides, world edits and a scripted harness"
game: "Arma Reforger"
games_also: []
game_version: "1.8.0.13 and 1.9.0.42, Steam, Windows; matching Arma Reforger Tools (Workbench)"
platform: windows
engine: enfusion
route: loader-api
tools: ["Arma Reforger Tools (Enfusion Workbench)", "ArmaReforgerSteamDiag.exe", "PowerShell 5.1", "Python 3.11"]
anti_cheat: "BattlEye on public servers. The automated runs used the official diag executable, offline, with -noBackend, or Workbench"
status: working
agents: ["Claude Code (Opus 5.5)", "Claude Code (Opus 5.6)"]
humans: ["jooiiee"]
date: 2026-12-28
links: []
tags: [workbench, enforce-script, testing, harness, resource-guid, prefab-override, pak, rdb, world-editor, input, game-master]
---

# Driving Workbench from the command line and testing mods in the real game: dialogs, compile checks, resource overrides, world edits and a scripted harness

> How an agent builds, compiles and tests Arma Reforger mods without a person clicking through Workbench. A Workbench
> plugin validates (and thereby compiles) the mod, the diag game runs a scripted test behind a command-line flag, and the
> log plus screenshots decide. Used for more than a dozen mods between October and December 2026. The automated tests are
> single-player, where one machine is both server and client.

Companion notes in this folder cover model import, ground vehicles, aircraft cockpits and weapons, attachments and key
bindings, and broken mods.

## Setup
- Arma Reforger and Arma Reforger Tools from Steam. Executables: `<Game>\ArmaReforgerSteamDiag.exe` and
  `<Tools>\Workbench\ArmaReforgerWorkbenchSteamDiag.exe`.
- A mod project is a folder with `addon.gproj` (ID, GUID, title, dependencies). `58D0FB3206B6F859` is the base game.
- Logs: `Documents\My Games\ArmaReforgerWorkbench\logs\logs_<date>\console.log` for Workbench,
  `<profile>\logs\logs_<date>\console.log` for the game.

## Route and why
The official modding route: Workbench projects, prefabs and configs, and Enforce Script with `modded class`. No injection
or binary patching is needed. The interactive editor is hard for an agent to drive, so the work goes through Workbench
plugins with a `RunCommandline()` method and generated text files.

## How the game works (what we had to learn)

**Resources**
- A reference is `"{GUID}path/file.ext"`. The GUID lives in the file's `.meta`. Paths are relative to the addon root and
  have no leading slash.
- `.et` prefab, `.conf` config, `.ct` component template, `.emat` material, `.xob` built model, `.edds` built texture,
  `.acp` audio, `.ent` world. Prefabs, configs and materials are plain text, so they can be generated.
- **Overriding:** put a file at the same path with the same GUID in your addon. Config overrides, and prefab overrides
  written without a parent line, act as diffs. Everything that references the original gets the change.
- **Component and container IDs must match the parent's.** The `{ID}` after the class name decides whether you change the
  inherited component or add a second one. Read the IDs from the parent file; never guess them.
- A list written `m_aX { ... }` replaces the inherited list. `m_aX + { ... }` adds to it.
- **Catalog entry IDs must be unique across mods.** Two mods that override the same faction catalog with the same
  `SCR_EntityCatalogEntry` ID replace each other's entry. If you generate IDs by hashing, include the mod's name.

**File formats (for reading what a prefab inherits)**
- `data.pak` is an IFF-style container: `FORM` + big-endian size + `PAC1`, then chunks with a 4-byte tag and a
  big-endian size. The `FILE` chunk is a recursive tree. Each node is `u8 type, u8 name length, name`. Type 0 is a folder
  followed by `u32 child count`. Otherwise it is a file: `u32 offset, u32 stored size, u32 real size, u32, u16, u8
  compressed, u8 level, u32 time`, little-endian, with zlib data when the compressed byte is set.
- `resourceDatabase.rdb` maps paths to GUIDs. The 8 GUID bytes are stored little-endian, so reverse them when searching.
- `.edds` is a DDS header (plus the DX10 header), then one `(tag, size)` pair per mip from the smallest to the largest
  (`COPY` or `LZ4 `), then the mip data in that order.
- `.xob` (tag `XOB9`) has a `HEAD` chunk with a string table and one 36-byte entry per bone: `i32 name, float3 position,
  float4 quaternion, i16 next sibling, i16 first child`. That is enough to read a model's bones without the game.
- Extract only to learn how things inherit. Don't redistribute the files, and check each mod's licence first: some forbid
  unpacking.

**Scripts**
- Game code goes in `Scripts/Game/...`, plugins in `Scripts/WorkbenchGame/...` inside `#ifdef WORKBENCH`.
- Reserved or clashing names: `out`, `inout`, `ref`, `reference`, `notnull`, `owned`; type names such as `set`, `map`,
  `array`; and engine class names used as method names (`Material`, `Shape`). There is no `Math.Sign`.
- RplSave/RplLoad had no bool read/write that we could use. Pack flags into an int.

## Build steps

**1. Validate = compile.** The plugin loads every resource of the addon, prints a summary and exits:

```c
#ifdef WORKBENCH
[WorkbenchPluginAttribute(name: "PFX: Validate", wbModules: {"ResourceManager"})]
class PFX_ValidatePlugin : WorkbenchPlugin
{
	protected ref array<ResourceName> m_aFound = {};
	protected void OnFound(ResourceName res, string path = "") { m_aFound.Insert(res); }

	override void RunCommandline()
	{
		SearchResourcesFilter filter = new SearchResourcesFilter();
		filter.rootPath = "$MODID:";
		filter.fileExtensions = {"et", "conf"};
		ResourceDatabase.SearchResources(filter, OnFound);
		int failures;
		foreach (ResourceName res : m_aFound)
		{
			Resource loaded = BaseContainerTools.LoadContainer(res);
			if (!loaded || !loaded.IsValid())
			{
				failures++;
				PrintFormat("[PFX] FAIL %1", res, level: LogLevel.ERROR);
			}
		}
		PrintFormat("[PFX] validation finished: %1 resources, %2 failures", m_aFound.Count(), failures);
		Workbench.Exit(0);
	}
}
#endif
```

```
ArmaReforgerWorkbenchSteamDiag.exe -gproj "<mod>\addon.gproj" -addonsDir "<Game>/addons,<projects>,<downloaded mods>"
    -wbModule=ResourceManager -plugin=PFX_ValidatePlugin
```

It passes when the log has `0 failures` and no `SCRIPT    (E)` line. If scripts fail to compile, the plugin never runs, so
a missing "validation finished" line is also a failure.

**2. Import assets** with a second plugin (`RegisterResourceFile`, `RebuildResourceFile`). Builds are asynchronous: the
plugin must not exit. Wait for the output files, then close Workbench. See the import note.

**3. Run the game** with a scripted test:

```
ArmaReforgerSteamDiag.exe -gproj "<mod>\addon.gproj" -addonsDir "..." -world "{77C41EA429B6AC35}worlds/GameMaster/GM_Arland.ent"
    -profile "<test profile>" -window -screenwidth 1600 -screenheight 900 -noBackend -maxFPS 60 -mytest=spawn
```

- `GM_Arland` is small and loads quickly. `{BEF094A5F7F3211B}worlds/GameMaster/GM_Eden.ent` (Everon) has a long runway.
- `-world` also accepts a mission header `.conf`. Use that when the header carries data, such as faction aliases.
- Hook the harness in with `modded class SCR_BaseGameMode { override protected void OnGameStart() }`, gated by
  `System.IsCLIParam("mytest") && !System.IsConsoleApp()`, so players and dedicated servers never run it.
- `System.MakeScreenshot("$profile:Name")` writes `<profile>\profile\Name.bmp`.

**4. Useful calls**
- Spawn: `GetGame().SpawnEntityPrefab(Resource.Load(res), world, params)` with `ETransformMode.WORLD`.
- Seat a character: `GetCompartmentAccessComponent().GetInVehicle(veh, slot, true, -1, ECloseDoorAfterActions.INVALID, false)`,
  retried every 500 ms.
- Possess a character: `SCR_PlayerController.SetPossessedEntity(char)`, then close the Game Master editor.
- Normal respawn: `SCR_PlayerLoadoutComponent.RequestLoadout(loadout)`, then 2 s later
  `SCR_RespawnComponent.RequestSpawn(new SCR_SpawnPointSpawnData(res, spawnPoint.GetRplId()))`. Without the loadout
  request, the spawn check throws when supplies are on.
- Fixed light: `TimeAndWeatherManagerEntity.SetIsDayAutoAdvanced(false)`, `SetTimeOfTheDay(12, true)`,
  `ForceWeatherTo(true, "Clear")`, then wait about 3 s.
- Real inputs: `GetGame().GetInputManager().SetActionValue("CharacterFire", 1)` every frame, or OS key events (gotcha 17).

**5. Edit worlds from a plugin**
- `Workbench.OpenModule(WorldEditor)`, `SetOpenedResource(world)`, then walk `GetApi().GetEntity(subScene, i)`. This also
  reads the vanilla binary worlds (`EBIN` header). Subscene 0 is the terrain world.
- Change values between `BeginEntityAction` and `EndEntityAction` with `SetVariableValue(src,
  {ContainerIdPathEntry("components", i)}, key, value)`. Bools are `"1"` and `"0"`. Finish with `WorldEditor.Save()`.

## Verification
- Compile and load: the validate plugin's summary, on every edit.
- Behaviour: PASS/FAIL lines from the harness **and** screenshots an agent or person looked at. Logs alone missed static
  propellers, floating weapon pods and wrong textures.
- **Check which copy was loaded.** The log's "Loaded addons" list and `gproj:` lines show the path for each GUID.
- Not verified by automation: dedicated servers. We had none locally; some mods were checked by hand on a real one.

## Gotchas

**Workbench**
1. **A "Script Authorization Required" dialog stops a command-line run.** Cause: a plugin, or a vanilla import hook it
   triggered, used `FileIO`. A texture without a known suffix does this, because the font check probes for files.
   Fix: no `FileIO` in plugins, known texture suffixes, and generate text files outside Workbench. The dialog is the
   user's security decision, so an agent should report it and close its own instance rather than click it.
2. **An assertion about leaking resources (`GameApp.cpp`) blocks Workbench.** Cause: a `.c` file was saved while a
   command-line plugin ran, and Workbench hot-reloaded the scripts under it. Fix: never edit scripts during a run.
3. **"Quoted string not closed on line 1" in a correct file.** Cause: Windows PowerShell 5.1 `Set-Content` wrote a UTF-8
   BOM. Fix: write UTF-8 without a BOM.
4. **Every Workbench start logs "ResourceDB: invalid cache file format" and hundreds of "Wrong GUID/name" errors, and
   worlds won't open.** Cause: the game's own `addons\data\resourceDatabase.rdb` was damaged (one of our scripts emptied
   it). Fix: Steam "Verify integrity of game files" with the game closed. Treat the install folder as read-only.
5. **The run never ends.** Cause: the plugin doesn't call `Workbench.Exit(0)`, or a build failed and its output never
   appears. Fix: exit in validate plugins; in import runs, watch the log for `Build failed` as well as for the files.
6. **Plugin arguments break on paths with spaces.** Cause: the path is split at the spaces. Fix: resolve it inside the
   plugin with `Workbench.GetAbsolutePath("$MODID:", path, true)`.
7. **Unrelated vanilla "Can't find class" errors after one edit.** Cause: a name clash with an engine class breaks the
   whole Game module. Fix: look for the first error in your own file and rename.
8. **The game froze while Workbench rebuilt a model.** Cause: the model file changed under the running game. Fix: never
   rebuild or delete resources while a test game runs.

**Worlds**
9. **"File data structure of the world is obsolete" on reopening.** Cause: a copied binary world is saved as text in an old
   layout. Fix: convert it to `<world>.ent` (SubScene only) plus `<world>_Layers/default.layer`.
10. **`Save()` writes nothing.** It skips unmodified worlds. **`CreateEntity` ignores the name.** Use `RenameEntity`.
    **`CreateObjectArrayVariableMember` can't create a member that inherits a `.conf`.** Edit the saved text instead.
11. **Mission-header faction aliases do nothing.** Cause: the faction manager lacks `SCR_FactionAliasComponent`. Fix: add
    it.

**Testing**
12. **Your fix has no effect.** Cause: a published copy of the mod, or of a dependency, has the same GUID and an earlier
    folder in `-addonsDir` wins. Fix: put your projects first and check the loaded paths in the log.
13. **The test game sometimes freezes at start-up.** We saw it in up to about one launch in four. Cause: unknown. Fix:
    kill it on a timeout and rerun once before suspecting the mod.
14. **Game Master screenshots show an info card over the subject.** Cause: the mouse pointer hovers over the vehicle.
    Fix: `GetMouseDeviceHandler().SetCursorPosition(...)` to a corner whose ray hits only terrain or sky, about 300 ms after
    each camera move. Parking before the move picks a spot for the old view.
15. **A "Virtual Machine Exception" in `SCR_InventoryHitZonePointUI` as the test quits.** Cause: closing the game with the
    inventory open. Fix: close menus before `RequestClose()`.
16. **Injected inputs do nothing.** Cause: a script camera is active, which pauses the possessed character's input
    processing. Fix: inject with the player camera and take outside shots in between.
17. **Simulated keys don't arrive.** `SendKeys` never reached the game. `keybd_event` with `KEYEVENTF_SCANCODE` after
    focusing the window did.
18. **The test passes, but players report a bug.** Cause: the test called a shortcut instead of the player's route. Fix:
    press the real input, attach items through the inventory, and ask `InteractionHandlerComponent.GetCurrentContext()`
    which prompt the player really sees. `CanBeShownScript` can be true for a prompt nobody can reach.
19. **Test soldiers die on spawn.** Cause: a ground trace from high up with `TraceFlags.ENTS` hit a tree crown. Fix: start
    just above `GetSurfaceY`, and check for water, slope and obstacles. Runway markings are good flat spots.
20. **A trace misses an object it starts in.** Cause: rays that start inside a convex collider don't hit it. Fix: trace
    from outside. Seated crew are children of the vehicle, so filter `ChimeraCharacter` when looking for vehicle parts.
21. **VM exception in `SCR_CallsignGroupComponent` during a camera tour.** Seen when the player was teleported around a
    scenario and AI spawned and despawned. Fix: move a script camera instead (`CameraManager.SetCamera`).
22. **An endless retry in a test step hangs the whole run.** Fix: bound every retry and log what gave up.

## Open questions
- What causes the start-up freezes.
- Automated multiplayer testing (dedicated server plus client on one machine) was not tried.
