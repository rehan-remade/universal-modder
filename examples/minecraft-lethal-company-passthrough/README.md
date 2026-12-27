# Lethal Craft — real Minecraft Java running inside Lethal Company (first slice)

**Minecraft Java 26.3** (Fabric, its own dev-client run directory) runs beside **Lethal Company**
(BepInEx 5 plugin, offline single-player). Lethal Company owns the camera and renders its own HDRP world;
its plugin sends the camera pose to Minecraft every frame and composites Minecraft's rendered frames back
into Lethal Company in two ways:

- **Overlay** (default) — the guest frame drawn over Lethal Company's picture as a centred IMGUI rectangle.
  Exact guest colours; ignores world geometry.
- **Quad** — the guest frame on an in-world mesh inside Lethal Company's HDRP pipeline, so ship geometry in
  front of it occludes the picture by the normal depth test.

This is a **passthrough** route (frame compositing + state exchange): two real games, one ordinary mod in
each, talking over a local WebSocket (`127.0.0.1:25690`) and a Win32 named shared-memory mapping
(`Local\LethalCraftFrame`). No game binaries, game assets or decompiled code are shipped or modified.

## Status (2026-12-26) — verified live

Host: Lethal Company on Steam (appid 1966720, buildid 22825947), Unity 2022.3.62f2 Mono, HDRP, Windows x64,
BepInEx 5.4.23.6 + LethalCraft plugin. Guest: Minecraft Java 26.3, Fabric Loader 0.19.5, Fabric API
0.162.0+26.3, Loom 1.18.4 dev client, JDK 25.

- [x] Minecraft opens the flat void world `lethalcraft`, listens on `127.0.0.1:25690`, exports 1280×720
  frames through the mapping.
- [x] Lethal Company connects as WebSocket client, opens the mapping, reads frames live (final run: 3,448
  reads, 1 torn slot discarded, 1 miss, 0 wrong magic; frames 0–40 ms old; 88,655 guest frames published).
- [x] Camera pose conversion Lethal Company → Minecraft checked with a landmark oracle at two poses
  (gold block placed 5 m along the converted forward vector shows up inside Minecraft's frame).
- [x] IMGUI overlay proof (true-colour Minecraft sky, sun, gold block, hand inside the ship).
- [x] In-world HDRP quad proof (`HDRP/Unlit`, depth-occluded by ship walls/lamp, visible at oblique angles).
  HDRP exposure over-brightens the unlit texture at white, so the quad's `_UnlitColor` is calibrated to
  grey **0.75** in the ship interior (see `docs/CONTRACT.md` §3).
- [ ] Not done yet: LC terrain imported as barriers (`ground`/`clear` messages not wired), movement input
  forwarded to the guest player, guest depth layer consumed, colour calibration outside the ship interior,
  guest sizes other than 1280×720.

Details, evidence and gotchas are in [`MODLOG.md`](MODLOG.md); the protocol and ownership rules are in
[`docs/CONTRACT.md`](docs/CONTRACT.md). The field note has the full story:
`knowledge/games/lethal-company/real-minecraft-java-inside-lethal-company-bepinex-5-on-hdrp-.md`.

`MODLOG.md` is the lab notebook from the original session. `tools-external/` mentioned there was local
git-ignored scratch (JDK 25, BepInEx staging, run logs, screenshots) and is not part of this folder.

## Layout

```
host/                 BepInEx 5 C# plugin (netstandard2.1) — the Lethal Company side
  src/LethalCraftPlugin.cs, HostRuntime.cs, HostLink.cs, HostBridge.cs, FrameReader.cs,
      Compositor.cs, DevBridge.cs
  LethalCraft.csproj
mc/                   Fabric mod (Java 25) — the Minecraft side
  src/main/java/dev/lethalcraft/          LethalCraft, WorldBridge
  src/client/java/dev/lethalcraft/client/ LethalCraftClient, HostLink, HostState, FrameExporter,
                                          SharedMemory, mixin/CameraMixin, mixin/GameRendererMixin
  src/client/resources/lethalcraft.client.mixins.json
  gradle.properties, build.gradle, settings.gradle
docs/CONTRACT.md      cross-process contract: parties, ownership, axes, transport, frame layout, compositor
tools/                landmark-oracle.ps1 (dev oracle helper)
MODLOG.md             lab notebook (recon, decisions, verification, gotchas)
```

## Build

Guest (needs JDK 25; point `org.gradle.java.home` or `JAVA_HOME` at it):

```
cd mc
gradlew.bat build          :: -> mc/build/libs/lethalcraft-0.1.0.jar (bundles Java-WebSocket)
gradlew.bat runClient      :: dev client: own run dir mc/run, window 1280x720
```

Host (needs a .NET SDK; references the Unity/BepInEx assemblies from the game install — nothing from the
game is copied into this repo):

```
cd host
dotnet build LethalCraft.csproj -c Release -p:BepInExCoreDir="<BepInEx>\core"
```

## Run (offline, single-player)

1. Install **BepInEx 5.4.23.6 x64** into the Lethal Company folder. On this Unity 2022.3 build BepInEx's
   default preloader entrypoint does not tick plugins; in `BepInEx\config\BepInEx.cfg` set:
   `[Chainloader] HideManagerGameObject = true` and `[Preloader.Entrypoint] Type = MonoBehaviour`,
   `Method = .cctor`, `Assembly = UnityEngine.CoreModule.dll`.
2. Copy `host/bin/Release/LethalCraft.dll` to `BepInEx\plugins\LethalCraft\`.
3. Start the Minecraft guest (`gradlew.bat runClient`); it auto-opens the `lethalcraft` world unless
   `-Dlethalcraft.noAutoWorld` is set, and listens on 25690.
4. Launch Lethal Company (`um win launch --steam 1966720` or Steam, offline/solo). The host retries the
   WebSocket every second, so launch order does not matter. With no `dev.enabled` file the plugin has no
   dev commands; the composite appears once frames are read.

Back up Lethal Company saves before playing modded (`um backup create`). Both games stay local; the guest
server refuses WebSocket handshakes carrying an `Origin` header.

## Dev bridge

If `dev.enabled` exists next to the plugin DLL, commands appended to `dev_commands.txt` run in order and
results, screenshots (`shot <name>` → `shots\`) go to `dev_log.txt`:

| command | effect |
|---|---|
| `overlay [center\|full\|x y w h]` | composite as IMGUI overlay (default `center`, 60 % of screen) |
| `quad`, `off` | composite on the in-world quad / hide the composite |
| `place [distance]` | put the quad `distance` m ahead of the player camera, facing it |
| `at x y z [nx ny nz]`, `size w h` | set quad pose/normal or size in metres |
| `matprops` | dump every shader property of the quad material with live value |
| `setc <prop> r g b [a]`, `setf <prop> v`, `qshader <name>` | change the quad material live |
| `clonemat <map\|tv\|auto> [raw]` | use a clone of a game material (`mapScreen.onScreenMat` / TV) |
| `shaders`, `mats` | list loaded shaders / game screen materials |
| `pin x y z yaw pitch fov`, `pin off` | pin the guest camera (bypasses the host pose) |
| `cmd <minecraft command>` | run a command on the guest's integrated server |
| `wait <s>`, `waitfor guest\|frames\|live\|ingame <s>`, `dump` | timing / state probes |

`tools\landmark-oracle.ps1` reads a live host pose, places a gold block at the converted forward point in
the guest world and screenshots the result.

## Credits and prior art

- Modelled on the universal-modder passthrough examples (`examples/minecraft-outerwilds-passthrough`,
  `examples/minecraft-gta5-passthrough`) and their field notes.
- Host loader: [BepInEx 5](https://github.com/BepInEx/BepInEx) 5.4.23.6 (LGPL-2.1).
- Guest loader: [Fabric](https://fabricmc.net/) Loader + Loom, Fabric API; [Java-WebSocket](https://github.com/TooTallNate/Java-WebSocket) 1.6.0 (MIT, bundled inside the guest mod jar).
- Minecraft is © Mojang/Microsoft; Lethal Company is © Zeekerss. No game files are included.
