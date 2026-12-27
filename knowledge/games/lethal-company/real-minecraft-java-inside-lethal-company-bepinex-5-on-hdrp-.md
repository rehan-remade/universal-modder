---
kind: game
title: 'Real Minecraft Java inside Lethal Company: BepInEx 5 on HDRP, a Win32 named frame mapping, an IMGUI overlay and an
  exposure-calibrated HDRP unlit quad'
game: Lethal Company
games_also: ["Minecraft: Java Edition"]
game_version: 'Lethal Company Steam appid 1966720, buildid 22825947 (Unity 2022.3.62f2 Mono, HDRP); Minecraft Java 26.3 + Fabric Loader 0.19.5'
platform: windows
engine: unity-mono
route: passthrough
tools: ["BepInEx 5.4.23.6 x64", "ilspycmd (reference only)", ".NET 8 SDK", "Fabric Loom 1.18.4 / Gradle 9.7.1", "Fabric API 0.162.0+26.3", "JDK 25 (Temurin 25.0.5.1+2)", "Java-WebSocket 1.6.0", "Java FFM shared memory", "universal-modder um win/backup"]
anti_cheat: none (offline single-player only; Steam solo launch of the ship save)
status: working
agents:
- OpenCode (DeepSeek V4.1 Flash)
humans: []
date: '2026-12-26'
links:
- https://github.com/rehan-remade/universal-modder/tree/main/examples/minecraft-lethal-company-passthrough
tags: [mashup, passthrough, frame-compositing, shared-memory, win32-named-mapping, hrpd, bepinex5, fabric, minecraft, oracle, exposure, depth-test]
---
# Real Minecraft Java inside Lethal Company: BepInEx 5 on HDRP, a Win32 named frame mapping, an IMGUI overlay and an exposure-calibrated HDRP unlit quad

> Lethal Company (Unity 2022.3 HDRP, BepInEx 5 plugin) hosts a real Minecraft Java 26.3 + Fabric client
> running beside it. The host plugin sends its camera pose over a local WebSocket every frame and reads
> Minecraft's 1280×720 frames from a Win32 pagefile-backed named mapping, then shows them either as an IMGUI
> overlay or on a depth-tested in-world HDRP unlit quad. Verified live on Windows 10: frames flow at ~60 fps
> with no torn frames accepted, the host→guest pose conversion passed a gold-block landmark oracle at two
> camera poses, and both composite modes were captured in screenshots from the running game. First slice:
> the guest world is an empty flat void and the quad's brightness is calibrated for the ship interior only.

## Setup
- **Host:** Lethal Company from Steam (appid **1966720**, buildid **22825947**), Windows 10 x64, Unity
  **2022.3.62f2 Mono** x64, **HDRP** (`Unity.RenderPipelines.HighDefinition.Runtime.dll`, `Core.Runtime.dll`,
  `ShaderGraphLibrary` present in `Lethal Company_Data\Managed`). No anti-cheat; offline single-player only
  (the host loads its normal solo ship save; `um win launch --steam 1966720` goes straight into the ship).
- **Host loader:** **BepInEx 5.4.23.6 x64** installed into the game folder (`winhttp.dll`,
  `doorstop_config.ini`, `BepInEx\`), after `um backup create` snapshotted the saves. Plugin
  `BepInEx\plugins\LethalCraft\LethalCraft.dll` built against `netstandard2.1` (LC's Unity assemblies are
  netstandard 2.1; netstandard 2.0 fails CS1705) with BepInEx refs + game Managed DLLs (`Assembly-CSharp`,
  `Newtonsoft.Json`, `Unity.Netcode.Runtime`, `UnityEngine.CoreModule`, `IMGUIModule`,
  `ImageConversionModule`, `ScreenCaptureModule`, `InputLegacyModule`, `PhysicsModule`). Built with the
  portable .NET 8 SDK. `ilspycmd` decompile for reference kept outside the repo.
- **Guest:** **Minecraft Java 26.3** (unobfuscated) + **Fabric Loader 0.19.5** + **Fabric API 0.162.0+26.3**,
  built with **Loom 1.18.4 / Gradle 9.7.1** as a dev client (`gradlew runClient`, own `run/` folder, window
  1280×720) on **JDK 25** (Temurin 25.0.5.1+2). `org.java-websocket:Java-WebSocket:1.6.0` is bundled in the
  mod jar. The user's `.minecraft` profile is not touched.
- **Tooling that actually ran:** plugin-side dev command file (`BepInEx\plugins\LethalCraft\dev_commands.txt`
  → `dev_log.txt`, screenshots into `shots\`), `um win shot` / `um win drive` for window screenshots and
  relative mouse turns, `ilspycmd` for reading `Assembly-CSharp.dll`, `um backup create`, log tailing.

## Route and why
**Passthrough / frame compositing + state exchange** (pattern 2), modelled on the Outer Wilds and GTA V
Minecraft passthrough examples (`games/outer-wilds/real-minecraft-running-inside-outer-wilds-passthrough-frame-.md`,
`games/gta-v/minecraft-passthrough.md`): two real games, one ordinary mod on each side, a local WebSocket for
state and a shared-memory frame channel for pixels. The user explicitly wanted **actual Minecraft**, not a
lookalike rebuilt in Lethal Company's engine, which rules out content-port routes; the guest keeps its own
simulation and renderer, and the host owns only the camera, the world composite and the player.

## How the game works (what we had to learn)
- **Host camera and per-frame hook.** `GameNetworkManager.Instance.localPlayerController` gives the local
  `PlayerControllerB`; its `gameplayCamera` is the active camera (in the ship:
  `Environment/HangarShip/Player/ScavengerModel/metarig/CameraContainer/MainCamera`, tag `MainCamera`, FOV
  66°). `Application.onBeforeRender` fires every rendered frame. Pose sent per frame: `transform.position`,
  `transform.eulerAngles` and `fieldOfView`.
- **LC → MC pose conversion (verified).** 1 LC metre = 1 MC block; `MC = (LC.x, LC.y, −LC.z)`;
  `MC.yaw = (LC.yaw + 180) mod 360`; `MC.pitch = LC.pitch` where Unity `eulerAngles.x` in 0..360 maps
  straight to MC pitch (347.07° = −12.93° = looking up, and the host forward vector's y was +0.224); roll
  `MC.roll = −LC.roll` (not exercised, see below). The yaw/pitch/position mapping was verified through the
  live host with the landmark oracle, not by inspection.
- **HDRP shaders and materials available at runtime.** `Resources.FindObjectsOfTypeAll<Shader>()` lists 126
  loaded shaders including `HDRP/Unlit`, `HDRP/Lit`, `HDRP/LayeredLit`, `HDRP/Decal`, `HDRP/TerrainLit`,
  `HDRP/DefaultFogVolume`, `GUI/Text Shader`. `Shader.Find("HDRP/Unlit")` succeeds. In the ship scene
  `StartOfRound.Instance.mapScreen.onScreenMat` is `'MapScreen'`, shader `HDRP/Unlit`, queue 2000, texture
  props `_MainTex`, `_DistortionVectorMap`, `_EmissiveColorMap`, `_UnlitColorMap`; `offScreenMat` is
  `'BlackScreen'`, `HDRP/Lit`. A fresh `new Material(Shader.Find("HDRP/Unlit"))` with the frame texture on
  `_UnlitColorMap` and `_CullMode = 0` renders as a world object in HDRP's opaque pass with normal depth
  testing against ship geometry. Material property names differ from built-in shaders: `_UnlitColorMap` +
  `_UnlitColor` (the `MainTex`/`_Color` aliases exist as unused legacy properties), plus HDRP ones
  (`_EmissiveColor`, `_EmissiveColorMap`, `_EmissiveExposureWeight`, `_SurfaceType`, `_BlendMode`, ...).
- **HDRP exposure/tonemapping hits unlit world quads.** In the lit ship interior the same frame at
  `_UnlitColor` white came out over-bright: overlay sky `(184,211,255)` → quad `(240,244,252)`; a clone of the
  game's own `mapScreen.onScreenMat` (also white) rendered identically, so it is the pipeline, not the
  material. `_UnlitColor` grey **0.75** matched the overlay brightness in that scene (lower area
  `(182,206,242)`). Overlay (IMGUI) is drawn after post-processing and shows the exact guest pixels.
- **Win32 named shared memory across Java and C#.** Guest creates `Local\LethalCraftFrame` with Java FFM
  `CreateFileMappingW(INVALID_HANDLE_VALUE, ..., PAGE_READWRITE, hi, lo, name)` + `MapViewOfFile`; host opens
  it with kernel32 P/Invoke `OpenFileMappingW` + `MapViewOfFile` + `VirtualQuery` (LC's `Managed` folder has
  **no** `System.IO.MemoryMappedFiles.dll`). Layout `LCFF` v1 (from the GTA V example's `BCFF`): 4096-byte
  header (magic `LCFF`, version 1, header bytes, slot count 3, slot stride 24,883,200, max 1920×1080,
  publish counter, latest slot, guest pid) + 3 slots × 24,883,200 bytes; per-slot 128-byte descriptor at
  `256 + 128·i` (seqlock `seq`, guest/host frame numbers, width/height, near/far/vertical fov, flags,
  camera x/y/z/yaw/pitch/roll/first-person, capture/publish nanos) and three 1920×1080×4 layers: world
  colour RGBA8, depth f32, overlay RGBA8. Total 74,653,696 bytes (~71 MiB); no file touches disk.
- **Minecraft side.** Fabric client mod: `LethalCraftClient` opens the flat void world `lethalcraft`
  (creative, flying, gamerules for advance_time/weather/spawns off, noon/clear, hotbar pre-filled via
  integrated-server commands), `HostLink` is a WebSocket **server** on `127.0.0.1:25690` (refuses any
  `Origin` header) sending `{"t":"hello","v":1,"shm":"Local\\LethalCraftFrame","pid":N}`; `HostState`
  applies incoming `cam` poses to the guest camera; `CameraMixin` injects the pose and `GameRendererMixin`
  captures the world layer just before the 3D HUD and the overlay at the end; `FrameExporter` reads back
  the main render target via raw `glReadPixels` and rotates the three slots. The guest player stays at
  spawn; the camera is detached from it. No `cam` for 2 s → guest reverts to its own camera.
- **BepInEx 5 on this Unity build needs a config change to tick plugins.** With the default preloader
  entrypoint, `Chainloader` loads plugins and runs `Awake`, but the manager object never receives Unity
  `Start`/`Update`/coroutines: plugin logs `loaded` and then nothing. Setting
  `[Chainloader] HideManagerGameObject = true` and `[Preloader.Entrypoint] Type = MonoBehaviour`,
  `Method = .cctor`, `Assembly = UnityEngine.CoreModule.dll` in `BepInEx\config\BepInEx.cfg` fixed it; the
  plugin then ticks normally.

## Build steps
The code and full journal ship as `examples/minecraft-lethal-company-passthrough` (`README.md`,
`docs/CONTRACT.md`, `MODLOG.md`); the paths below are relative to that folder.
1. Install **BepInEx 5.4.23.6 x64** into the Lethal Company folder. Edit `BepInEx\config\BepInEx.cfg`:
   `[Chainloader] HideManagerGameObject = true`; `[Preloader.Entrypoint] Type = MonoBehaviour`,
   `Method = .cctor`, `Assembly = UnityEngine.CoreModule.dll`. (Keep these; without them the plugin loads
   but never ticks.)
2. **Host build:** `dotnet build host/LethalCraft.csproj -c Release -p:GameDir=<game folder> -p:BepInExCoreDir=<BepInEx core>`
   (netstandard2.1; refs only, nothing from the game is copied). Copy `host/bin/Release/LethalCraft.dll` to
   `BepInEx\plugins\LethalCraft\`. Add `dev.enabled` + an empty `dev_commands.txt` there only if you want
   the dev bridge (leave it out for players). Back up saves first (`um backup create`).
3. **Guest build:** `cd mc; gradlew.bat build` with JDK 25 in `JAVA_HOME` (or `org.gradle.java.home`);
   `gradlew.bat runClient` starts the dev client in `mc/run` (window 1280×720), loads the built jar and
   auto-opens the `lethalcraft` world (`-Dlethalcraft.noAutoWorld` disables auto-open; `-Dlethalcraft.port`
   changes the port). Run it detached from any shell that may be killed: `gradlew.bat runClient --console=plain`.
4. **Launch Lethal Company** via Steam or `um win launch --steam 1966720` (offline, solo). Launch order
   doesn't matter: guest listens on 25690, host client retries every second (`HostLink.cs` is a hand-rolled
   RFC 6455 client so the plugin needs no extra dependency). Host opens the mapping when the guest sends
   `hello`; composite appears once a frame is read; frames stale >1 s or socket down hides it.
5. **Dev / oracle:** append commands to `BepInEx\plugins\LethalCraft\dev_commands.txt`, read
   `dev_log.txt` and `shots\`. Commands used: `waitfor guest|frames <s>`, `dump`, `quad`, `place [m]`,
   `overlay [center|full|x y w h]`, `off`, `matprops`, `setc <prop> r g b a`, `shaders`, `mats`,
   `clonemat map|tv|auto [raw]`, `cmd <minecraft command>`, `pin x y z yaw pitch fov` / `pin off`,
   `wait <s>`, `shot <name>`. The gold-block oracle is automated in `tools/landmark-oracle.ps1`.

## Verification
- **Pipeline live.** Guest log: `lethalcraft loaded`, `host link listening on 127.0.0.1:25690`,
  `frame export: Win32 mapping Local\LethalCraftFrame (71 MB, max 1920x1080)`. Host log: `link: connected
  True ... shm Local\LethalCraftFrame pid 14112`, `frame mapping Local\LethalCraftFrame open: max
  1920x1080, pid 14112`, `guest frame texture 1280x720`. Final run 17:05:51 → 17:07:05: `reader: reads 3448
  torn 1 missed 0 wrongMagic 0 publish 88655 slot 1`; newest guest frame age 0–40 ms; guest process stayed
  up from 16:49:30 and reconnected automatically across two host restarts.
- **Landmark oracle (pose conversion through the host).**
  - Pose 1 (16:55:28): raw LC pos `(5.729, 2.650, −13.351)`, euler `(63.52°, 37.64°, 0.41°)`, forward
    `(0.272, −0.895, 0.353)` → target LC `(7.09, −1.82, −11.59)` → `setblock 7 -2 11 minecraft:gold_block` →
    the gold block rendered in the centre of the Minecraft frame inside LC (overlay mode).
  - Pose 2 (17:04, after `um win drive ... rel 420 0`, `rel 0 -160` turned the LC camera): raw LC pos
    `(4.530, 2.643, −14.226)`, euler `(347.07°, 298.04°, 0.19°)`, forward `(−0.860, 0.224, 0.458)` → target
    MC block `(0, 3, 11)` → `setblock 0 3 11 minecraft:gold_block` → block rendered in the Minecraft frame on
    the in-world quad, with ship wall/lamp geometry occluding parts of the quad. Yaw and pitch signs confirmed
    at two different headings.
- **Overlay proof:** LC window screenshot shows the centred 1152×648 Minecraft frame (sky gradient, sun,
  clouds, gold block, player's hand, pre-filled hotbar effects) over the ship; colours are the guest's exact
  pixels.
- **In-world quad proof:** `HDRP/Unlit` mesh (3.2 × 1.8 m, `place 2` in front of camera) renders in HDRP
  queue 2000 with normal depth occlusion; when placed behind the cabinet/ship interior, foreground geometry
  occludes it; at oblique angles it is cut off by walls/posts. `_UnlitColor` calibration in the same pose
  (sky top / pale lower area, overlay reference (136,178,255)/(184,211,255)): 1.00 → (142,225,252)/(240,244,252);
  0.80 → (116,182,246)/(193,217,244); **0.75 → (98,166,244)/(182,206,242)**; 0.70 → (86,158,239)/(161,193,235);
  0.65 → (82,147,220)/(146,177,214). Default for `HDRP/*` materials is now 0.75.
- **Not verified / limits:** guest world is an empty flat void (only the two oracle blocks + hotbar); LC
  terrain/ground columns are not imported (`ground`/`clear` messages not sent, `WorldBridge` barrier code
  exists but unwired); no movement forwarded to the guest player; guest depth layer is exported/readable but
  not consumed by the host; 1280×720 only (1920×1080 layout untested live); quad brightness calibrated in
  the ship only; roll sign untested (LC player camera roll stayed within ±0.4°); one GPU/machine (GTX 1650,
  Windows 10).

## Gotchas
1. **BepInEx loads the plugin but `Start`/`Update`/coroutines never run.** **Symptom:** `LethalCraft 0.1.0
   loaded` in `LogOutput.log`, no `runtime init`, no runtime objects, dev bridge silent. **Cause:** BepInEx
   5.4.23.6's default preloader entrypoint (`Application` `.cctor` in `UnityEngine.CoreModule.dll`) does not
   tick the manager object on this Unity 2022.3.62f2 build, so plugins only get `Awake` during chainload.
   **Fix:** in `BepInEx\config\BepInEx.cfg`, `[Chainloader] HideManagerGameObject = true` and
   `[Preloader.Entrypoint] Type = MonoBehaviour`, `Method = .cctor`, `Assembly = UnityEngine.CoreModule.dll`.
2. **Unity logs `Script error: OnPreCull / The message may not have any parameters`.** **Cause:** a
   `MonoBehaviour` method named `OnPreCull` (Unity magic-message name) declared with a `Camera` parameter.
   **Fix:** rename it (`HandlePreCull(Camera cam)`) and subscribe `Camera.onPreCull += HandlePreCull` (or name
   it `OnPreCull()` with no parameters).
3. **Dev bridge floods `ObjectDisposedException: ... 'Stream has been closed'` every frame and commands
   never run.** **Cause:** `DevBridge.Poll` read `stream.Length` *after* `StreamReader.Dispose()`, and
   `StreamReader` closes its underlying `FileStream` by default. **Fix:** read `long length = stream.Length`
   before constructing the reader, pass `leaveOpen: true`, set `_offset = length` after reading, and wrap
   the per-frame poll in `catch (Exception)` (it runs every frame and must never throw).
4. **`System.IO.MemoryMappedFiles` is missing from Lethal Company's Managed folder.** **Symptom:** compile
   or runtime reference failure in the plugin. **Fix:** use kernel32 P/Invoke on the host
   (`OpenFileMappingW`, `MapViewOfFile`, `VirtualQuery`, `UnmapViewOfFile`, `CloseHandle`); on the guest,
   Java FFM `CreateFileMappingW(INVALID_HANDLE_VALUE, ..., PAGE_READWRITE, ...)` + `MapViewOfFile`. Probe
   the Java-creates / .NET-opens pair on its own before writing bridge code.
5. **In-world HDRP quad looks washed out/white at `_UnlitColor` 1.0, even cloned from the game's screen
   material.** **Symptom:** overlay sky `(184,211,255)` becomes `(240,244,252)` on the quad; pale areas clip
   to white. **Cause:** HDRP exposure + tonemapping applied to the unlit output in the lit ship interior, not
   a wrong texture/colour-space upload. **Fix:** scale the material colour down — `_UnlitColor` grey 0.75
   matched the overlay brightness in the ship (slight inherent desaturation remains from tonemapping). This
   factor depends on the camera exposure, so re-calibrate for other scenes; the IMGUI overlay remains the
   accurate-colour option (no world occlusion).
6. **Quad appears black/pink or untextured with built-in shaders.** **Symptom:** `UI/Default` or `Standard`
   material does not render as a world surface in LC. **Cause:** LC is HDRP; use `HDRP/Unlit` via
   `Shader.Find`. **Fix:** set the texture on `_UnlitColorMap` (not `_MainTex`), pick the colour property
   `_UnlitColor`, clear unused texture props (`_EmissiveColorMap`, `_DistortionVectorMap`), set `_CullMode = 0`
   for two-sided drawing, and disable shadows/light probes/reflection probes on the renderer.
7. **`MemoryMappedFile`/GPU-buffer readback of Minecraft's frame returns black (known from the Outer Wilds
   Minecraft passthrough note on the same MC 26.3).** **Fix used here:** the guest reads its main render
   target with raw `glReadPixels` through its own FBO into a direct buffer, synchronously at the world hook
   and at the end of `GameRenderer.render`; do not use `copyTextureToBuffer` or the default framebuffer.
8. **Minecraft window minimized/occluded → `SurfaceException: Cannot acquire minimized window`.** **Symptom:**
   one logged warning when LC takes the foreground, and in the first attempt the guest process exited during
   the session (cause not established, window was being minimized/restored). **Fix:** launch the guest
   detached from the agent shell (`Start-Process powershell -WindowStyle Hidden -File run-guest.ps1` running
   `gradlew.bat runClient --console=plain`), keep LC focused for input, and treat the SurfaceException as
   non-fatal — frames continued at ~60 fps after it.
9. **Pitch sign confusion: `eulerAngles.x` wraps 0–360.** **Symptom:** looking up in LC shows the ground in
   MC. **Cause:** negating or misreading `eulerAngles.x`; Unity `eulerAngles.x = 347.07` is −12.93° (up) and
   maps directly to MC pitch −12.93. **Fix:** check with the gold-block oracle: place a block 5 m along the
   host forward vector (mapped `(x, y, −z)`) and confirm it is centred in the MC frame; the host log line
   prints raw euler, forward vector and the converted MC yaw/pitch for comparison.
10. **`place` puts the quad in the world once; it doesn't follow the camera.** Turning the LC camera leaves
    the quad where it was (viewed obliquely or off-screen). That is correct world behaviour — re-run `place`
    to reposition. (For a HUD-like panel, re-place every frame or use the overlay.)
11. **Guest first-run world setup via commands.** The mod runs `item replace entity @a hotbar.N ...` and
    gamerule commands on its integrated server after opening the world; until the world is open the
    WebSocket already listens, so the host may connect and send poses before the first frame export exists
    (the exporter creates the mapping on the first captured frame). Host `waitfor guest` = socket connected;
    `waitfor frames` = at least one frame read.
12. **Paused-on-focus-loss lines are not a freeze.** `mc/run/options.txt` has `pauseOnLostFocus:false` and
    rids gamerules stay off; log lines about saving/pausing can still appear when focus moves, but the
    exporter kept producing frames (frame age 0–40 ms) with LC focused in these runs. Check the reader's
    "new frame age" / publish counter rather than assuming.

## Assets
None. The slice shows Minecraft's own rendered frame; no generated art, audio or models.

## Cost and time
One extended session (~1 h after the recon/build session): BepInEx install and backup ~5 min, tracking down
the BepInEx preloader tick bug and the `DevBridge` disposed-stream flood ~20 min, landmark oracle + shader /
material probing + quad exposure calibration ~25 min, final rebuild/redeploy/verification + docs ~10 min.

## Open questions
- Pin the screen to a real in-world surface (ship monitor/TV) or drive LC movement/ground columns into the
  guest (`ground`/`clear` → `WorldBridge` barriers) so Minecraft's player can actually walk on LC terrain.
- Consume the guest depth layer for per-pixel occlusion, and compensate HDRP exposure per scene (or inject
  an after-post-process HDRP custom pass for exact colours plus depth testing).
- Verify roll sign, 1920×1080 frames, scenes other than the ship interior, and another GPU/Windows machine.
- Package the example (guest + host + contract + oracle script) and publish only after user review; the KB
  note and code live outside the public repo for now.
