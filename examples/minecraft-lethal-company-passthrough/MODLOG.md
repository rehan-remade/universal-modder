# MODLOG — Minecraft inside Lethal Company (LethalCraft)

Working folder for the mashup: `D:\LethalCraft` (kept on D: — ASCII path, room for the JDK/Gradle
caches, away from the user's `.minecraft`). Route: **Pattern 2 passthrough** (frame compositing +
state exchange), modelled on `examples/minecraft-outerwilds-passthrough` and
`examples/minecraft-gta5-passthrough`. See `docs/CONTRACT.md` for the cross-process contract.

The goal: **actual Minecraft Java 26.3** running beside Lethal Company (host = Lethal Company,
guest = Minecraft), each real game a mod on each side, verified end-to-end — not a lookalike.

## Session 1 — 2026-12-26 (recon, route, guest build, host skeleton, transport probe)

### Recon
- Machine: GPU NVIDIA GTX 1650, Windows 10 x64, Steam running. No Lethal Company / Minecraft process
  was running at recon time.
- `um scan "Lethal Company"`: Unity 2022.3.62f2 Mono, x64, Steam appid 1966720, buildid 22825947,
  saves at `%USERPROFILE%\AppData\LocalLow\ZeekerssRBLX\Lethal Company`; no anti-cheat,
  no loader installed yet. `isHostingGame` / `disableSteam` flags exist in `GameNetworkManager`
  (single-player/offline path); main menu scripts `MenuManager` / `QuickMenuManager`.
- Lethal Company uses **HDRP**: `Unity.RenderPipelines.HighDefinition.Runtime.dll`,
  `Core.Runtime.dll`, `ShaderGraphLibrary` present in `Lethal Company_Data\Managed`. That matters
  for the host compositor: built-in shaders (`UI/Default`, etc.) are not an HDRP world-render path.
- Open decompile of LC `Assembly-CSharp.dll` (ilspycmd 9.1.0.7988 project mode, refs from
  `Managed`) at `%TEMP%\opencode\lc-decomp` (outside the repo, not committed):
  - `GameNetworkManager.localPlayerController` is the local player; `PlayerControllerB.gameplayCamera`
    is the first-person camera; `PlayerControllerB.visorCamera` is a second camera on the player
    prefab; `StartOfRound.SwitchCamera` sets `activeCamera` and the `MainCamera` tag on the
    selected camera.
  - `StartOfRound.mapScreen` (`ManualCameraRenderer`) has `onScreenMat` / `offScreenMat` with a
    `cameraMaterial` per view — an in-world screen material that already shows a texture.
  - `HUDManager` is the HUD; `TVScript.tvMesh` / `tvOnMaterial` is a VideoPlayer screen.
- Guest side: Minecraft **Java 26.3** + Fabric. Chose Loom **dev client** (`gradlew runClient`, own
  `mc/run` folder, 1280x720) rather than touching the user's `.minecraft` profile.
  - Downloaded Temurin JDK **25.0.5.1+2** → `tools-external\jdk25\jdk-25.0.5.1+2` (MC 26.3 ships
    unobfuscated and needs Java 25).
  - Loom 1.18.4 / Gradle 9.7.1 wrapper (copied from the OW example), loader 0.19.5, Fabric API
    0.162.0+26.3, `org.java-websocket:Java-WebSocket:1.6.0` (jipped in).
- Downloaded **BepInEx 5.4.23.6** x64 (`tools-external\BepInEx_win_x64_5.4.23.6.zip`), extracted to
  `tools-external\bepinex-staging` for references. **Not installed into the game yet** (needs the
  user's OK first).
- Portable .NET 8 SDK at `%LOCALAPPDATA%\Microsoft\dotnet-sdk\dotnet.exe`
  (8.0.404) builds the host plugin.

### Decisions
- **Pose math (to verify):** 1 LC metre = 1 MC block; `MC = (LC.x, LC.y, -LC.z)`,
  `MC.yaw = (LC.yaw + 180) mod 360`, `MC.pitch = LC.pitch` (Unity +X and MC +pitch both look
  down), `MC.roll = -LC.roll` (unverified). The Outer Wilds example's contract had yaw/pitch signs
  that looked inverted; the Z-mirror derivation above is the starting point and the landmark
  oracle must settle it against the running host.
- **Transport:** guest WebSocket **server** on `127.0.0.1:25690` (`-Dlethalcraft.port`), host
  client with 1 s retries; handshake `hello` = `{"t":"hello","v":1,"shm":"Local\\LethalCraftFrame","pid":N}`;
  the server refuses any `Origin` header. Frames via Win32 pagefile-backed named mapping
  `Local\LethalCraftFrame`, layout `LCFF` v1 (BCFF-derived: 4096 header + 3 slots × 24,883,200
  stride, 3 layers colour/depth/overlay, max 1920×1080, ~71.2 MiB).
- **Guest readback:** own FBO + raw `glReadPixels` (`FrameExporter.readTexture` from the OW example)
  because MC 26.3's `copyTextureToBuffer`/`GpuTexture` readback came back black in that example.
- **Host frame reader:** raw kernel32 P/Invoke (`OpenFileMappingW` + `MapViewOfFile` +
  `VirtualQuery`), **not** `MemoryMappedFile.OpenExisting`: LC's Managed folder has no
  `System.IO.MemoryMappedFiles.dll`. Found by checking the game's DLL list before writing code.
- **Host plugin target framework:** `netstandard2.1` — LC's `UnityEngine.CoreModule` is built
  against `netstandard 2.1`, so netstandard2.0 fails with CS1705 (observed).
- **Host rendering:** first proof IMGUI `OnGUI` overlay (`GUI.DrawTexture`); slice 1 target is a
  depth-tested in-world quad using `HDRP/Unlit` (or cloned `mapScreen.onScreenMat`) since LC is
  HDRP and built-in shaders are not a world path. Shader/material probes are built into the dev
  bridge (`shaders`, `mats`, `clonemat`).

### Work done
- Guest project `mc/` written and **built**: `gradlew build` →
  `mc/build/libs/lethalcraft-0.1.0.jar` (154,718 bytes), BUILD SUCCESSFUL in 4m16s (first run
  downloaded Gradle 9.7.1 + MC 26.3 + Fabric API). Sources: `LethalCraft`, `WorldBridge`,
  `LethalCraftClient`, `HostLink`, `HostState`, `FrameExporter`, `SharedMemory`,
  `CameraMixin`, `GameRendererMixin`. Not launched yet.
  - `LethalCraftClient` auto-creates/opens flat void world `lethalcraft` (creative, flying,
    gamerules off for time/weather/spawns, `pauseOnLostFocus=false`), guarded by
    `-Dlethalcraft.noAutoWorld`.
  - `FrameExporter` creates the mapping on the first captured frame, captures world layer before
    `render3dHud` and overlay at the end of `GameRenderer.render`, rotates 3 slots with seqlock.
- Host plugin `host/` written and **built**: `dotnet build LethalCraft.csproj -c Release` →
  `host/bin/Release/LethalCraft.dll` (42,496 bytes), 0 warnings, 0 errors (BepInEx references from
  staging). Files: `LethalCraftPlugin.cs`, `HostRuntime.cs`, `HostLink.cs`, `FrameReader.cs`,
  `Compositor.cs`, `HostBridge.cs`, `DevBridge.cs`; `LethalCraft.csproj`.
  - `HostRuntime` + `Compositor` + `HostBridge` + `DevBridge` all `DontDestroyOnLoad` children of
    one runtime object created in the plugin's `Awake`.
  - `DevBridge` (enabled only when `dev.enabled` exists in `BepInEx\plugins\LethalCraft\`):
    command file appends tracked by byte offset; commands: `wait`, `waitfor`, `shot`, `dump`,
    `overlay [center|full|x y w h]`, `quad`, `off`, `place [d]`, `at`, `size`, `cmd`, `pin`,
    `hold`/`oracle on|off`, `shaders`, `mats`, `clonemat [auto|map|tv]`.
- `docs/CONTRACT.md` and `.gitignore` written.

### Probes run
1. **Win32 named-mapping interop (before wiring either game): PASS.**
   JDK 25 FFM writer `tools-external\probe\ShmCreate.java` created `Local\LethalCraftFrame` with
   `CreateFileMappingW(INVALID_HANDLE_VALUE, PAGE_READWRITE, ...)` (74,653,696 bytes) and wrote the
   `LCFF` header; .NET 8 reader `tools-external\probe-cs` opened it with `OpenFileMappingW` +
   `MapViewOfFile` + `VirtualQuery`: `capacity=74653696 magic=0x4646434C version=1
   stride=24883200 max=1920x1080`, and saw the live `publish` counter tick 2 → 3 → 4 → 5.
   So FFM-created Win32 named mapping ↔ .NET/kernel32 `OpenFileMappingW` interoperate on this
   machine.
2. **Host plugin build:** `netstandard2.0` → CS1705 (Unity assemblies need netstandard 2.1); after
   switching to `netstandard2.1` and adding `Unity.Netcode.Runtime` (TVScript is a NetworkBehaviour)
   and `UnityEngine.ScreenCaptureModule` (`ScreenCapture`), build succeeds.

### Blocked / waiting on the user
- Permission to **install BepInEx 5.4.23.6 into `D:\Steam\steamapps\common\Lethal Company`**, launch
  Lethal Company for tests, and drive its mouse/keyboard for solo play (toolkit rule: ask first).
- `um backup create` for the Lethal Company saves before the first modded launch (planned).

### Next
- Launch the guest dev client (`gradlew runClient`) and confirm from its log + screenshot that MC
  26.3 opens `lethalcraft`, listens on 25690, creates the mapping and exports frames.
- After permission: install BepInEx, deploy `LethalCraft.dll` + `dev.enabled`, launch LC, read
  `BepInEx\LogOutput.log` and `dev_log.txt` (`dump`, `shaders`, `mats`).
- Solo-run the host, then verify the pose mapping with the landmark oracle and the in-world quad.

## Session 2 — 2026-12-26 (BepInEx installed, live pipeline, overlay + HDRP quad, landmark oracle)

### Permission and install
- User permission given: *"Yes, install and drive"* — install BepInEx 5.4.23.6 into Lethal Company, back up
  saves, launch LC offline single-player, synthesize keyboard/mouse input, take screenshots.
- **Save backup (before the first modded launch):** `um backup create` →
  `%USERPROFILE%\.universal-modder\backups\lethal-company-saves\20261226-162853.zip` (5 files +
  `_um_manifest.json`: `LCGeneralSaveData`, `LCSaveFile1`, `LCSaveFile2`, `Player.log`, `Player-prev.log`).
- `um win setup` completed (ffmpeg/gfxcapture + `WinDrive.ps1` / `ProcLoopback.ps1`); `um win shot` and
  `um win drive` work against the LC window.
- Installed **BepInEx 5.4.23.6 x64** into `D:\Steam\steamapps\common\Lethal Company` (`winhttp.dll`,
  `doorstop_config.ini`, `.doorstop_version`, `BepInEx\`). Deployed `LethalCraft.dll`, `dev.enabled`,
  `dev_commands.txt` into `BepInEx\plugins\LethalCraft\`. Final deployed DLL: 47,104 bytes, 17:05:00.

### BepInEx 5.4.23.6 did not tick the plugin — config fix
- **Symptom:** `LethalCraft 0.1.0 loaded (port 25690, enabled True)` appeared in `LogOutput.log`, but nothing
  from `HostRuntime.Start`/`Update` ever ran (no `runtime object created`, no link log).
- **Cause:** with BepInEx 5's default preloader entrypoint (`[Preloader.Entrypoint]` `Application/.cctor` on
  this Unity 2022.3.62f2 Mono build), `BepInEx_Manager` never ticks on this game (BepInEx issues #420, #1393
  class of problem): plugin `Awake` runs during `Chainloader.Start` but Unity never calls `Start`/`Update`/
  coroutines on the manager the plugin lives on.
- **Fix** in `BepInEx\config\BepInEx.cfg` (keep these):
  - `[Chainloader] HideManagerGameObject = true`
  - `[Preloader.Entrypoint]` `Type = MonoBehaviour`, `Method = .cctor`, `Assembly = UnityEngine.CoreModule.dll`
- After the change the plugin ticks: `runtime object created (frame 1, scene 'InitSceneLaunchOptions')`,
  `runtime init: port 25690 ... hideFlags HideAndDontSave`, `dev bridge on`.
- Also fixed a Unity magic-message collision: `DevBridge.OnPreCull(Camera)` → renamed `HandlePreCull(Camera)` and
  subscribed to `Camera.onPreCull` (Unity would otherwise log `Script error: OnPreCull ... may not have any
  parameters` and skip it).

### DevBridge `Poll` ObjectDisposedException flood (fixed)
- **Symptom:** every `HostRuntime.Update` threw `ObjectDisposedException: Cannot access a disposed object.
  Object name: 'Stream has been closed'`; `dev_commands.txt` lines queued at 16:46 never ran.
- **Cause:** `DevBridge.Poll` read `stream.Length` *after* the `StreamReader` had been disposed, and the
  `StreamReader` owns/disposes the `FileStream` by default.
- **Fix:** read `long length = stream.Length` before creating the reader, pass `leaveOpen: true`, set
  `_offset = length` after the read, and catch all `Exception` (this runs every frame). Rebuilt 44,032 bytes
  and redeployed 16:49:14.

### Live run (first full pipeline)
- **Guest:** `D:\LethalCraft\tools-external\run-guest.ps1` launches `gradlew.bat runClient` detached with
  `JAVA_HOME=tools-external\jdk25\jdk-25.0.5.1+2`, output to `tools-external\mc-run.log`. MC client (java
  PID 14112) started 16:49:30; log: `lethalcraft loaded` (16:49:38), `host link listening on
  127.0.0.1:25690`, `opening world lethalcraft`, hotbar pre-filled via commands (16:49:45), `frame export:
  Win32 mapping Local\LethalCraftFrame (71 MB, max 1920x1080)` at 16:52:23 once the first capture ran.
  (An earlier MC run 16:45–16:47 exited cleanly on its own — cause not established, possibly the window was
  closed; the detached relaunch stayed up for the rest of the session.)
- **Host:** `um win launch --steam 1966720`; LC launches straight into the ship save (single-player, offline).
  Host link connected at 16:51:17 (`host connected from /127.0.0.1`), `hello` gave `shm Local\LethalCraftFrame
  pid 14112`, reader opened `max 1920x1080`, texture `1280x720`.
- **Frames:** guest publishes continuously (~60 fps; guest frame counter 88,655 by 17:07); host reads the
  same rate. Final run 17:05:51→17:07:05: 3,448 reads, 1 torn (discarded by the seqlock), 1 miss, 0 wrong
  magic, newest frame age 0–40 ms, 0 stale hides.
- **Host is scene-stable:** `SampleSceneRelay`, `MainCamera` tag `MainCamera`, `PlayerCamera()` resolves
  `Environment/HangarShip/Player/ScavengerModel/metarig/CameraContainer/MainCamera` every frame.

### Composite 1 — IMGUI overlay (PASS)
- Default `Mode = Overlay`: `OnGUI` draws the guest texture centred at 60 % of 1920×1080 → 1152×648 rect.
  Screenshot `tools-external\lc-shot-6.png` (16:53) and `shots/final-overlay.png`: Lethal Company's ship
  interior with a live Minecraft frame (blue sky gradient, sun, clouds, gold block, player's hand).
- Colours are the guest's own (drawn after post-processing); world geometry never occludes it.

### Host render pipeline findings
- `shaders` (loaded, 126): `HDRP/Unlit`, `HDRP/Lit`, `HDRP/LayeredLit`, `HDRP/Decal`, `HDRP/TerrainLit`,
  `HDRP/DefaultFogVolume`, `GUI/Text Shader`, ... `Shader.Find` succeeds for `HDRP/Unlit`, `HDRP/Lit`,
  `UI/Default`, `Sprites/Default`, `Standard`, `Unlit/Texture`.
- `mats`: `mapScreen.onScreenMat` = `'MapScreen'`, shader `HDRP/Unlit`, queue 2000, textures `[_MainTex,
  _DistortionVectorMap, _EmissiveColorMap, _UnlitColorMap]`; `mapScreen.offScreenMat` = `'BlackScreen'`,
  `HDRP/Lit`, queue 2225; no `TVScript` in the ship scene.

### Composite 2 — in-world HDRP quad (PASS, with exposure caveat)
- `quad` + `place <d>` puts a 3.2×1.8 m mesh `d` metres ahead of the player camera, normal toward the camera,
  material = fresh `Material(Shader.Find("HDRP/Unlit"))` with the frame texture on `_UnlitColorMap`,
  duplicate textures cleared, `_CullMode = 0`, `_EmissiveColor` black.
- **Depth test works:** ship geometry in front occludes the picture; seen at oblique angles, partially cut
  off by walls/columns (`shots/oracle-turn.png`, `tools-external\lc-oracle-turn.png`).
- **Washed out at white `_UnlitColor`:** in the ship's HDRP exposure/tonemapping, the texture came out
  over-bright — overlay sky `(184,211,255)` → quad `(240,244,252)`, overlay `(135,177,255)` → `(142,228,252)`.
  Cloning the game's own `mapScreen.onScreenMat` (`clonemat map`, `clonemat map raw`) gave *identical*
  output (its `_UnlitColor` is also `(1,1,1,1)`), so it is the pipeline, not the material.
- **Calibration** (same pose, `setc _UnlitColor k k k 1`, pixel probe at sky top / pale lower area):

  | `_UnlitColor` k | sky top | lower area |
  |---|---|---|
  | overlay (raw, reference) | (136,178,255) | (184,211,255) |
  | 1.00 | (142,225,252) | (240,244,252) |
  | 0.80 | (116,182,246) | (193,217,244) |
  | **0.75** | (98,166,244) | (182,206,242) |
  | 0.70 | (86,158,239) | (161,193,235) |
  | 0.65 | (82,147,220) | (146,177,214) |

  `0.75` chosen and baked into `AdoptMaterial` for `HDRP/*` shaders (`Color(0.75,0.75,0.75,1)`); screenshots
  `shots/cal-0.75.png` vs `shots/cal-overlay.png` look the same in brightness (slight desaturation from
  tonemapping). Caveat: calibrated in the ship interior; scene exposure changes with location/lighting.
- New dev commands added for this: `matprops` (all shader properties + live values), `setc`, `setf`,
  `qshader`, `clonemat <which> raw`.

### Landmark oracle — pose conversion verified through the live host
- **Run 1 (16:55:28):** host pose raw LC pos `(5.729, 2.650, −13.351)`, euler `(63.52°, 37.64°, 0.41°)`,
  fwd `(0.272, −0.895, 0.353)` → converted `mc pos (5.729, 2.650, 13.351), yaw 217.64, pitch 63.52`.
  Target = pos + fwd × 5 m → LC `(7.09, −1.82, −11.59)` → `cmd setblock 7 -2 11 minecraft:gold_block`.
  The gold block appeared in the centre of the Minecraft frame inside LC (`tools-external\lc-gold-oracle.png`).
- **Run 2 (17:04, after driving the camera):** `um win drive --proc 'Lethal Company' focus 'rel 420 0'
  'rel 0 -160'` turned the LC camera; new pose raw LC pos `(4.530, 2.643, −14.226)`, euler
  `(347.07°, 298.04°, 0.19°)`, fwd `(−0.860, 0.224, 0.458)` → `mc pos (4.530, 2.643, 14.226), yaw 118.04,
  pitch −12.93`. `cmd setblock 0 3 11 minecraft:gold_block` → block renders in the MC frame on the in-world
  quad (`shots/oracle-turn.png`, `tools-external\lc-oracle-turn.png`), at an oblique viewing angle, occluded
  by the ship wall/lamp where they cross in front. Yaw and pitch signs confirmed at two different headings.
- **Roll untested:** LC player camera euler z stayed within ±0.4° (negated roll is cosmetic at that size).
- `pin x y z yaw pitch fov` on the guest worked for isolating the guest camera (looking up at pitch −80
  showed the sun; pitch +80 showed the dark void).

### Final clean run (17:05:51 onward)
- Rebuilt host plugin with default calibrated quad colour (47,104 bytes, 0 warnings/0 errors), killed LC
  PID 3624, copied DLL, cleared dev files, relaunched LC (PID 868, 17:05:51); guest PID 14112 reconnected
  automatically.
- `dev_log.txt`: `place` → `quad source shader:HDRP/Unlit`, `_UnlitColor (0.75, 0.75, 0.75, 1)`, live frames
  0–27 ms old; `shots/final-quad.png` (in-world, depth-occluded, colours match overlay) and
  `shots/final-overlay.png` (IMGUI reference). `Player.log` has no Script error/exception lines;
  `LogOutput.log` no warnings/errors; MC log has one benign `SurfaceException: Cannot acquire minimized window`
  warning at 16:55:03 (guest window occluded/minimized for a frame) after which frames kept flowing.

### Known limits / not done
- Guest world `lethalcraft` is an empty flat void: only the two oracle gold blocks exist; hotbar is pre-filled.
  No LC terrain imported; `ground`/`clear` barrier wiring between `HostBridge`/`WorldBridge` not connected.
- LC movement is not forwarded to the guest player; MC's own player stays at spawn, the camera is detached and
  driven only by the host pose.
- Guest depth layer is exported and readable by the host reader but the compositor does not consume it.
- Quad `_UnlitColor` 0.75 is scene-specific (ship interior); brighter/darker HDRP scenes will shift it.
- Guest observed at 1280×720 only; 1920×1080 layout untested live.
- `WorldBridge`/`HostBridge` send methods for `ground`/`clear` exist on the guest but nothing sends them yet.
- Pending: `um publish check`, KB field note. Publishing a PR requires the user's explicit OK.

### Files touched this session
- `host/src/Compositor.cs`: HDRP quad material defaults (`_UnlitColor` 0.75), `MaterialPropsDump`,
  `SetQuadFloat`, `SetQuadColor`, `SetQuadShader`, `CloneGameMaterial(which, raw)`.
- `host/src/DevBridge.cs`: `Poll` fix, new commands `matprops`, `setf`, `setc`, `qshader`, `clonemat <which> raw`.
- `docs/CONTRACT.md`: pose status verified, compositing section, verification checklist.
- `README.md`, `tools/landmark-oracle.ps1` (new).
- `D:\Steam\steamapps\common\Lethal Company\BepInEx\config\BepInEx.cfg`: BepInEx 5 entrypoint fix (game folder).
- `tools-external\run-guest.ps1`: detached guest launcher (outside repo).

### Wrap-up checks
- `um publish check` on the repo folder fails only on `tools-external/` (git-ignored third-party BepInEx
  staging, expected); on a clean export of the shippable files (31 files, same excludes as `.gitignore`):
  **PASS, 0 failures, 0 warnings** (`%TEMP%\opencode\lc-publish-export`).
- KB field note written in the local KB cache:
  `knowledge/games/lethal-company/real-minecraft-java-inside-lethal-company-bepinex-5-on-hdrp-.md`;
  `um kb check` **PASS**, `um kb index` regenerated `INDEX.md` (396 notes). Not published (no `um kb pr`
  without the user's OK).
- Games closed after verification (LC PID 868, guest JVM PID 14112); BepInEx + plugin stay deployed in the
  LC folder, guest world stays in `mc/run/saves/lethalcraft`, backups untouched.

## Session 3 — 2026-12-27 (published: example PR #587, KB field note PR #588)

- User approved publishing the example and the KB field note. Signed in to GitHub via device flow (`gh`
  2.108.0 at `%USERPROFILE%\.local\bin\gh.exe`, account `78nik08-cmyk`, token scopes `gist`, `read:org`,
  `repo`); forked upstream `rehan-remade/universal-modder` to `78nik08-cmyk/universal-modder`.
- Upstream-facing edits: root `README.md` "Built with it" entry; example README links the field note and
  explains `tools-external/` scratch; example `.gitignore` also covers binaries/dev-bridge scratch; the KB
  note links the example folder and points build paths at it.
- Branches pushed to the fork (commits authored as `78nik08-cmyk`):
  - `example/minecraft-lethal-company-passthrough` — example (31 files) + root README;
  - `kb/lethal-company-real-minecraft-java-passthrough` — KB note + `knowledge/INDEX.md` + `index.json`.
- Checks before pushing: `um publish check` on the example: PASS 31 files, 0 failures, 0 warnings;
  `um kb check --index`: PASS.
- **Published:** PR [#587](https://github.com/rehan-remade/universal-modder/pull/587) (example, 32 files)
  and PR [#588](https://github.com/rehan-remade/universal-modder/pull/588) (KB note, 3 files); both open,
  mergeable, CI `test` runs waiting for maintainer approval (`action_required`, normal for a first-time
  contributor).
