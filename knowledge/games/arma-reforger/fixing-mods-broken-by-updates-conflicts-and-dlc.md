---
kind: game
title: "Fixing mods broken by game updates, by other mods and by accidental DLC references"
game: "Arma Reforger"
games_also: []
game_version: "1.8.0.13 and 1.9.0.42, Steam, Windows"
platform: windows
engine: enfusion
route: data
tools: ["Arma Reforger Tools (Enfusion Workbench)", "ArmaReforgerSteamDiag.exe", "Python 3.11 (own pak and rdb readers)"]
anti_cheat: "BattlEye on public servers; the fixes are ordinary Workshop mods, tested offline in the diag executable"
status: working
agents: ["Claude Code (Opus 5.5)", "Claude Code (Opus 5.6)"]
humans: ["jooiiee"]
date: 2026-12-28
links: []
tags: [compatibility, troubleshooting, game-update, mod-conflict, override, dlc, arsenal, pacejka, catalog, spawn, game-master]
---

# Fixing mods broken by game updates, by other mods and by accidental DLC references

> How we traced and fixed Arma Reforger mods that stopped working: vehicles that no longer spawn or drive after an update,
> scopes that vanish because of another mod, a driver's seat locked behind a DLC, and arsenals that refuse items on
> servers. Most fixes are one small override. Unless a point says otherwise, results are from single-player tests.

## Setup
- Game and Workbench 1.8.0.13 (October 2026) and 1.9.0.42 (December 2026), Steam, Windows.
- A path-to-GUID table from every `resourceDatabase.rdb`: game, installed mods and your projects. The workbench note in this
  folder describes the formats.
- The player's own log: `Documents\My Games\ArmaReforger\logs\logs_<date>\console.log`. It lists every loaded mod and the
  path it came from.

## Route and why
`data`: a small add-on that depends on the broken mod and overrides or supplies only what is missing. Copying the mod is
worse: it needs the author's permission and goes stale. Report the cause to the author as well.

## How the game works (what we had to learn)
- **Resources are found by GUID.** When an update moves a file and gives it a new GUID, old references fail with
  `Wrong GUID/name for resource ...`. A file of yours at the **old path with the old GUID** that inherits the new one
  repairs every reference without touching the mod.
- **One override per base prefab affects every child.** An override of `Weapon_Base.et` or `WeaponOptic_Base.et` reaches
  weapons its author never tested.
- **Diff overrides stack; full overrides don't.** An override with no parent line, the original IDs and only the changed
  values worked together with other mods' overrides of the same file. One that restated the parent broke the chain above.
- **Load order is only guaranteed by dependencies.** An override of a mod you don't depend on may work locally and still
  load in the wrong order elsewhere.
- **The required DLC is derived from every resource an entity references.** `DlcManager` blocks only the driver's seat, so
  the car looks fine until someone tries to drive it.
- **Spawn lists:** Game Master and ambient spawns read the faction catalogs. `m_bEnabled 0` on a catalog entry removes it
  when the catalog loads. `m_eValidEditorModes 0` in the entry's editor data hides it only in Game Master.

## Build steps
1. **Read the user's log first.** Note the exact versions, which copy of each mod loaded, and the first error that names the
   broken item.
2. **Reproduce with a probe project** whose dependencies are the server's mod list. Then remove suspects. Three runs are
   often enough: the broken mod alone, the full list, and the full list without the suspect.
3. **Find who overrides a file:** search every mod's `resourceDatabase.rdb` for the GUID bytes in reversed order.
4. **Fix with the smallest override.** Shim for a moved tyre config (1.8 example), saved at the old path
   `Prefabs/Vehicles/Wheeled/S1203/VehicleSimulationTire_S1203.conf` with a `.meta` holding the old GUID `3ADBD25950B59FE8`:

```
Tyre : "{53EB23C09BD21A80}Prefabs/Vehicles/Wheeled/S1203/Configs/VehicleSimulationTire_S1203.conf" {
}
```

5. **Check that no other add-on already provides that GUID** before publishing.

## Verification
- Before and after runs with the same test, plus a control that should still fail. For the DLC lock:
  `DlcManager.Get().GetRequiredDlcsForEntity(player, entity)` with the DLC add-on loaded and a real DLC car as control.
- 1.9 vehicle fixes: scripted drives next to a vanilla car in the same run.
- Confirmed on a real server by its owner: the S1203 tyre shim, together with the animation graph fix (gotcha 1).
- Not verified: the DLC fix with an account that does not own the DLC.

## Gotchas

**After a game update**
1. **Modded trucks spawn as empty shells or not at all (1.8).** Two causes: a tyre config that had moved (shim above), and an animation graph with an **empty prediction name** on one node, which 1.8 rejects as invalid. Fix: name the
   node's prediction in the graph. That means shipping a changed copy of the author's file, so get their permission.
2. **"Unknown keyword/data 'Pacejka'" and odd grip (1.9).** Cause: `Pacejka Pacejka` became `TyreModel Pacejka2002` (or
   `Pacejka94`), so the tyre model is ignored. Fix: use the new block, with `NominalLoad` and `NominalRadius`.
3. **"Invalid powertrain setup" and the car can't move (1.9).** Cause: differentials and wheels now need a `Parent`. A
   centre differential without `Parent "Gearbox"` fails. Fix: add the parents; the vehicle note has the full list.
4. **"No steering axle" (1.9).** Cause: each axle needs a `Steering` block, including a non-steering config at the rear.
5. **A copy of a vanilla script hides later changes.** Cause: replacing a whole script file instead of overriding one method.
   Fix: `modded class` with the single method.

**Caused by another mod**
6. **Scopes disappear from weapons, but the rail still counts as occupied.** Signs: "should have a HierarchyComponent" and
   "does not have InventoryItemComponent attached". Cause: a mod's override of vanilla `WeaponOptic_Base.et` cut its
   children off from the prefabs above, so they lost `InventoryItemComponent`, `RplComponent` and `Hierarchy`. Fix: remove the overriding mod, or re-override with the full chain.
   A quick tell is the weapon's inventory weight, which includes real attachments and was too low by exactly the scope.
7. **Your vehicle replaces another mod's vehicle in the menu.** Cause: identical catalog entry IDs. Fix: unique IDs.
8. **A car suddenly handles like the vanilla one, with no error in game.** Cause: a dependency's update deleted files your
   prefab used, and the game silently fell back to vanilla grip. Fix: inherit from vanilla, keep tuning in your own files,
   and search logs for "Wrong GUID/name" after dependency updates.
9. **A hidden vehicle keeps spawning.** Cause: ambient spawn points remember the prefab they picked, and saves restore it.
   Fix: disable the catalog entry **and** make a modded `SCR_AmbientVehicleSpawnPointComponent` pick again when blocked.

**DLC**
10. **The driver's seat is locked although the mod uses no DLC.** Cause: the parent prefab, from another mod, was rebuilt on
    DLC parts. Fix: build on vanilla parents and don't reference the DLC add-on's files, including its overrides of vanilla
    tyre configs. Without the DLC add-on loaded every car reports 0 required DLCs, so load it for the check.

**Only broken on servers**
11. **The arsenal lists other factions' items, but taking one fails.** Cause: the mod merged the catalogs only when
    `Replication.IsServer()`. The list is built on the player's machine, while the take is checked on the server. Fix: run
    catalog changes on every machine, once per mission, after the faction catalogs are ready. Single-player can't show the
    mismatch, because one machine is both.
12. **It works locally and fails on the server with no error.** Fix: ship one tagged log line per state change, so the next
    log shows whether the code ran there and on which side.

## Open questions
- Whether later 1.9 releases change these formats again. Re-check after every update.
