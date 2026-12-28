---
kind: game
title: "Building ground vehicles: seats and prompts, turrets and sights, the 1.9 wheeled set-up, scripted tracks and spawn menus"
game: "Arma Reforger"
games_also: []
game_version: "1.8.0.13 and 1.9.0.42, Steam, Windows"
platform: windows
engine: enfusion
route: loader-api
tools: ["Arma Reforger Tools (Enfusion Workbench)", "ArmaReforgerSteamDiag.exe", "Blender 4.5 LTS", "Python 3.11"]
anti_cheat: "BattlEye on public servers; automated tests ran offline in the diag executable"
status: working
agents: ["Claude Code (Opus 5.5)", "Claude Code (Opus 5.6)"]
humans: ["jooiiee"]
date: 2026-12-28
links: ["https://github.com/Kiichiuwu/arma-reforger-tracked-vehicle-guide"]
tags: [vehicles, turret, seats, action-context, sights, pacejka, powertrain, tracked, suspension, physics, game-master, catalog]
---

# Building ground vehicles: seats and prompts, turrets and sights, the 1.9 wheeled set-up, scripted tracks and spawn menus

> Engine facts and fixes from several armed cars, an armoured car, and two tracked vehicles. The wheeled ones also ran on a
> real server on 1.8; their 1.9 fixes and the tracked vehicles are tested in single-player only. Model import is a separate
> note in this folder.

## Setup
- Game and Workbench 1.8.0.13, then 1.9.0.42. The wheeled set-up changed between them, so check your version.
- Tracks build on Kiichi's MIT-licensed scripted system and guide (link above).

## Route and why
Inherit from the closest vanilla vehicle and override by component ID. You get doors, damage, sounds, lights and replication
for free. Avoid parents from other mods: their updates can delete files you use or add DLC parts.

## How the game works (what we had to learn)

**Seats and animation**
- A vehicle on `Wheeled_Car_Base` keeps a generic animation set and its crew may **stand** in the seats. Override the
  `VehicleAnimationComponent` with a vanilla car's graph, vehicle instance, `StartNode "VehicleMasterControl"` and player
  instance.
- Seated, the hips bone sits about 0.08 m above the passenger position. Log the bones instead of guessing.
- `PassengerPositionInfo` `Angles <pitch> 0 0` with a positive pitch leans the character back and lowers the head. The
  first-person camera tilts with it.
- The helmet top is about 0.25 m above the `Head` bone. Measure the helmet for headroom.
- **Car animation graphs don't put a gunner's hands on the grips.** The UH-1H door-gunner pose (`tripods.agr` with the M60D
  player instances) does, because it places the body from the gun.
- Without a matching animation, set hand targets every frame: `CharacterAnimationComponent.SetIKTarget(...)` on
  `LHandIKTargetTurret` and `RHandIKTargetTurret`, with a graph that reads them (BRDM-2, SeatType 5).

**Turrets**
- `LimitsVert` and `LimitsHoriz` of the turret controller alone limit aiming. Elevation limits on the weapon don't.
- `TurretControllerComponent.SetAimingAngles` takes **radians**.
- Vanilla mounts animate bones about their local axes. A custom mount needs the same bone frames, or the gun pitches when it
  should turn. Dump the vanilla bones in game and copy offsets **and** orientations.
- Weapons fire along their own bore. Zero each weapon with `AttachType ... Angles "pitch yaw 0"` on its slot: positive pitch
  is muzzle up, negative yaw is muzzle left. Angle = `atan((offset + drop) / range)`.
- AI ballistic tables are per muzzle speed. Drag as `AirDrag / Mass * v^2` matched a vanilla table within about 3 %, so
  tables for new ammunition can be computed.

**Wheeled vehicles**
- Override the base axles `{4D8B26DF957A8E1C}` and `{4D8B26DF8CF2F3D8}` and their children. New axles give "Tyre configuration
  missing".
- `BrakeTorque` is per wheel in Nm, and force is torque divided by radius. Bigger wheels need more.
- **1.9 needs:** `TyreModel Pacejka2002 "{id}" : <Configs/Pacejka/Pacejka2002_*.conf>` instead of `Pacejka Pacejka`; a
  `Steering` block on every axle (rear: `Steering_NonSteeringAxle.conf`); `KingpinAxes` in front; `MirrorWheelPosition 1`;
  left wheels turned by `Angles 0 180 0`; and a `Parent` on wheels and differentials. `ClutchUncoupleRpm`,
  `ClutchCoupleRpm`, `ClutchFeedbackRpm` and `ClutchMaximumPosition` are gone.

**Tracks**
- The game ships a native tracked simulation (`TrackedVehicle_Base.et`, `VehicleTrackedSimulation`) that no vanilla vehicle
  used in the versions we checked. It wants exactly 2 tracks with at least 3 wheels each, and reverse is broken in 1.8.
- Kiichi measured inverted suspension forces on **1.9.0.10 Experimental**. We didn't re-test the native system on 1.9.0.42.
- We use a scripted simulation instead: ray suspension, engine, gears and traction per belt. The server simulates and
  clients follow.

**Menus**
- Vehicles appear through an entry in the faction's `Vehicles_EntityCatalog_*.conf` with editor and spawner data, plus
  `SCR_EditableVehicleComponent` for name, icon and labels.

## Build steps
1. Base prefab: model, physics, axles, seats, contexts, damage zones, editable component, with your own readable IDs.
2. Variants: paint and loadout, then one per faction. Add catalog overrides.
3. Pre-fill the trunk with `MultiSlots` on its storage component. `InitialInventoryItems` spawned nothing in our tests.
4. Test in this order: spawn, seats, prompts, drive, turret, reload, armour, menu.

## Verification
- Drives compared with vanilla cars in the same run: top speed, 0-100, braking and cornering in g.
- Sights: bore line against sight line at several ranges, then live fire by a person on a server.
- Armour: in-game rays from eight directions to the crew's head and chest.
- Not verified: the 1.9 set-up and tracked vehicles in multiplayer, and AI drivers on tracks (not built).

## Gotchas

**Seats and prompts**
1. **No "switch seat" prompt appears from inside.** Cause: a context whose sphere contains the occupant's eye always wins the
   view's pick. Fix: put seat contexts near the cushion, never at head height.
2. **A prompt works from script but no player sees it.** Cause: the context sits on a slot part without a model or collider.
   Fix: put it on the vehicle's own actions manager and keep `AllowCrossHierarchy 1` on the part. Give contexts a radius.
3. **Passengers can't look around.** Cause: `ForcedFreeLook 0` on a passenger seat. Keep 1 there. A **gunner's**
   seat is the opposite: with 1, the mouse only turns the head, so set 0.
4. **No "remove casualty" prompt.** Cause: the vanilla seat configs contain the actions without contexts. Fix: override their
   IDs on each seat with your get-in contexts.
5. **The steering wheel flips or turns about the wrong axis.** Cause: the inherited graph poses any bone called
   `v_steering_wheel`. Fix: another bone name plus a procedural animation.
6. **The driver sees only ground through the visor.** Cause: guessed eye height. Fix: possess the driver and log
   `CameraManager.CurrentCamera()`, then move the seat or the opening.
7. **A closed vehicle has no view out.** Fix: move only the first-person camera to a periscope point, in a modded
   `CharacterCamera1stPersonVehicle` (`m_iDirectBone -1`, `EDirectBoneMode.None`, model-space position).

**Turrets and weapons**
8. **The gun fires nothing although the counter drops.** Log: "Can't spawn the projectile ... because it is replicated".
   Cause: hand-launcher grenades are replicated items. Fix: build belt ammunition like the vanilla 25 mm: `Ammo_Bullet_Base`
   plus a collision trigger with the warhead.
9. **A belt-fed launcher never fires.** Cause: `MuzzleType UGLMuzzle`, the single-shot underbarrel type. Fix: keep the parent
   machine gun's muzzle type.
10. **Aiming down the sights is black.** Cause: the parent weapon's graph animates bones by name and moved the sight bones.
    Fix: hang sight points on a bone it doesn't move.
11. **A part has one pose on manned guns and another on empty ones.** Cause: the graph runs only with a gunner. Fix: hold the
    bone with a procedural animation, whose input signals nothing sets, so its default values act as constants.
12. **The coaxial gun misses by a fixed distance.** Cause: parallel bores and a sight far to the side. Fix: sight close above
    the main gun, and zero both guns to the same range.
13. **The zoom key does nothing.** Cause: `(max - base) / step` rounds down to 0 levels. Fix: set the maximum slightly above
    the last level, for example 2.61.
14. **The scope opens first although the iron sight is listed first.** Cause: the engine prefers the 2D sight. Fix: a small
    script steps with `SwitchNextSights()` once the turret has its sights.
15. **The mouse only looks around in the gunner's seat.** Causes: `CanAimOnlyInADS 1` inherited from the turret, and
    `ForcedFreeLook 1` from the seat. Injected aim angles skip both, so test with a real mouse.

**Driving**
16. **Parked vehicles hop when the frame rate drops.** Cause: `Physics.ApplyForceAt` adds up over all physics steps of a frame
    and is cleared only after the last one, so the third step pushes with three times the force. Fix: collect forces and
    call `ApplyImpulseAt(position, force * timeSlice)` once per step. Read the place from `physics.GetWorldTransform()`,
    because the entity lags in such frames. Test with deliberate frame hitches; at a smooth 60 fps nothing shows.
17. **The car drags as if braking.** Cause: a wheel collider with merged physics reaches the ground. Fix: keep it inside the
    tyre radius.
18. **The body sits at full droop.** Cause: a large `MaxTravelDown`. We went from 0.2 to 0.08 m.
19. **A scripted drive goes nowhere.** Causes: a seated AI driver brakes against the script, the parking brake is on, or the
    physics is asleep. Fix: `DeactivateAI()`, release the brake, `SetActive(ActiveState.ACTIVE)`, and work the clutch. In
    1.9, `SetClutch(1)` at a standstill stalls the engine, so slip it by engine speed.
20. **`CenterOfMass` surprises.** On one vehicle built on the wheeled base it behaved as a model-space position, checked with
    impulses.
    Kiichi reports an offset from the model's own centre for tracked vehicles. Measure yours.

**Menus and physics**
21. **The vehicle is missing from the Game Master Vehicle tab.** Cause: `m_aAuthoredLabels { ... }` replaced the inherited
    list and dropped `ENTITYTYPE_VEHICLE`. Fix: use `+ { ... }`.
22. **Unwanted inherited seats and prompts can't be deleted.** Fix: point their actions at a context that doesn't exist, or
    move the context far below the ground, and set `Enabled 0` on slots.
23. **"Vanilla" errors on tracked hulls.** "Tracked - failed to load!" and "RoadWheel - configuration is missing!" are
    expected when a script replaces the native simulation.

## Open questions
- Is the native tracked simulation usable in the 1.9 release?
- Input delay and smoothness of the scripted tracks for a driver on a client.
