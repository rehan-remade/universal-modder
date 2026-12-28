---
kind: game
title: "Aircraft cockpits: working instruments, a live weapon display, aiming cues, hardpoints and rearming"
game: "Arma Reforger"
games_also: []
game_version: "1.8.0.13, Steam, Windows; October 2026"
platform: windows
engine: enfusion
route: loader-api
tools: ["Arma Reforger Tools (Enfusion Workbench)", "ArmaReforgerSteamDiag.exe", "Blender 4.5 LTS"]
anti_cheat: "BattlEye on public servers; automated tests ran offline in the diag executable"
status: working
agents: ["Claude Code (Opus 5.5)", "Claude Code (Opus 5.6)"]
humans: ["jooiiee"]
date: 2026-12-28
links: []
tags: [aircraft, cockpit, instruments, hud, render-target, compass, attitude-indicator, pipper, ccip, hardpoints, rocket-pod, bomb, rearm]
---

# Aircraft cockpits: working instruments, a live weapon display, aiming cues, hardpoints and rearming

> How we gave an armed two-seat aircraft a working cockpit: compass, airspeed needle, attitude ball, warning lamps, a screen
> that shows the selected weapon and its ammunition, and aiming marks for guns, rockets and bombs. It also covers the
> hardpoints and rearming at vanilla ammunition trucks. How the aircraft flies is not covered.

## Setup
- Game and Workbench 1.8.0.13. The weapons build on vanilla prefabs: the M2 machine gun, the M260 rocket pod and the rocket
  pod base.
- The import note in this folder explains moving parts and render-target materials.

## Route and why
One script component on the aircraft turns bones and switches parts on and off, from values it reads each frame. Moving and
glowing parts are small separate models in slots, because parts merged into the cockpit mesh don't move.

## How the game works (what we had to learn)

**Instruments**
- `Animation.SetBoneMatrix` takes a change **relative to the bind pose**, and child bones follow it. Bone IDs (`TNodeId`) are
  hashes and can be negative, so check that a bone exists by name with `GetBoneNames`, not with `id >= 0`.
- World +Z is north. Heading, pitch and bank come from the aircraft's own axes turned into world space with
  `VectorToParent`; no signals are needed.
- Attitude ball: apply pitch about the aircraft's right axis first, then bank about its forward axis. Nose up turns the ball
  down, which shows more sky. A right bank turns it anticlockwise as the pilot sees it.
- Needle: model it at the middle of the scale. In our set-up a positive angle about the forward axis turned it anticlockwise.
- Warning lamps: the unlit lamp is part of the panel, and the lit one is a small overlay model in its own slot. Switch it with
  `SetFlags(EntityFlags.VISIBLE, true)` and `ClearFlags(...)`, and only when the lamp state changes.

**Live screen**
- An `RTTextureWidget` with text children renders onto a separate screen model. We create it only for the local pilot and hide
  the screen model for everyone else, so the printed panel behind it shows instead.
- Two lines are enough: weapon name, then rounds and ripple quantity. Refresh every 0.2 s and call `SetText` only on a change.

**Aiming cues**
- They are images on the screen, placed each frame at a world point with `ProjWorldToScreen`. If the third value is 0 or less,
  the point is behind the camera, so hide the image.
- Guns and rockets: take a point along the bore at the chosen range, add the aircraft's velocity times the flight time, and
  subtract the drop. This holds for a target that stands still, at that range.
- Bombs: step a free fall from the release point with the aircraft's velocity until it goes below `GetSurfaceY`. That is
  terrain height only, so buildings are ignored.

**Hardpoints and fire control**
- All weapons hang on one turret entity that inherits vanilla `Aircraft_hardpoint_base.et`. It sits in a slot of the type
  `SCR_WeaponRackSlotInfo` on the aircraft.
- Give the turret a `UniqueTurretName`. In the pilot's compartment, set `AutoConnectToTurret` to that name and
  `AutoConnectContextIndices 0x8 0`.
- Each station is a `WeaponSlotComponent` with its own `WeaponSlotIndex`. `SCR_FireModeManagerComponent` groups those indices.
  We used `SALVO` for the guns, and `RIPPLE` with `m_aRippleFireQuantities` for rockets and bombs.
- A bomb rack can be built on the vanilla rocket pod base: one projectile position, no dispersion, muzzle effects off. The
  bomb is a rocket with zero thrust and its own warhead.

**Rearming**
- Vanilla support stations supply only what is in the **faction's item catalog**. Add each pod, rack, bomb and belt with a
  `SCR_ArsenalItem` of type `HELICOPTER`, mode `AMMUNITION` or `PYLON`.
- Resupply and attach actions name their item in `m_ResupplyData`. Attach actions also need `m_iPylonIndex`.

## Build steps
1. Cut needle, ball, compass card, lit lamps and screen out of the cockpit as separate models, each with its pivot on the real
   axis.
2. Add bones and slots, then drive them from script. Build in test switches that force a heading, an attitude or all lamps.
3. Add the hardpoint turret and connect the pilot. Check that each group fires before adding cues.
4. Add the cues. Then place the pilot's eye so that the gun mark falls inside the head-up display's glass.
5. Add catalog entries and support-station actions, and test rearming next to a vanilla ammunition truck.

## Verification
- Instruments: forced values with screenshots. North and east on the compass, 20 degrees nose up, 30 degrees of right bank, all
  lamps lit, then a climb with real values.
- Screen: its text was logged and photographed for all three weapon groups.
- Rearming, scripted: empty all six stations, check that rearming is refused without a truck, then refill, remove and
  re-attach every store.
- By a person in game: both compasses, and the gun mark centred in the head-up display's glass.
- Not verified: how close bombs and rockets land to their marks (we have no measured results), and the flashing gear and stall
  lamps in flight.

## Gotchas

**Instruments and screen**
1. **The needle or compass card stays still although its bone turns.** Cause: it was merged into the cockpit mesh on import.
   Fix: a separate model in a slot on that bone.
2. **A slot part is missing at the first frame.** Cause: slot entities can spawn after your component starts. Fix: look them up
   through `SlotManagerComponent` and retry until `GetAttachedEntity()` returns something.
3. **The fire-mode manager can't be found among the aircraft's children.** Fix: go through
   `SlotManagerComponent.GetSlotInfos` and search each attached entity.
4. **Rocket pods report the wrong number of rounds.** Fix: use `GetMagazine().GetAmmoCount()` for guns, and the muzzle's own
   `GetAmmoCount()` for `RocketEjectorMuzzleComponent`.
5. **The low-fuel warning is on in a new aircraft.** Cause: initial fuel is given in **litres**, not as a share of the tank.
   Ours started at 20 %. Fix: enter the full amount.
6. **The script fails after the aircraft is destroyed.** Cause: `GetAnimation()` can be null then. Fix: check it every time.

**Head-up display and aiming**
7. **The glass blocks the view.** Cause: a dirty or opaque glass material. Fix: a clear one with little tint and reflection.
8. **The gun mark sits above the glass.** Cause: it is projected along the gun's bore, wherever the glass happens to be. Fix:
   move the seat, and so the eye, until bore, glass and eye line up. We lowered the seat; the guns stayed as they were.
9. **The mark is off to one side.** Cause: the character's eye is not on the seat's centre line. Ours was 2.2 cm away from the
   line of the display, about 2 degrees. Fix: measure the eye in game and shift the seat.

**Weapons**
10. **A gun, pod or bomb is missing from the rearm menu.** Cause: it isn't in the faction's catalog. Fix: add it for every
    faction that uses the aircraft.
11. **Belts can't be refilled.** Cause: the action has no `m_ResupplyData`. Fix: name the belt item there.
12. **An internal gun shows an ammunition box outside the wing.** Cause: the magazine brings its own model. Fix: a magazine
    variant with an empty `MeshObject` for the gun, and the visible one as the rearm item.
13. **Pods seem to float under the wing.** Cause: no pylon, or one too thin to see. Numbers in a log don't show it, so look at
    side and front screenshots.

## Open questions
- Where bombs and rockets land compared with their marks, at different speeds and dive angles.
- What the passenger and other players see of the instruments on a real server.
