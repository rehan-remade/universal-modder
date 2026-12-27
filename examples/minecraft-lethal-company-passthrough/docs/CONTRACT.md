# CONTRACT — Minecraft 26.3 inside Lethal Company (passthrough bridge)

Route: **Pattern 2, passthrough (frame compositing + state exchange)**, per
`skills/mashup-mods/SKILL.md` and `knowledge/techniques/choosing-a-mashup-route.md`.
Every fact here that crosses a process boundary is stated once, in one place; code on both sides
must match this file, and a change here is a protocol version bump.

## Parties

| Role | Process | Build | Runs as |
|---|---|---|---|
| **Host** | Lethal Company + BepInEx 5.4.23.6 (HarmonyX) plugin `dev.lethalcraft` | Steam appid 1966720, buildid 22825947, `Lethal Company.exe` | Unity 2022.3.62f2 Mono, Windows x64, HDRP, single-player |
| **Guest** | Minecraft Java 26.3 + Fabric Loader 0.19.5 + Fabric API 0.162.0+26.3, mod `lethalcraft` | Gradle 9.7.1 / Fabric Loom 1.18.4 dev client (`gradlew runClient`), own run dir `mc/run` | Windows x64, JDK 25 (Temurin 25.0.5.1+2), offline |

Neither process is modified at the binary level. Both sides are ordinary mods: a BepInEx C# plugin
(host) and a Fabric mod (guest).

## Ownership

- **Lethal Company owns:** the camera, the player's body, movement, physics, monsters, the level,
  and all rendering of the composited frame.
- **Minecraft owns:** its own world simulation — blocks, inventory, crafting, damage, and the
  rendering of its own world layer.
- **Who drives movement:** *Lethal Company.* The host sends its camera pose every rendered frame;
  Minecraft renders its world from that pose. The guest player is left alone (the camera detaches
  from it); the host does not send movement input for this slice.
- **Control hand-back:** when the guest is detached (no host `cam` message for `TIMEOUT` = 2 s),
  Minecraft returns to normal first-person play on its own camera, and the host stops compositing
  and shows only its own frame. No half state.

## Units and axes

- **Scale: 1 Lethal Company unit (1 m) = 1 Minecraft block.**
- **Axes:** Unity (Lethal Company) is left-handed, Y-up, `+Z` forward, yaw clockwise seen from
  above. Minecraft is Y-up, yaw `0` faces `+Z`, positive yaw clockwise seen from above. Unity's
  `+Z` is mapped onto Minecraft's `-Z` (a Z mirror), so the working conversion is:

  | | Lethal Company (Unity) | Minecraft |
  |---|---|---|
  | position | `(x, y, z)` | `(x, y, -z)` |
  | yaw | Unity euler `y` (0..360) | `(y + 180) mod 360` |
  | pitch | Unity euler `x` (+ looks down) | same sign, `-180..180` (MC clamps to ±90) |
  | roll | Unity euler `z` | negated `-180..180` (sign unverified) |

  **Status: verified against the running games (2026-12-26)** with the landmark oracle through the live host:
  a gold block set in the guest world at `LC.pos + LC.forward × 5 m`, mapped through the table above, lands in
  the Minecraft frame the host composites — checked at two poses:
  - raw LC pos `(5.729, 2.650, −13.351)`, euler `(63.52°, 37.64°, 0.41°)`, forward `(0.272, −0.895, 0.353)`
    → target LC `(7.09, −1.82, −11.59)` → `setblock 7 -2 11 minecraft:gold_block`;
  - after `um win drive rel 420 0` + `rel 0 −160` turned the host camera: raw LC pos `(4.530, 2.643, −14.226)`,
    euler `(347.07°, 298.04°, 0.19°)`, forward `(−0.860, 0.224, 0.458)`
    → target LC `(0.23, 3.76, −11.94)` → `setblock 0 3 11 minecraft:gold_block`.

  Roll is not exercised: the LC player camera's euler z stayed within ±0.4° in every pose seen, so the negated
  sign could not be told apart from the positive one.
- **Depth:** the guest declares its own convention per frame in the slot `flags` field
  (`1` = depth in `[0,1]`, `2` = rows bottom-up, `4` = reversed Z). The host reads the colour layer
  only on this slice; the depth layer is exported and read but not yet consumed.
- **Time:** all timestamps are monotonic nanosecond counters (`System.nanoTime()` in the JVM,
  `System.nanoTime()`-equivalent in the host via its own counter). They are **per-side counters
  only** and never compared across processes. Frame identity is by `frame` number; staleness is
  measured by the reader's own clock between successful reads.

## Transport

Two channels, both local-only (`127.0.0.1` / session-local kernel namespace). Nothing leaves the
machine.

### 1. State/control — WebSocket on `127.0.0.1:25690`

JSON, one object per message, UTF-8. The **guest runs the server** (Java-WebSocket 1.6.0, bundled
in the Fabric mod jar), the **host connects as a client** (hand-rolled RFC 6455 client in
`host/src/HostLink.cs`, retries every 1 s while the guest is absent). The server refuses any
handshake carrying an `Origin` header, which keeps web pages off the link.

Host → Guest:

| `t` | Payload | Meaning |
|---|---|---|
| `cam` | `f` host frame, `p` `[x,y,z]`, `r` `[yaw,pitch,roll]`, `fov`, `fp` bool, `pl` `[x,y,z]`, `h` body yaw | host camera pose, already converted into Minecraft coordinates |
| `ground` | `c` `[x,z,yBottom,yTop, ...]` | solid columns → barrier blocks in the guest world (not wired yet) |
| `clear` | — | drop the guest's barrier set (not wired yet) |
| `cmd` | `c` string | run a Minecraft server command (dev/automation) |
| `pin` | `p` `[x,y,z,yaw,pitch,fov]` or absent | fixed guest pose for tests; absent clears (dev aid) |

Guest → Host:

| `t` | Payload | Meaning |
|---|---|---|
| `hello` | `v` 1, `shm` mapping name, `pid` | sent on connect: the mapping to open and the guest's PID |

**Late/absent handling:** if no `cam` arrives for 2 s, Minecraft reverts to its own camera. If the
socket drops, the host hides the composite. A reconnect starts a fresh handshake (host reopens the
mapping by name); no state is assumed across it.

### 2. Frames — Win32 named, pagefile-backed mapping

Object name: **`Local\LethalCraftFrame`**. The guest creates it with Java FFM
`CreateFileMappingW(INVALID_HANDLE_VALUE, NULL, PAGE_READWRITE, hi, lo, L"Local\\LethalCraftFrame")`
+ `MapViewOfFile`; the host opens it with `OpenFileMappingW(FILE_MAP_READ, ...)` + `MapViewOfFile`
via kernel32 P/Invoke (`host/src/FrameReader.cs`; Lethal Company's Mono runtime does not ship
`System.IO.MemoryMappedFiles.dll`). No file is written to disk; the pages live in the pagefile and
vanish when both sides close.

Layout is the GTA V example's `BCFF`, renamed **`LCFF`** for this project so the two never collide:

```
header 4096 bytes, little-endian
  0  u32 magic "LCFF" (0x4646434C)   4  u32 version (1)      8  u32 header bytes 4096   12 u32 slot count 3
  16 u64 slot stride (24,883,200)    24 u32 max width 1920   28 u32 max height 1080
  32 u64 publish counter             40 i32 latest slot (-1) 44 i32 guest pid
  256 + 128*i: slot i (i = 0..2)
    +0  u64 seq (odd while being written)
    +8  u64 guest frame      +16 u64 host frame
    +24 u32 width            +28 u32 height
    +32 f32 near             +36 f32 far            +40 f32 vertical fov (deg)
    +44 u32 flags: 1 = depth in [0,1], 2 = rows bottom-up, 4 = reversed Z
    +48 f64 cam x  +56 y  +64 z  +72 f32 yaw  +76 pitch  +80 roll  +84 i32 first person
    +88 u64 capture nanos    +96 u64 publish nanos
slot i pixels at 4096 + i*stride; each layer is width*height*4 bytes:
  world colour RGBA8 | world depth f32 | overlay RGBA8
```

- `stride = 1920*1080*4*3 = 24,883,200` bytes; mapping size `4096 + 3*stride = 74,653,696` bytes
  (~71.2 MiB).
- **Byte order:** little-endian (x86-64 both sides).
- **Torn frames:** the guest writes into one of three slots, bumps the slot's `seq` to odd, fills
  layers and the descriptor, bumps `seq` to even, then stores `latest slot` and increments the
  header `publish counter`. The reader takes `seq`, reads, re-reads `seq`; a changed or odd `seq`
  discards the slot.
- **Size cap:** the guest never exports above 1920×1080 (the dev client runs at 1280×720). The
  compositor scales to a texture of the frame's own size.
- **Staleness:** the host treats the composite as stale when it has not read a *new* frame
  (`seq` changed) for 1 s, and hides it. It never shows an old picture.

### 3. Compositing in the host (`host/src/Compositor.cs`)

The newest slot's colour layer is read into a `Texture2D` of the guest frame's size (RGBA32, sRGB) and drawn
in one of two ways (`Compositor.DisplayMode`, dev-selectable):

- **`Overlay` (default):** IMGUI `OnGUI` → `GUI.DrawTexture` of the texture, centred at 60 % of the host's
  screen (`1152×648` at `1920×1080`, or a fixed rect). Drawn after post-processing, so colours are the guest's
  own; it ignores world geometry and host HUD.
- **`Quad`:** a `3.2 × 1.8 m` mesh in the world carrying the frame texture on `HDRP/Unlit`
  (`_UnlitColorMap` = the frame texture, `_CullMode = 0` so both faces draw, `_UnlitColor` grey 0.75).
  Rendered by Lethal Company's HDRP pipeline at queue 2000: ship geometry in front of it occludes the picture
  by the normal depth test, it can be seen at oblique angles, and it is fogged/tonemapped by the host.
  **Exposure calibration:** HDRP's exposure + tonemapping in the lit ship interior over-brightens an unlit
  texture fed at white — raw overlay sky `(184,211,255)` came out as `(240,244,252)` on the quad. `_UnlitColor`
  grey **0.75** brings it back to `(182,206,242)` in the same pose (`shots/cal-*.png`). The factor is calibrated
  in the ship interior; a different scene exposure (moon, exterior) will need a different value.
  `clonemat map|tv|auto [raw]` swaps the quad material for a clone of the game's own `mapScreen.onScreenMat`
  (HDRP/Unlit) or `TVScript.tvMesh.sharedMaterial`; `raw` keeps the source's colour/cull values (it rendered
  identically to the fresh `HDRP/Unlit` quad here).
- **Placement:** dev commands `place [distance]` (in front of the current player camera), `at x y z [nx ny nz]`,
  `size w h`; the quad is a normal world object once placed (it does not follow the camera).
- **Material introspection / live experiments:** `matprops` dumps every shader property of the quad material
  with its live value; `setc <prop> r g b [a]`, `setf <prop> v`, `qshader <name>` change it in place.
- **Other dev commands** (`BepInEx\plugins\LethalCraft\dev_commands.txt` → `dev_log.txt`, only when `dev.enabled`
  exists next to the DLL): `overlay [center|full|x y w h]`, `off`, `dump`, `shaders`, `mats`, `pin x y z yaw pitch fov`
  / `pin off` (guest-side fixed camera), `cmd <minecraft command>`, `wait <s>`, `waitfor guest|frames|live|ingame <timeout>`,
  `shot <name>` (to `shots\`).

**Probe result (2026-12-26):** a JDK 25 FFM writer created `Local\LethalCraftFrame` (74,653,696
bytes, same header values as above) and a .NET `OpenFileMappingW` + `MapViewOfFile` reader saw the
same mapping, the header, and the live `publish counter` ticking 2 → 3 → 4 → 5. Interop confirmed
before wiring either game.

## Lifecycle

1. **Host starts** (BepInEx loads `LethalCraft.dll` at process start; `HostRuntime` is
   `DontDestroyOnLoad`). Host opens the WebSocket client; retries every second while the guest is
   absent.
2. **Guest starts** (Fabric mod in the Loom dev client, own run dir). Guest creates the mapping on
   the first captured frame, listens on 25690, and opens the flat void world `lethalcraft` once
   the client has started.
3. **Attach.** Host receives `hello`, opens the mapping by name, and starts sending `cam` every
   rendered frame (`Application.onBeforeRender`, the player camera resolved each frame). Composite
   appears once the first valid frame is read.
4. **Detach.** Either side closing → host stops compositing (and the guest times out to its own
   camera after 2 s). No residue.
5. **Scene change in the host** (menu ↔ ship ↔ moon): the runtime object survives; the camera is
   re-resolved each frame by `HostBridge.PlayerCamera()`; no player camera (menu) → no poses.
6. **Crash.** Guest dies → socket closes and the frame goes stale → composite off. Host dies → guest
   times out and returns to its own camera; the mapping is destroyed when the guest closes.

## Guardrails (hard rules for this project)

- Lethal Company: **single-player, offline only** — no public lobbies, no online clients, no
  anti-cheat/Steam services touched.
- Minecraft: **local integrated server only** (void world `lethalcraft` in the dev client's own
  `mc/run` folder); the user's `.minecraft` profile is not modified.
- Never copy Minecraft, Lethal Company or BepInEx game files or decompiles into this repo.
  Decompiles stay outside (`%TEMP%\opencode\lc-decomp`); third-party binaries stay in
  `tools-external/` (git-ignored).
- Kill by exact PID (`um win kill <pid>`). Back up Lethal Company saves (`um backup create`)
  before modded launches.

## Verification status

- [x] Win32 mapping interop probe (Java FFM create → C# kernel32 open): **PASS**, 2026-12-26.
- [x] Guest mod compiles (`gradlew build`, Loom 1.18.4, MC 26.3, JDK 25): **PASS**.
- [x] Host plugin compiles (`dotnet build`, netstandard2.1, BepInEx 5.4.23.6 refs): **PASS**.
- [x] Guest dev client launches, opens `lethalcraft`, connects the WebSocket and publishes frames: **PASS**
      (16:49:38 `host link listening on 127.0.0.1:25690`; 16:52:23 `frame export: Win32 mapping
      Local\LethalCraftFrame (71 MB, max 1920x1080)`; guest PID 14112 stayed up from 16:49:30 through the
      final run at 17:07+, 88 655 published frames; host reader: 3 448 reads, 1 torn (discarded), 1 miss, 0
      wrongMagic, 1280×720 frames 0–40 ms old).
- [x] Pose conversion yaw/pitch/position against the running host (landmark oracle): **PASS** at two poses
      (see Units and axes); roll untested.
- [x] Host composite visible: IMGUI overlay **PASS** (accurate colours, `shots/final-overlay.png`), and
      depth-tested in-world quad **PASS** (`HDRP/Unlit`, occluded by ship geometry, calibrated `_UnlitColor`
      0.75; `shots/final-quad.png`, `shots/oracle-turn.png`). Note: quad colours pass through HDRP
      exposure/tonemapping; the overlay is the accurate-colour reference.
- [ ] Guest world content: the `lethalcraft` world is an empty flat void; the only blocks visible are the two
      gold blocks placed by the landmark oracle. `ground`/`clear` barrier wiring (`WorldBridge`) is not connected.
- [ ] Guest depth layer consumed by the host (exported and readable, not yet used).
- [ ] HDRP quad colour calibration outside the ship interior; anything other than 1280×720 guest frames.
