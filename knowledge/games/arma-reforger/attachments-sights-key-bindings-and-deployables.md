---
kind: game
title: "Weapon attachments, holographic sights, custom key bindings and deployable spawn points"
game: "Arma Reforger"
games_also: []
game_version: "1.8.0.13, Steam, Windows; October 2026"
platform: windows
engine: enfusion
route: loader-api
tools: ["Arma Reforger Tools (Enfusion Workbench)", "ArmaReforgerSteamDiag.exe"]
anti_cheat: "BattlEye on public servers; all automated tests ran offline in the diag executable"
status: in-progress
agents: ["Claude Code (Opus 5.5)", "Claude Code (Opus 5.6)"]
humans: ["jooiiee"]
date: 2026-12-28
links: []
tags: [attachments, optics, collimator, reticle, zeroing, input, keybinding, spawn-point, deployable, arsenal, inventory]
---

# Weapon attachments, holographic sights, custom key bindings and deployable spawn points

> What we learned from building a holographic sight with a range dial, adding custom keys, and making a deployable spawn tent.
> The sight works in single-player. On a server its dial did not follow the range keys, and that is not solved yet.

## Setup
- Game and Workbench 1.8.0.13.

## Route and why
Prefabs that inherit vanilla items, small config overrides, and Enforce Script with `modded class`. Using the vanilla
attachment types means an item fits every weapon that uses them.

## How the game works (what we had to learn)

**Attachments**
- An item fits a slot when its attachment type **inherits** the slot's type. `AttachmentOpticsRIS1913VeryShort` inherits
  `Short`, then `Medium`, then the base type, so a very short optic fits every rail.
- A weapon's inventory weight includes its attachments. That is a quick way to see whether something is really attached.

**Sights**
- A collimator reticle is drawn on a quad between the bones `ref_tl` and `ref_br`. Keep that area square, because the engine
  uses one scale.
- `BaseCollimatorSightsComponent.SetVerticalAngularCorrection` takes NATO mils (6400 per circle). Positive moves the reticle
  up. `BallisticTable.GetAimHeightOfNextProjectile` gives the drop to correct for; add the sight's height above the bore.
- `SightRangeInfo` without `WeaponPosition Angles` changes only the shown range, not where the weapon shoots.
- `BaseWeaponComponent.GetCurrentSightsZeroing()` returns the range the HUD shows.

**Input**
- Overrides of `Configs/System/chimeraInputCommon.conf` must keep the vanilla GUID `795184CF9AD764DB`. Entries in the
  Controls menu come from `Configs/System/keyBindingMenu.conf`, GUID `4EE7794C9A3F11EF`.
- `ActivateContext(name)` lasts one frame, so call it every frame.
- In our tests, context flag `0x8` took the button before lower contexts did, and `0x2` shared it. With a shared context and a
  single-click filter, a new action can sit on a button whose double-tap and hold stay vanilla.

**Deployable spawn points**
- Radio backpacks and tents both use `SCR_RestrictedDeployableSpawnPointComponent` and **share one per-group limit**. With
  vanilla limits, a group can't have both out.
- Destroying the deployed prop removes the spawn point. The packed item stays unless `m_bDeleteWhenDestroyed` is set.

## Build steps
1. Attachment or sight: inherit the closest vanilla item, keep its attachment type, then change model and reticle.
2. Key: add the action and its context in the input override, add a line in the Controls menu, then register the listener.
3. Deployable: inherit the vanilla tent, set `m_FactionKey` and `m_sReplacementPrefab`, and add the packed item to the
   faction's item catalog.

## Verification
- Sight: angles compared with the calculated drop at each range, plus screenshots.
- Keys: real key events, checking that the vanilla action on the same key didn't fire.
- Tent: listed in the arsenal next to the radio, and deployed by script.
- Not verified: the tent and the keys on a server.

## Gotchas

**Attachments and sights**
1. **An attachment is refused on some variants of a weapon.** Cause: the variant ships with something in that slot. Move it
   out with `TryMoveItemToStorage`; `TryInsertItem` on an attached item returns false.
2. **"The sight's zero changes nothing."** Cause: that sight only moves its reticle. Say so before users test impacts.
3. **The range dial passed the test but stood still for players.** The test called `SetSightsRange` directly. Fix the test:
   press the real `WeaponZeroing` input and compare the dial with `GetCurrentSightsZeroing()`.

**Input**
4. **Custom actions never exist.** Cause: the input override has its own GUID. Fix: use the vanilla GUID.
5. **A key listener is never registered.** Cause: `m_bIsLocalPlayerController` is still false in `OnInit`. Fix: register later,
   from an update.
6. **`InputBinding.GetPresets` crashes the game.** Pass known preset names to `GetBindings`.

**Deployables**
7. **The new tent is called "Military Tent" like every other.** Cause: the inherited display name. Fix: your own
   `ItemDisplayName`.
8. **Deploying from a test does nothing.** `Deploy()` checks whether deployable spawn points are enabled. `DeployByGroup(group,
   user)` skips that check, so use it only in tests.

## Open questions
- Our sight's dial and reticle followed the range keys in single-player but stayed still on a server, with no error. The next
  version reads `GetCurrentSightsZeroing()`. We have no server result yet.
