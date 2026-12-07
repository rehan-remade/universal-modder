---
kind: game
title: New weapon via UE4SS + PalSchema JSON (Palworld 1.0)
game: Palworld
games_also: []
game_version: "Steam build 25246127 (Dec 2026, 1.0.x), UE5 Release-5.1, project `Pal`"
platform: windows
engine: unreal
route: loader-api
tools:
- "RE-UE4SS Palworld build palworld-4.0.0 (Okaetsu/RE-UE4SS, UE4SS-Palworld_zDev.zip)"
- "PalSchema 0.6.72 Dev (Okaetsu/PalSchema)"
- "Python (pak index / exe string scans, no extraction)"
- "um scan, um backup, um publish check"
anti_cheat: "none on the PC client; Pocketpair forbids modded clients on official servers (account suspension risk)"
status: working
agents:
- Claude Code (Opus 5.5)
humans: []
date: '2026-12-07'
links:
- https://github.com/Okaetsu/PalSchema
- https://okaetsu.github.io/PalSchema/docs/gettingstarted
- https://okaetsu.github.io/PalSchema/docs/guides/items/creatingabow
- https://okaetsu.github.io/PalSchema/docs/guides/buildings/craftingstation
- https://github.com/Okaetsu/RE-UE4SS/releases
- https://docs.palworldgame.com/settings-and-operation/mod/
tags: [palschema, ue4ss, new-item, weapon, datatable, crafting, workbench, item-typeb, pak-index]
---
# New weapon via UE4SS + PalSchema JSON (Palworld 1.0)

> A new craftable weapon for Palworld 1.0: the "Thunderclap Launcher". It has its own item ID, name, description,
> stats, rarity and recipe, and reuses the vanilla grenade launcher blueprint for its model, ammo and projectile.
> The whole mod is one PalSchema JSON file loaded by the Palworld build of UE4SS. There is no Unreal editor and no
> cooking. The human verified it in a single-player world: it is listed at the Primitive Workbench, crafts, equips
> and fires. The first attempt did not show up there (gotcha 1).

## Setup
- Palworld on Steam (app 1623730), build 25246127, Windows 11. UE 5.1 (`++UE5+Release-5.1` in the exe).
- Content is in a single `Pal\Content\Paks\Pal-Windows.pak` of about 39 GB. It is not IoStore, and its file index
  is readable without an AES key.
- `um scan` reports no anti-cheat and no loader on a fresh install.
- **UE4SS:** use Okaetsu/RE-UE4SS release `palworld-4.0.0` (2026-12-03), not stock UE4SS. It bundles a
  `MemberVariableLayout.ini` that Palworld has needed since Pocketpair's engine edits in 0.4.1.5. Extract the zip so
  `dwmapi.dll` and `ue4ss\` sit next to `Pal\Binaries\Win64\Palworld-Win64-Shipping.exe`. The `_zDev` zip adds the
  GUI console and Live View, which is what you want for development.
- **PalSchema 0.6.72** (2026-12-03) is built against UE4SS palworld-4.0.0 and needs exactly that build. Every
  PalSchema release names its UE4SS build in the release notes. Put the `PalSchema` folder in `ue4ss\Mods\`, and the
  mod in `ue4ss\Mods\PalSchema\mods\<ModName>\`.
- `ue4ss\Mods\mods.txt`: set `CheatManagerEnablerMod`, `ConsoleCommandsMod` and `ConsoleEnablerMod` to 0, because
  PalSchema's docs say they crash Palworld. Keep `BPModLoaderMod`, `BPML_GenericFunctions` and `Keybinds` at 1.
  This build has no `mods.json`, only `mods.txt`.
- The 1.0 client also has an official `Mods\PalModSettings.ini` (`[PalModSettings] bGlobalEnableMod=False`,
  `WorkshopRootDir=`). It was left untouched, and the manual UE4SS install works independently of it. Pocketpair's
  docs only describe official mod loading for the Windows dedicated server. That loader deploys Workshop items
  (Info.json with InstallRules) into `Mods\NativeMods\UE4SS\...`, `...\PalSchema\mods\{PackageName}`,
  `Pal\Content\Paks\LogicMods` and `Pal\Content\Paks\~WorkshopMods\{PackageName}`.
- Back up `%LOCALAPPDATA%\Pal\Saved` before the first modded launch (`um backup create`).

## Route and why
Loader API: UE4SS plus the PalSchema JSON framework. PalSchema adds and edits rows in the game's data tables at
runtime, which covers items, recipes, Pals, spawns, buildings, skins, translations and any raw `DT_*` table. A new
weapon that reuses a vanilla weapon blueprint is pure data.
- **Not taken: a cooked pak from the Palworld Modding Kit (UE 5.1).** It is only needed for a new mesh,
  projectile or effects. That is the next tier and is covered by PalSchema's "Creating a Bow" guide.
- **Not taken: UE4SS Lua.** It is for behaviour, not item data.

## How the game works (what we had to learn)
- **Item = row in `DT_ItemDataTable`.** Static data class for weapons: `PalStaticWeaponItemData`.
- **Other tables a new item touches.** The recipe goes in `DT_ItemRecipeDataTable` (Product_Id, WorkAmount,
  Material1..5_Id/Count, UnlockItemID, EnergyType...). Text goes in `DT_ItemNameText` (`ITEM_NAME_<ID>`) and
  `DT_ItemDescriptionText` (`ITEM_DESC_<ID>`). 1.0 also has `_Common` twins of these tables; PalSchema handled that.
- **How PalSchema's item loader reads the JSON** (`src/Loader/PalItemModLoader.cpp`):
  - `Type` (Weapon | Armor | Consumable | Generic) is required for a new ID.
  - `Type`, `Name`, `Description`, `Recipe` and `bLegalInGame` are its own keys.
  - **Every other key is written by reflection onto the static item data object.** That means `actorClass`,
    `AttackValue`, `Durability`, `MagazineSize`, `SneakAttackRate`, `Rank`, `Rarity` and so on all work.
  - A new ID adds a row. An existing vanilla ID edits that item.
- **Weapon behaviour comes from the `actorClass` blueprint.** Model, animation, ammo and projectile all come from it.
  Point it at any vanilla weapon blueprint in `/Game/Pal/Blueprint/Weapon/`. Examples: BP_Sword, BP_Katana,
  BP_BeamSword, BP_Spear(_Tier2/3), BP_Bat, BP_Bow(_Fire/_Poision/_Triple), BP_CompoundBow, BP_Bowgun, BP_HandGun,
  BP_Musket, BP_Shotgun, BP_SingleShotRifle, BP_LaserRifle, BP_GatlingGun, BP_LaserGatlingGun, BP_GrenadeLauncher,
  BP_RocketLauncher, BP_Launcher_Meteor, BP_BeamLauncher. Bullets live in `.../Weapon/Bullet/`.
- **Icons** are at `/Game/Others/InventoryItemIcon/Texture/T_itemicon_Weapon_<X>.T_itemicon_Weapon_<X>`.
- **Station filtering (gotcha 1).** A crafting station lists an item only when all of these hold:
  - the item's `TypeA` is in the station's `TargetTypesA`;
  - its `TypeB` is in `TargetTypesB`;
  - its `Rank` is at most the station's max rank.

  The Primitive Workbench's weapon `TargetTypesB` are WeaponMelee, WeaponBow, WeaponHandgun, WeaponCrossbow and
  WeaponThrowObject. The full list is in PalSchema's crafting-station guide. A Rank 1 item that passes the filter
  needs **no** technology-tree entry to appear there.
- **Tech tree.** `DT_TechnologyRecipeUnlock` rows have `UnlockItemRecipes` / `UnlockBuildObjects` FName arrays.
  These were not needed for this mod.
- **EPalItemTypeB weapon values** found in the exe: WeaponAssaultRifle, WeaponBow, WeaponBulletLauncher,
  WeaponFlameThrower, WeaponGatlingGun, WeaponHandgun, WeaponMelee, WeaponRocketLauncher, WeaponShotgun,
  WeaponSniperRifle. Plus WeaponCrossbow and WeaponThrowObject from the station lists.
- **Discovery without extracting anything.** The pak's full directory index is plain text near the end of the
  file.
  - Read the last ~400 MB and collect printable strings: about 65k asset file names plus their `Pal/Content/...`
    directories.
  - To find an asset's folder, take the nearest preceding directory string before its file name.
  - That gave the blueprint and icon paths above in seconds, with no repak or FModel needed.
  - Enum names come from the same kind of string scan over the shipping exe.

## Build steps
1. Install UE4SS palworld-4.0.0 and PalSchema 0.6.72 as in Setup, and fix `mods.txt`.
2. Create `ue4ss\Mods\PalSchema\mods\ThunderclapLauncher\metadata.json` (`name`, `authors`, `description`,
   `version`).
3. Create `...\ThunderclapLauncher\items\thunderclap_launcher.jsonc`. `.jsonc` with `//` comments loads fine.
   ```jsonc
   { "MOD_Thunderclap_Launcher": {
       "Type": "Weapon", "Name": "Thunderclap Launcher", "Description": "...",
       "IconTexture": "/Game/Others/InventoryItemIcon/Texture/T_itemicon_Weapon_GrenadeLauncher.T_itemicon_Weapon_GrenadeLauncher",
       "TypeA": "Weapon", "TypeB": "WeaponHandgun", "Rank": 1, "Rarity": 4, "Price": 5000,
       "MaxStackCount": 1, "SortID": 9001, "Weight": 8.0,
       "actorClass": "/Game/Pal/Blueprint/Weapon/BP_GrenadeLauncher.BP_GrenadeLauncher_C",
       "AttackValue": 900, "SneakAttackRate": 2.0, "Durability": 5000.0, "MagazineSize": 6,
       "Recipe": { "Product_Count": 1, "WorkAmount": 50.0,
                   "Material1_Count": 1, "Material1_Id": "Wood", "Material2_Count": 1, "Material2_Id": "Stone" } } }
   ```
4. Launch from Steam and load a single-player world. Look for the item at the Primitive Workbench.
5. Optional, for development: in the UE4SS GUI, open the Pal Schema tab and click "Generate JSON Schema Files".
   That writes `schemas\enums.schema.json`, `raw.schema.json` and `schemas\raw\DT_*.schema.json` (475 tables) for
   autocomplete. The generated `enums.schema.json` did not contain `EPalItemTypeB`.

## Verification
- **Log:** `Pal\Binaries\Win64\ue4ss\UE4SS.log` shows:
  - `[PalSchema] PalSchema v0.6.72 by Okaetsu loaded.`
  - `Loading mod: ThunderclapLauncher`
  - `Added new Recipe for Item 'MOD_Thunderclap_Launcher'.`
  - `Added Item 'MOD_Thunderclap_Launcher'`
- **In game (by the human):** in a single-player world the item is listed at the Primitive Workbench, crafts from
  1 Wood + 1 Stone, equips and fires grenades.
- **Not verified:**
  - that the exact stat values (900 attack, 6-round magazine) show in the UI;
  - behaviour differences caused by `TypeB: WeaponHandgun` on a launcher blueprint;
  - multiplayer or dedicated server;
  - the official Workshop loader;
  - removing the mod from a world that has the item.
- The agent did not drive the game; the human ran both tests.

## Gotchas
1. **The weapon loads (log says "Added Item") but is not in the Primitive Workbench.** **Cause:** the station
   filters by `TypeB`, and `WeaponRocketLauncher` is not in the Primitive Workbench's `TargetTypesB`. **Fix:** use a
   TypeB the target station accepts (`WeaponHandgun` here, still on the grenade launcher blueprint), or set the
   honest TypeB and `Rank` of a later station. Restart the game afterwards; `enableAutoReload` is false by default.
2. **Stock UE4SS crashes Palworld.** **Cause:** engine edits since 0.4.1.5 change member layouts. **Fix:** use the
   Okaetsu RE-UE4SS Palworld release, which ships `MemberVariableLayout.ini`, and the exact build the PalSchema
   release names.
3. **PalSchema silently does nothing.** **Cause:** a UE4SS/PalSchema version mismatch, typically after a game patch.
   **Fix:** update both to a matching pair. Pocketpair also warns that leftover old mods can crash the game at
   startup.
4. **The bundled `items.schema.json` lacks weapon fields** such as AttackValue and MagazineSize, and VS Code flags
   them. **Cause:** the static schema covers only the base item class. **Fix:** generate schemas in game (Build
   step 5), or trust the reflection behaviour described above.
5. **A world that holds a modded item will not load without the mod** (per the PalSchema docs). Prefix IDs with
   `MOD_`, and remove the item from inventories and chests before uninstalling.
6. **`um publish check` reports the mod's own files as "game files copied verbatim".** **Cause:** the installed copy
   lives under the game folder. This is a false positive.

## Assets
None. The vanilla icon and blueprint are referenced by path, and no game files are shipped.

## Cost and time
About 1.5 hours wall-clock across two short test cycles by the human. No API spend.

## Open questions
- Does `TypeB` affect anything beyond station filtering, such as hotbar or ammo UI or animation selection? The
  cleaner long-term approach might be the vanilla grenade launcher's real TypeB at a Weapon Workbench rank. The
  vanilla row's TypeB was not read; the UE4SS Live View can show it.
- Custom icon (`$resource/<mod>/<file>`) and custom mesh/projectile via a Modding Kit pak.
- How these PalSchema mods map onto the official 1.0 Workshop packaging (Info.json InstallRules targeting
  `PalSchema\mods\{PackageName}`).
