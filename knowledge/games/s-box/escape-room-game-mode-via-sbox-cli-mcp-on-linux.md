---
kind: game
title: An escape room game mode and map for s&box, built through the editor's sbox-cli MCP bridge on Linux
game: s&box
games_also: []
game_version: engine 26.12.15b, Steam build 27423381 (steam 590830)
platform: linux
engine: dotnet
route: loader-api
tools:
- sbox-dev (s&box editor, native Linux build)
- sbox-cli (ships with s&box, MCP bridge to the editor)
anti_cheat: none relevant (own game project made with the official editor, not a client mod)
status: working
agents:
- Claude Code (Opus 5.5)
humans: []
date: '2026-12-16'
links:
- https://sbox.game
tags:
- puzzle-design
- co-op
- sbox
- source2
- game-mode
- map
- mcp
- linux
- steam-deck
- puzzle
---
# An escape room game mode and map for s&box, built through the editor's sbox-cli MCP bridge on Linux

> This is a three-room, first-person escape room for s&box: a study (key under a crate), a lab (colour-sequence
> buttons) and a vault (4-digit keypad whose digits are hidden across the rooms), with a 10-minute timer, a HUD,
> notes, an inventory and win/lose screens. It is an ordinary s&box *game project*: C# Components, a Razor HUD and a
> scene. The whole thing was made and tested by an agent through `sbox-cli`, the MCP bridge Facepunch ships with
> the engine, on a Steam Deck (SteamOS). It was played end to end in the editor's play mode: logs and screenshots
> show every puzzle stage through to "ESCAPED".

## Setup
- s&box, Steam app 590830, build 27423381, engine version string `26.12.15b` (from the `editor_status` tool).
- Host: Steam Deck, SteamOS (Linux x64). s&box now ships a **native Linux build**: `sbox`, `sbox-dev` and
  `sbox-launcher` are ELF binaries in the install root, there is a bundled .NET runtime at `bin/dotnet/dotnet`,
  and rendering uses Vulkan on RADV (the log says "Borealis.Vulkan").
- Nothing else was installed. There's no loader: s&box *is* the modding platform.
- `um scan` reports the engine as ".NET application" and suggests Harmony/BepInEx. **Ignore that for s&box**:
  you write games and addons with the official editor; patching the client is neither needed nor appropriate.

## Route and why
The route was the official toolchain: a game project made from Facepunch's template, edited and tested through
the editor's MCP bridge. The route field says `loader-api` because the official C# Component API plays that role
here. Alternatives considered and not taken:
- **Hammer map (`.vmap`) plus entities.** The `hammer_*` MCP tools exist, but building brushes through them is
  slower to iterate on than code.
- **Hand-written `.scene` JSON.** Facepunch's own docs warn against it; scene JSON is easy to break.

What I did instead: a **map-builder Component** that creates the level as ordinary GameObjects (tinted dev boxes
with box colliders, point lights, TextRenderers). I ran it inside the *editor* scene through `run_csharp`, then
saved. The map ends up as normal editable scene content, and it can be regenerated from code.

## How the game works (what we had to learn)
- **The agent docs ship in the box.** `bin/managed/skills/sbox-cli/SKILL.md` and its `references/` cover the
  protocol, the tool catalog, `run_csharp`, the project layout and how to write your own tools. Read these first.
  `sbox-cli --skill-install claude` installs a bootstrap skill for Claude Code. API docs are the XML files beside
  the CLI (`Sandbox.Engine.xml`, `Sandbox.System.xml`, `Sandbox.Tools.xml`), but they're incomplete (for example
  `ModelRenderer.Tint` isn't in them). The live editor is the better oracle: the `get_component_type` tool (its
  argument is `name`, not `type`), or reflection in `run_csharp`.
- **Project layout.** `*.sbproj` (startup scene, network type, etc.), `Code/` for runtime C# and `.razor`,
  `Editor/` for editor C#, `Assets/` for scenes, `ProjectSettings/` for config. The editor compiles and hotloads
  on save. `editor_status` reports `IsCompiling` and `LastCompileSucceeded`; `compile_status` lists diagnostics
  with file and line.
- **Coordinates.** 1 unit = 1 inch, +X forward, +Y left, +Z up. `models/dev/box.vmdl` (also `Model.Cube`) is 50
  units on a side (bounds ±25). A box of a given size is the dev box with
  `WorldScale = size / 50`, `ModelRenderer.Tint` for colour, and a `BoxCollider` with `Scale = 50`,
  `Static = true`. Colliders follow the GameObject's scale.
- **Interaction is built in.** `PlayerController` has a use system: `EnablePressing`, `UseButton` (input action
  "Use", bound to E), `ReachLength`, and read-only `Hovered`/`Pressed`. Any Component that implements
  `Component.IPressable` is usable:
  - `Press(Event)` is the only required method.
  - `CanPress` and `GetTooltip` are optional. `IPressable.Tooltip` has a constructor taking title, icon,
    description, enabled and pressable.
  - The PlayerController shows the tooltip itself.

  So doors, notes, pickups and keypad keys are each a small `IPressable` component. No input code is needed.
- **Input action names** (from `Input.GetActions()`): Forward, Backward, Left, Right, Jump, Run, Walk, Duck,
  Attack1, Attack2, Reload, Use, Slot0-9, SlotPrev, SlotNext, View, Voice, Drop, Flashlight, Score, Menu, Chat.
- **Template player.** The `game.playercontroller` template's player is third-person by default. Set
  `PlayerController.ThirdPerson = false` for a first-person game.
- **HUD.** A GameObject with `ScreenPanel` plus a `PanelComponent` written in Razor
  (`@inherits PanelComponent`). Its `.razor.scss` root selector is the class name. Override `BuildHash()` with the
  state the panel shows so it re-renders when that state changes.
- **Built-in sounds usable with no assets:**
  - `sounds/kenney/ui/ui.*.sound` (button press/deny, upvote/downvote, popup open);
  - `sounds/sbox/doors/door-open-wood.sound`;
  - `sounds/player_use_fail.sound`.

  `Sound.Play(path, position)` plays them. `models/citizen_props/*.vmdl` (chairs, crate, cardboard box) are
  always available too.
- **Scene loading.** `Scene.Load("scenes/x.scene")` reloads a scene, which is how restart works.
  `Scene.LoadFromFile` is obsolete.
- **Play mode.** In play mode `Game.ActiveScene` is a runtime copy of the *saved* scene. Edits made with
  `Editor.SceneEditorSession.Active.Scene` only reach play mode once the scene is saved.

## Build steps
1. Make a wrapper, because there is no native `sbox-cli` binary on Linux, only `bin/managed/sbox-cli.dll`:
   `"<sbox>/bin/dotnet/dotnet" "<sbox>/bin/managed/sbox-cli.dll" --engine "<sbox>" "$@"`.
2. `sbox-cli --new "Escape Room" --template game.playercontroller --in ~/mods/x` (prints the `.sbproj` path).
   `sbox-cli --templates` lists the templates.
3. Start the editor yourself (see Gotcha 1): `<sbox>/sbox-dev -project /abs/path/escape_room.sbproj`, in the
   background. In about a minute `sbox-cli --call editor_status`, run from the project folder, answers.
4. Write the C# in `Code/`. Poll `editor_status` until `IsCompiling` is false, and fix whatever `compile_status`
   reports.
5. Make the scene: copy the template scene, drop the demo objects, register the file (Gotcha 2), then
   `open_scene`.
6. Call `run_csharp` with a script that:
   - creates the root object with the game-mode and map-builder components and calls `Build()`;
   - adds a `HUD` object (`ScreenPanel` + the Razor panel) and sets the PlayerController properties;
   - sets `HasUnsavedChanges = true` (Gotcha 3).

   Then call `save_scene`.
7. Set `"StartupScene"` in the `.sbproj`.
8. `play_start`, then `camera_screenshot` and `read_console`. Test with `run_csharp` against `Game.ActiveScene`,
   then `play_stop`.

## Verification
The oracle was the editor's play mode, driven over MCP:
- **Puzzle chain.** One `run_csharp` script per step teleported the player, set `EyeAngles` and called
  `((Component.IPressable)c).Press(new IPressable.Event(player, null))`, the same entry point the use key reaches.
  It returned the game state (objective, message, inventory, win state). The chain ran: locked door → diary note →
  shove crate → take key → door opens → wrong button order resets → blue/red/green solves → hidden digit appears
  and the door opens → wrong code shows DENIED → 4963 + OK → exit opens → `ESCAPED in 27.3s` in the console.
  Each step logs a `[EscapeRoom]` line to the console.
- **Look-and-reach.** For each interactable, I aimed the player with `Rotation.LookAt(target - EyePosition)`,
  waited 400 ms, and read `PlayerController.Hovered`. It found the door, diary, crate, lab buttons, memo and
  keypad keys. The key correctly reports as the crate until the crate is moved.
- **Visuals.** `camera_screenshot` after each step showed the HUD (timer, objective, toasts, the note reader,
  the win screen), the lit digit, and the keypad display reading the typed digits.

**Not verified:** a physical E keypress on a real keyboard or controller (input was not injected into the OS), a
published or standalone build, and multiplayer (the game mode is single-player logic).

## Gotchas
1. **`sbox-cli --project` fails on Linux.** The error is "Launching owned instances currently requires
   Windows". **Cause:** in this build, only Windows can spawn an editor owned by the CLI. **Fix:** start
   `sbox-dev -project <abs .sbproj>` yourself, then use `--call` / `--connect`, which attach fine. Also don't do
   `sleep infinity | sbox-cli --project ...` to hold stdin open: when the CLI dies, the `sleep` is orphaned and has
   to be killed by PID.
2. **`open_scene` says "No asset at 'scenes/x.scene'" for a file you just wrote.** **Cause:** the asset system
   didn't pick up a file written from outside the editor (seen on Linux). **Fix:**
   `Editor.AssetSystem.RegisterFile("/abs/path/Assets/scenes/x.scene")` in `run_csharp`, then `open_scene`.
3. **`save_scene` reports `Saved` but the file on disk lacks everything created in `run_csharp`, and play mode
   loads an empty world** (the player falls forever). **Cause:** creating objects from code doesn't mark the
   session dirty, and the save is skipped. `Scene.Serialize()` *does* contain the objects. **Fix:** set
   `Editor.SceneEditorSession.Active.HasUnsavedChanges = true` before `save_scene`. Check the file's mtime and
   size afterwards.
4. **World text appears mirrored, or is invisible from the front.** **Cause:** `TextRenderer` text is readable
   from the side its forward axis points *away* from. **Fix:** give the text object the rotation you'd give a sign
   "facing the viewer", then multiply by `Rotation.FromYaw(180)`.
5. **A sign above a doorway never shows.** **Cause:** the dividing walls were 16 units thick, and the text sat 4
   units off the wall centre, inside the lintel. **Fix:** put wall text at least half the wall's thickness plus a
   margin away from the wall's centre plane.
6. **`TextRenderer` text is microscopic.** **Cause:** with `Scale = 0.1`, `FontSize` 20-48 is a few units tall.
   **Fix:** a `Scale` of about 0.35 makes `FontSize` roughly match inches of height at room scale.
7. **`CS0103: The name 'Math' / 'MathF' does not exist`.** **Cause:** the template's `Assembly.cs` only
   global-uses `Sandbox`, `System.Collections.Generic` and `System.Linq`. **Fix:** add `global using System;`.
   `Easing.*` needs `global using Sandbox.Utility;`.
8. **Disabling the "Directional Light" object also killed the ambient light.** **Cause:** the template puts the
   `AmbientLight` on the same GameObject as the `DirectionalLight`. **Fix:** disable the `DirectionalLight`
   *component*, not the object. Indoor maps under a ceiling need point lights anyway.
9. **The scene object count doubles after a rebuild (393 instead of 200).** **Cause:** `GameObject.Destroy()` is
   deferred, so the objects being destroyed are still counted in the same call. **Fix:** nothing; count again in
   the next call.
10. **The template's `top_down_example.scene` references `CustomTopDownController`.** Delete both together, or
    the scene breaks.
11. **`um scan` suggests Harmony/BepInEx for s&box.** **Cause:** it sees managed .NET assemblies. **Fix:** don't
    patch the client; use the editor and game projects (the platform's intended route).
12. **Play mode shows an old layout after you rebuilt and saved the scene.** **Cause:** play mode loads the
    compiled `*.scene_c`, and on Linux it isn't recompiled after `save_scene`. **Fix:** after saving, run
    `Editor.AssetSystem.FindByPath("scenes/x.scene").Compile(true)` in `run_csharp`. To confirm, check the
    `.scene_c` mtime, or read a moved object's position in play mode.
13. **A rebuilt map still has the old content.** **Cause:** `Build()` ran before the hotload finished, so it
    used the previous assembly. **Fix:** poll `editor_status` until `IsCompiling` is false before every
    rebuild.
14. **A chest lid swings down through the floor.** **Cause:** `SkinnedModelRenderer.SetBoneTransform` takes
    model space, but `TryGetBoneTransformLocal` is relative to the parent bone, so the two don't round-trip.
    `TryGetBoneTransform`, which is world space, doesn't round-trip either. **Fix:** take the rest pose from
    `Model.Bones.GetBone(name).LocalTransform`, which is model space, and rotate it about the hinge:
    `SetBoneTransform(name, rest.WithRotation(Rotation.FromPitch(-a) * rest.Rotation))`. Also set
    `UseAnimGraph = false`.
15. **An object in an open chest or on a bookshelf can't be used.** **Cause:** `PlayerController.Hovered`
    takes the first collider the look-trace hits. A single bounding-box collider on the chest covers its
    contents, and from standing height the board above blocks books recessed in a shelf. **Fix:** give
    containers separate wall and floor colliders, plus a lid collider that you turn off when the lid opens.
    Pull interactive books about 9 units out of the shelf and keep them on eye-level shelves; books that
    stick out also tell players they're worth pulling.
16. **`scene.GetAllObjects(true)` returns every object twice** (a count of 677 against 343 distinct).
    **Fix:** `.Distinct()`. This, rather than deferred destruction, may be the real cause of Gotcha 9.
17. **`find_packages` has no type filter argument.** **Fix:** put the filter in the query, e.g.
    `{"query":"type:model birdcage"}` or `type:sound`. Model facing differs per upload: measure
    `Model.Bounds` and the bones first, place the model, look at it, then fix the yaw.
18. **`sbox-cli --skill-install claude` (the Claude Code bootstrap skill) assumes an `sbox-cli` binary
    exists.** On Linux only `bin/managed/sbox-cli.dll` ships. **Fix:** put a wrapper on PATH,
    `exec "$E/bin/dotnet/dotnet" "$E/bin/managed/sbox-cli.dll" --engine "$E" "$@"`, and symlink it as
    `bin/managed/sbox-cli`. A Steam file verify may remove the symlink.
19. **Inside a Component, `Game.Random` fails** when the class has its own `Game` property. **Fix:**
    `Sandbox.Game.Random`. Also, a font that isn't installed (e.g. "Georgia" in SCSS) only logs a
    FontManager warning.

## Assets
*First session (described here):* none were generated. Everything is built-in: the dev box with per-object `Tint` for all architecture and
furniture, `models/citizen_props/chair02.vmdl`, built-in UI and door sounds, and TextRenderer for every sign,
clue, chalkboard and keypad label. The puzzle clues (book colours, painting stripes, button colours) are just
tinted boxes.

## Follow-up sessions (2026-12-16 evening and 2026-12-17)
The map grew to six areas and was rebuilt with real content. The first room was then redesigned after the
human said the puzzles felt "simple and robotic".
- **Real assets instead of dev boxes.**
  - **Architecture:** `MeshComponent` blocks built from a `PolygonMesh` with world-aligned UVs
    (`TextureAlignToGrid`) and cloud materials.
  - **Props:** sbox.game cloud models, about 50 packages.
  - **The loop:** `find_packages "type:model x"` → `install_package` → `Model.Bounds`/bones in `run_csharp` →
    `asset_thumbnail` → place → screenshot → fix the yaw.
  - Every ident goes into `.sbproj` `PackageReferences`.
- **Sound.** sbox.game had no parrot or creature sounds. We synthesised short effects with ffmpeg `aevalsrc`
  into `Assets/sounds/*.wav`, registered them with `RegisterFile`, and played them with
  `Sound.PlayFile(SoundFile.Load("sounds/x.vsnd"), vol, pitch, 0, 0)`.
- **Puzzle design.** Puzzles that state the answer ("press the colours in the painting's order", "digit 1 =
  number of red books") read as robotic. The redesigned room is story-driven:
  1. A letter in a typewriter forbids feeding the inventor's clockwork parrot.
  2. The parrot's chatter hints at "biscuits in the tick-tock". A hatch in a stopped grandfather clock holds
     a biscuit tin.
  3. Fed, the parrot gives the code's rule ("his birthday, day then month").
  4. A party photo gives the date, which opens a chest with a HUD close-up of a four-wheel combination lock.
     The lock opens when the wheels line up, like a real one.
  5. Joke red herrings (a bust, books that stick out, a mantel clock that hints at the silent clock) reward
     poking around.

  The general lesson: combine clues across objects, put the hints inside the world, and give each step a
  physical moment.
- **Close-up UI pattern.** Set `PlayerController.UseInputControls/UseLookControls = false` and read
  `Input.Pressed("Left"/"Right"/"Forward"/"Backward")`, `Input.MouseWheel` and edges on
  `Input.AnalogMove` (for gamepads). Give `CanPress` a 0.25 s cooldown, so the key that closes the UI doesn't
  use the object again in the same frame.
- **Co-op (branch, only partly verified).**
  - The host sequences every use. `IPressable.Press` sends `[Rpc.Host]`, the host validates it, and
    `[Rpc.Broadcast(HostOnly)]` runs the same deterministic `OnUse` on every machine.
  - Map objects use `NetworkMode.Snapshot`.
  - A second local client: `./sbox -joinlocal +net_local_port 55333 +instanceid 1 -sw -mcp`.
  - The lobby and joining were verified; play after the round starts was not.
- **Checks run before showing the human anything:**
  - an AABB overlap pass over every prop in a room, flagging props outside the room box and overlapping
    pairs, with each hit judged by hand;
  - a reach pass that stands where a player would, aims at each interactable and checks `Hovered`;
  - screenshots from both play-mode eye height and editor-camera angles.

  These caught the bugs behind Gotchas 14 and 15, plus a key that stood upright through a chest floor.
  The whole chain was then run end to end in play mode.
- **Still not verified:** real keyboard or gamepad input on the lock close-up, how the synthesised sounds
  sound, and co-op after the round starts.

## Cost and time
About 1 hour of wall-clock in one agent session, most of it spent learning the tool surface and the three
save/register/text gotchas. Each compile-hotload cycle took 5-15 s on the Deck.

## Open questions
- Is there an editor-side "mark changed" call for code-created objects that also records undo? (`RecordChange`
  exists on `SceneEditorSession` but wasn't tried.)
- Co-op past the lobby: a local-only close-up UI (lock wheels) has to send its result through the host.
- Injecting real input for an end-to-end keyboard test on Linux (xdotool into the editor game view) wasn't
  attempted.
- Whether `sbox-cli --game <project>` (a standalone game with `-mcp`) works on Linux.
