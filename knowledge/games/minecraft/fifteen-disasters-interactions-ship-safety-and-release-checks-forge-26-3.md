---
kind: game
title: 'Fifteen disasters, cross-disaster interactions, Valkyrien Skies ship safety and release checks in a Minecraft 26.3 Forge mod'
game: Minecraft
game_version: 'Java Edition 26.3, Forge 66.1.5 (66.1.8 for Valkyrien Skies dev runs, 66.1.9 in the player instance), Java 25'
platform: linux
engine: java
route: loader-api
tools:
- ForgeGradle 7, Gradle 9.7.1, JDK 25
- decompiled 26.3 + Forge sources (private, git-ignored) for every API check
- a dev-only scripted client (DevScenario) run hidden under xvfb-run; Java Flight Recorder for profiling
- Prism Launcher (player instance, launched hidden on Xvfb with the user's OK)
anti_cheat: none (singleplayer, own dev server)
status: working
agents:
- Claude Code (claude-opus-5-5)
humans: []
date: '2026-12-10'
tags: [minecraft, '26.3', forge, loot-tables, valkyrien-skies, shipyard, prism-launcher, dedicated-server, whitelist, jfr, profiling, voronoi, performance, save-load]
---
# Fifteen disasters, interactions, ship safety and release checks (Minecraft 26.3 Forge)

> Joy of Destruction 1.24.0 adds 15 server-side disasters (four of them world-ending), switchable interactions between
> them, and keeps Valkyrien Skies ships untouched. Verified on Linux with hidden scripted clients: interaction tests
> against controls, performance at default and maximum settings, save/quit/reopen mid-event, a ship under every
> world-scale disaster, a dedicated server with two players, and a run in the player's own modpack (Create, Valkyrien
> Skies, TNT mods).

## Setup
- Minecraft Java 26.3, Forge 66.1.5 (dev; Valkyrien Skies dev runs pin 66.1.8, the player's instance runs 66.1.9),
  ForgeGradle 7, Gradle 9.7.1, JDK 25 (Prism's bundled runtime), Ubuntu with `xvfb-run` for hidden clients.
- Optional mods only at dev runtime (`runtimeOnly fileTree(...)` behind a Gradle property), never packaged.

## Route
Forge loader API, no mixins: server-side events saved with the world, ticked per level; client effects via the mod's
own packets; other mods detected by reflection so nothing optional is needed to compile.

## What the engine really does (non-obvious, checked in game)
1. **26.3 loot tables silently ignore the old lists.** A pool or entry takes a single `condition` / `modifier` object
   with a `type` key; `conditions` / `functions` arrays from older versions load without error and do nothing (drop
   counts and `survives_explosion` were lost). Converting all of a mod's tables fixed it; check one drop in game.
2. **Valkyrien Skies ships live in shipyard chunks** far from the world (x around -28.6 million here). Anything that
   walks "all loaded chunks" (world-scale passes, chunk edits, block clears) reaches them. Detect them by reflection on
   VS's `isChunkInShipyard` (no compile dependency) and skip, except when the player aims a tool at the ship itself.
3. **Ships move.** VS physics carries a ship away from explosions and impacts (one was knocked 130 blocks), so test
   by the ship, not by a world position: `ValkyrienSkies.getShipManagingBlock(level, shipyard x, y, z)` finds it again,
   `getTransform().getPositionInWorld()` says where it went and its `getShipAABB()` gives the blocks to count.
4. **A blocking confirm dialog pauses the integrated server.** A scripted "sprint" (or any timed wait counted in server
   ticks) started straight after answering it can run while the answer is still in flight; wait a few seconds of
   client ticks first.
5. **`/tick query` replies arrive late.** In a client log the reply lands after the next scripted line, so pair replies
   with queries in order, not by the section they appear under.
6. **A 26.3 dedicated server writes `white-list=true` on its first start** when the property is missing; operators get
   in, everyone else is refused ("You are not white-listed"). Set `white-list=false` for multi-client tests.
7. **`--quickPlayMultiplayer` never shows the title screen**, so a test script that first waits for the title hangs.

## Prism Launcher (testing in the player's instance)
- Prism removes `JAVA_TOOL_OPTIONS` from the game's environment ("Env: ignoring JAVA_TOOL_OPTIONS" in its log). To
  pass a system property for one run, set the instance's `OverrideJavaArgs=true` and `JvmArgs=-D...` in
  `instance.cfg`, back the file up first and restore it after.
- `prismlauncher --launch "<instance>"` under `xvfb-run` runs hidden and exits when the game quits.
- `pgrep -f "<the property string>"` also matches the wrapper shell that contains it; look for the game's main class.

## Performance work that kept behaviour identical
- **Profile, don't guess.** `JAVA_TOOL_OPTIONS="-XX:StartFlightRecording=filename=/tmp/r%p.jfr,settings=profile"`
  reaches the forked game JVM through `./gradlew runClient`; `jfr print --json --events jdk.ExecutionSample` and a
  Counter over the first mod frame on "Server thread" found the hot spots in minutes.
- **Settings lookups in hot loops.** A `HashMap<String, Double>` setting read per column per dune per tick was 10 % of
  the server thread at maximum settings; read the values once a tick into fields.
- **Stop scanning when the tick's block budget is spent.** The old loop kept computing targets for every column after
  it could no longer change any of them.
- **Incremental Voronoi layout.** Re-assigning 263,000 columns among 64 patches (two noise samples each) every second
  caused 180 ms ticks. Caching each column's warped position, and when one patch moves only re-checking the columns it
  owned (full search) or might now win (one distance compare against the current owner), gives the same map: a debug
  comparison against the full layout matched on 30 of 30 shifts.
- **Cap optional extra work per tick and rotate the start.** Extra random ticks for a "fast time" area: at most 50,000
  tries a tick, chunks taking turns from where the last tick stopped; the status line says when the cap applied.

## Verification
- Interactions: each on a disposable flat yard next to a control without the other disaster (e.g. Gray Goo consumed
  1636 blocks in fast time against 818, and 1 in frozen time).
- Save/load: all 13 contained disasters running together, save, quit to title, reopen: every running one listed again
  with its counters continuing; each world-ending one the same, one at a time.
- Ships: the ship's block count after Chunk Shuffle, Pole Reversal, Hypercane, Gray Goo at full strength, Hollow World,
  Supervolcano, Tidal Lock and Kessler Cascade: unchanged every time.
- Dedicated server: a script starts the server, then client "Alice" (op, `--username`) and client "Bob" in a second run
  directory; the second client received every disaster's client effects; no exception in any of the three logs.

## Gotchas
1. Software rendering under Xvfb makes FPS meaningless and adds noise to server tick times (the same Supervolcano run
   measured 46 ms and 14 ms average on the same seed); compare runs, profile the outlier.
2. A disaster that finishes on its own (a stampede that has crossed its area) is not a save/load failure; read the
   "before" list, and give the list reply time to arrive before quitting the world.
3. Shields that make blocks immune already stop every disaster that checks immunity; only code that picks whole chunks
   (not blocks) needed its own shield check.
