---
kind: game
title: "Importing your own models: Blender to Enfusion axes, moving parts, colliders, textures, materials and live screens"
game: "Arma Reforger"
games_also: []
game_version: "1.8.0.13 and 1.9.0.42, Steam, Windows; matching Arma Reforger Tools"
platform: windows
engine: enfusion
route: loader-api
tools: ["Arma Reforger Tools (Enfusion Workbench)", "Blender 4.5 LTS (headless)", "Python 3.11 with Pillow"]
anti_cheat: "BattlEye on public servers; all work here was offline in Workbench and the diag executable"
status: working
agents: ["Claude Code (Opus 5.5)", "Claude Code (Opus 5.6)"]
humans: ["jooiiee"]
date: 2026-12-28
links: []
tags: [blender, fbx, model-import, skinning, bones, colliders, ucx, textures, emat, render-target, camo, sketchup]
---

# Importing your own models: Blender to Enfusion axes, moving parts, colliders, textures, materials and live screens

> What it took to bring downloaded and self-built models into Arma Reforger with a scripted pipeline: headless Blender, a
> Workbench import plugin, and prefabs and materials generated from text templates. Used for cars, armoured vehicles, an
> aircraft, a compass, a gun sight and a tent, all checked in the running game.

## Setup
- Blender 4.5 LTS run with `-b --factory-startup --python script.py`. Workbench from Arma Reforger Tools.
- Models you may use: check the licence and credit the author. Many downloads are rips from other games; avoid those.

## Route and why
FBX through Workbench's own importer. The settings live in the `.meta`, so a plugin can set them and every rebuild is
repeatable. Materials are plain-text `.emat` files, which a template script writes more reliably than plugin code.

## How the game works (what we had to learn)

**Axes and scale**
- Enfusion is X right, Y up, Z forward. Blender `(x, y, z)` becomes Enfusion `(x, z, y)`, so **the model faces +Y in
  Blender**.
- For a rotated empty or bone, set its Blender columns to `B(X), B(Z), B(Y)`, where X, Y and Z are the wanted Enfusion axes
  and `B(v) = (v.x, v.z, v.y)`.
- Check scale against a 1.8 m character. One download was at 70 %, another at 1:10.

**Moving parts**
- The importer merges meshes. A mesh parented to an empty is imported with its vertices bound to nothing: the bone turns in
  game, the mesh stays still. Two ways work:
  1. **Separate model per moving part**, attached by a slot on the pivot bone. Simple and reliable.
  2. **One skinned model**, like vanilla: an armature with bones pointing +Y and roll 0, one full-weight vertex group per
     bone, FBX `object_types` including `ARMATURE`, and `ExportSkinning 1` and `MergeMeshes 0` in the import settings.
- Check option 2 in the generated `.txo`: it has a `$bones` list, and vertex lines end in a bone index and weight, not `0`.
- An empty needs a child mesh to survive import.
- **Bone names matter.** An inherited animation graph drives bones by name with its own pose. Use names it doesn't know for
  your own moving parts, and drive them with a procedural animation (`.pap` + `.siga`).

**Colliders**
- `UCX_<name>` convex meshes with a custom property `usage` (a layer preset such as `VehicleFireView` or `FireGeo`) and a
  material named `<gamemat>_<GUID>`, for example `metal_3mm_EDB153DC99889624`. The game material decides what bullets do.

**Textures and materials**
- The file-name suffix picks the conversion: `_BCR` base colour with roughness in alpha, `_NMO` normal, metal and occlusion,
  `_A` opacity, `_UI` interface. Use `MatPBRBasic` with `BCRMap` for `_BCR`.
- LODs work through `_LOD0`, `_LOD1` and `_LOD2` mesh names.

## Build steps
1. In Blender: delete LODs, stray colliders and vertex colours. Keep one UV map named `UVMap`. Apply scale, face +Y, put
   the origin on the ground.
2. Measure pivots from the geometry: hinge lines, wheel centres, the spinner centre. A bounding-box centre was 9 cm off on a
   propeller.
3. Remove unused material slots, export with `colors_type='NONE'`.
4. Import textures first, then write materials, then models. In the plugin: `RegisterResourceFile`, set
   `ExportSceneHierarchy` and `MaterialAssigns` in the meta's first configuration, `meta.Save()`, `RebuildResourceFile`.
5. Before a rebuild, move the old `.xob` aside so you can tell when the new one exists. Don't exit Workbench in the plugin,
   because builds are asynchronous.
6. Check hinge directions offline by rendering posed parts, then check in game with screenshots.

**Live text on a 3D surface (cockpit screen):** give the surface its own model whose material has `BCRMap "$rendertarget"`
(add `EmissiveMap "$rendertarget"` to make it glow). From script, create a frame with an `RTTextureWidget` and text children,
then call `SetRenderTarget(entity)` and `SetMaxFPS(10)`. Call `RemoveRenderTarget` when done.

**Re-texture a vanilla model without importing it:** add this to the prefab's `MeshObject`. The slot names are readable
strings in the `.xob`. Remap the destruction debris prefab too.

```
MeshObject {
 Materials {
  MaterialAssignClass {
   SourceMaterial "<slot name in the .xob>"
   AssignedMaterial "{GUID}path/yours.emat"
  }
 }
}
```

## Verification
- Bones: read back from the built `.xob` and matched against in-game bone positions.
- Colliders: rays fired **in game** from several directions, logging the first collider and its material.
- Looks: screenshots, because bone logs can be right while the mesh stands still.

## Gotchas
1. **The vehicle drives backwards.** Cause: it doesn't face +Y in Blender. Fix: rotate it and apply the rotation.
2. **The bone turns but the part doesn't move.** Cause: merged or unbound mesh. Fix: a separate model or real skinning.
3. **The top of a wall lets bullets through.** Cause: a convex hull with 62 vertices was built without a warning, but in game
   it covered only its lower part. Fix: at most 32 vertices per hull, and confirm with rays in game.
4. **An opening such as a visor slot stops bullets.** Cause: a convex piece can't have a hole. Fix: cut it into boxes around
   the opening. Overlap the pieces of round walls generously; small overlaps left gaps at the corners.
5. **Rifle rounds go through armour.** Cause: colliders used a thin generic metal. Fix: the `Armor/armor_*mm` materials.
6. **"Texture width/height for DXT compression must be divisible by 4 ... Build failed".** Fix: resize, for example 95 to 96
   pixels. The import otherwise waits forever for its output.
7. **A "Deleted materials" dialog blocks the import.** Cause: the plugin assigned a material the FBX doesn't contain, often
   from empty slots. Fix: strip unused slots, and assign only what each model uses.
8. **Yellow or green tint on the model.** Cause: leftover vertex colours. Fix: export without them.
9. **A colour tint has no effect.** Cause: `Color` doesn't tint a `BCRMap`. Fix: for painted parts use `Color` with only a
   tiling `NMOMap`, or bake the colour into the texture.
10. **You can see through hull walls from inside.** Cause: materials are one-sided. Fix: add an inner skin about 12 mm
    inside, with reversed faces.
11. **Decimation tore holes in thin sheet metal.** Collapsing 105k to 16k triangles broke an engine; 36k was clean. Fix:
    render after decimating.
12. **A downloaded part ends up skewed.** Cause: automatic alignment by bounding box or principal axes. Fix: check first
    whether it is already square to its axes, turn only in 90 degree steps, and centre on the symmetry plane.
13. **Part names lie.** Cause: names in downloaded models are often wrong; "gear doors" were flaps on one aircraft. Fix:
    measure each part's position before using it.
14. **SketchUp Collada arrives tiny and with doubled faces.** Cause: the 0.0254 scale sits on the root empty, and every face
    is exported twice. Fix: set the root scale to 1 and work in inches, remove duplicates, recalculate normals only on
    closed islands, and make open shells double-sided.
15. **A static prop in a vehicle slot is invisible.** Log: "HitZoneContainers require at least one hitzone". Cause: the part
    base prefab has a damage manager without a hit zone. Fix: give it one. Ignore the misleading Hierarchy warning; adding
    a second `Hierarchy` is an error.
16. **The inventory picture ignores your material change.** Cause: an inherited `PreviewModel` renders the bare model. Fix:
    set `PreviewModel ""` in the child, so the entity itself is rendered.
17. **A slot model ignores its prefab scale.** Cause: attaching to the slot resets it. Fix: scale the mesh, or set the local
    transform from script.

## Assets
Models came from their authors under Creative Commons licences or were built by script in Blender. None are included here.
