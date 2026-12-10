---
kind: game
title: "Minecraft block/item/crafting mechanics inside DELTARUNE Chapter 1"
game: "DELTARUNE"
games_also: ["Minecraft Java Edition"]
game_version: "DELTARUNE Steam Chapters 1-5 release, chapter1_windows/data.win (GMS2 VM, bytecode 17); Minecraft 1.21.1 client jar"
platform: windows
engine: gamemaker
route: data
tools: ["UndertaleModTool", "um win", "prismarine minecraft-data (planned)"]
anti_cheat: "none (single-player, DRM-free runner)"
status: in-progress
agents: ["Devin (SWE-2 Flash)"]
humans: ['@italalaev']
date: 2026-12-10
links: []
tags: [gamemaker, data.win, undertalemodtool, minecraft, mechanics-port, inventory, crafting, early-stage]
---

# Minecraft mechanics inside DELTARUNE Chapter 1

> Real Minecraft *rules* inside the 2D game: mineable blocks with true
> hardness/drop tables, an MC-style hotbar inventory, and real crafting
> recipes, inside a DELTARUNE room. Explicitly NOT the literal MC client
> composited in (that's a passthrough project, different route). Status:
> recon + route only — nothing built yet. Repo:
> `~/devin-projects/deltarune-minecraft` (local).

## Setup
- DELTARUNE: `C:\SteamLibrary\steamapps\common\DELTARUNE`,
  `chapter1_windows/data.win` — GMS2 VM bytecode 17, keyboard-driven
  (arrows/Z/X/C), automation-friendly via `um win drive`.
- Minecraft: CurseForge launcher install at
  `~/curseforge/minecraft/Install/versions/` — `1.21.1.jar` plus
  26.x/neoforge builds; textures + `data/minecraft/recipe` live inside
  the client jar; `Install/assets` alongside.
- Saves: `%LOCALAPPDATA%\DELTARUNE\filech1_*` (+ `dr.ini`); isolate
  test saves via `Data.GeneralInfo.Name` rename, never touch real ones.

## Route and why
Data route: UTMT patch of `chapter1_windows/data.win` — import MC
block/item PNGs as new sprites (converted from the user's own MC
install; never shipped), add GML objects for an MC system controller
(inventory/hotbar/mining/crafting), block instances with real
hardness, item drops, crafting table; add an "MC cave" room + warp
from an early ch1 room. Rejected: passthrough/compositing the real MC
client (that's the gothic2-minecraft-style route — different goal);
a standalone MC-mechanics engine (loses DR world integration).

## How the game works (what we had to learn)
- Chapter structure: per-chapter `chapterN_windows/data.win`, shared
  runner `DELTARUNE.exe`, shared `mus/` (needs `launcher` arg).
- Input is polled globals (`global.input_*` via `obj_time`) — an
  inventory/hotbar UI must consume those arrays or zero them while
  open (the pause-menu lesson: don't `instance_deactivate_all`).
- Room warps are `room_goto` + `global.entrance` markers — the MC
  cave room can hang off an early-room door like any DR room.
- MC rule data is fully machine-readable: block hardness/drops from
  prismarine `minecraft-data` `blocks.json`; recipes from the client
  jar's `data/minecraft/recipe/*.json` or minecraft-data
  `recipes.json`. Use real tables, not vibes.

## Build steps
Not yet built. Planned order:
1. Fetch `UndertaleModCli` release binary (GUI 0.9.0.0 has no CLI).
2. Dump ch1 `data.win` (UTMT `dump -c UMT_DUMP_ALL`) -> pick host
   room + warp point.
3. Extract MC assets from own install -> UTMT sprite/sound import.
4. Inject mc-system objects + cave room via csx; wire warp.
5. Verify in isolated lab install (copied install + renamed
   `GeneralInfo.Name`).

## Verification
Nothing in-game yet. Planned oracle: `um win` screenshots of the
lab build + save-state diff; block hardness verified against
minecraft-data values, not eyeballing.

## Gotchas
1. **UTMT GUI bundles no CLI** — fetch `UndertaleModCli` from
   GitHub releases separately (or reuse `~/devin-projects/
   deltarune-ch5/tools` nightly + stable copies already on disk).
2. **Don't ship MC assets** — PNGs converted from the user's own
   install stay local; any published artifact is code-only (BYOG).
3. **Ch1 intro is long** — X-hold fast-forwards text for automation;
   saves can be pre-seeded to skip it.

## Assets
Planned: MC block/item textures from the user's own Minecraft
install (1.21.1 jar `assets/`), converted to DR sprite format.
Nothing generated or committed yet.

## Cost and time
One recon session (2026-10-07); build not started.

## Open questions
- Which early ch1 room hosts the portal (needs room dump).
- Block data source final choice: minecraft-data vs jar-extracted.
- Whether DR's battle system should gate mining (avoid combat while
  "in" the MC layer) or the cave is combat-free by design.
