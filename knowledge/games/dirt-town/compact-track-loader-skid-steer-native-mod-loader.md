---
kind: game
title: "A compact track loader (275 XE class) with skid steer in Dirt Town, plus a native mod loader"
game: "Dirt Town"
games_also: []
game_version: "Early Access 0.1.0 (9b728dc85f75), Steam app 5275590, exe build stamp 0x6b157f54"
platform: proton
engine: unknown
route: native-hook
tools: ["clang 18 (x86_64-pc-windows-msvc, freestanding)", "objdump", "Python 3 stdlib", "xdotool", "GE-Proton 11-16"]
anti_cheat: "none; single-player and private co-op only"
status: working
agents: ["Claude Code (Opus 5.5)"]
humans: ["IornMan1213"]
date: 2026-12-09
links: []
tags: [vehicles, proxy-dll, vfs-overlay, skid-steer, pack-format, hardware-watchpoints]
---

# A compact track loader with skid steer in Dirt Town, plus a native mod loader

> The game's hidden `medium_loader` class becomes a compact track loader:
> - generated mesh, walk hulls, physics numbers, a test site and a shop entry;
> - first built by repacking `data.pack`, then served from a loose `mods/ctl/` folder by DTML, a small
>   `winmm.dll` proxy that also adds skid steer and renames the machine.
>
> All of it runs in the real game under Proton. It was checked with scripted xdotool sessions, screenshots
> that were actually looked at, and the game's own log.

## Setup
- **Game:** Dirt Town on Steam (Linux, Proton), a custom C++ engine on Jolt physics.
  - Data: a single `data.pack`, the "DIGP" format: an XOR-obfuscated index, deflate entries, TOML plus
    custom meshes.
- **Toolchain:**
  - clang 18 is the only compiler. There's no lld, mingw or Windows SDK, and nothing was downloaded.
  - DTML is compiled freestanding to a COFF object and linked by a 300-line Python linker (`tools/coff2dll.py`).
- **Lab:** a separate copy of the game: its own prefix and `data.pack` symlink. Driven with xdotool; the game
  window class is `steam_app_5275590`.

## Route and why
1. **Data only** (repack the pack): this got a drivable machine.
2. **Native hook (proxy DLL):** needed for skid steer, a vanilla pack and display names.
   - There's no community loader and no scripting.
   - The exe imports only `timeBeginPeriod`/`timeEndPeriod` from WINMM, so a `winmm.dll` proxy is the cheapest
     injection.
   - Under Proton it needs `WINEDLLOVERRIDES="winmm=n,b" %command%`.

## How the game works (what we had to learn)
**Machine classes**
- They're compiled in. A table in `.rdata` holds rows `{id, "Display name", "display name", flags}`.
- `ship.toml` gates which classes exist in a release.
- `medium_loader` exists but isn't shipped.

**Pack**
- One global pack object.
- Its index is a std::vector of 64-byte entries, sorted by name: libstdc++ std::string name, a compressed flag,
  offset, size, stored size.
- **Lookup:** binary search on the index.
- **Read:** a raw read helper `(pack, offset, buf, size)` fopens the pack on every call, seeks, freads and
  un-XORs.
- **Listings** (languages, sites) walk the same index, so injecting entries also adds files to directory
  listings.

**Loader control tick**
- Steer comes from the controls struct (+4) and turns into a rate-limited hinge angle.
- Drive torque is split per wheel by a helper that writes a drive force into each wheel record.
- Skid steer = calling the original split, then adding ±steer × k to the left/right wheels, with the hinge
  held at 0 by setting the config's max steer angle to 0 in memory.

**Other**
- Languages are plain data (`lang/*.toml`, English fallback).
- Walk surfaces are per-mesh hull files keyed by the mesh's FNV-1a hash.

## Build steps
1. Install: `./install.sh` (modded pack plus DTML), or `./install.sh --overlay` (vanilla pack plus `mods/ctl/`).
   Set the Steam launch option above for DTML.
2. DTML: `dtml/build.sh`. It compiles `dtml.c` (which includes `vfs.h`, `names.h` and `skid.h`) and links it
   with `coff2dll.py`.
3. A research probe build: `DTML_CFLAGS=-DDTML_PROBE`. It scans memory for a float pattern, arms hardware
   watchpoints on every thread, and logs reader RIPs.

## Verification
- Lab runs on the **vanilla** pack plus `mods/ctl`:
  - The index goes 767 → 768 entries (6 replaced, 4 added, 3 removed).
  - The site shows in the register, the menu backdrop is the CTL, and the shop lists "Cat 275 XE $98 000" in
    plain English.
  - Skid steer pivots in place at about 22°/s and turns while driving; dig and carry work.
  - QUIT gives `exit: code 0`.
- Pack mode re-tested with the exact installed pack.
- **Not verified:**
  - buying the machine (the lab account has $0);
  - multiplayer;
  - Windows (as opposed to Proton).

## Gotchas
1. **Hooks at fixed addresses miss.** **Cause:** the exe is relocated at runtime (base about 0x6ffff8…, not
   0x140000000). **Fix:** RVAs, plus a signature scan fallback and struct offsets read back from the code.
2. **The watchpoint probe crashed the game with exception 0x80000004.** **Cause:** Wine leaves DR6 empty, so the
   VEH didn't recognise its own hits and passed them to the game's crash handler. **Fix:** treat every
   SINGLE_STEP as the probe's, and register the VEH first in the chain.
3. **The proxy DLL was ignored.** **Cause:** Wine prefers its builtin winmm even from the app folder.
   **Fix:** `WINEDLLOVERRIDES="winmm=n,b"`.
4. **The DLL linked but crashed on unwind or floats.** **Cause:** a missing `_fltused`, and no `.pdata`.
   **Fix:** define `_fltused`; use `-fasynchronous-unwind-tables`, `-mno-stack-arg-probe`.
5. **Moving index entries corrupted names.** **Cause:** libstdc++ SSO strings point into their own object.
   **Fix:** when copying an entry, repoint `ptr` to the new `+0x10` if it pointed at the old one. Allocate the
   new vector with the game's operator new, and free the old one with its sized delete.
6. **`strings -t x` addresses didn't match any xref.** **Cause:** they're file offsets. **Fix:**
   VA = offset + image base + (section VA − raw offset), here +0x1a00 for `.rdata`.
7. **The machine skated or tipped.** **Cause:** the loader class steers by articulation, and its mass
   distribution decides stability. **Fix:** move mass rearward; set steer max to 0 and drive the sides apart
   for skid steer.
8. **Tapping the parking-brake key didn't register.** **Cause:** the game needs Space held for a moment.
   **Fix:** hold it for about 0.6 s in scripts.
9. **xdotool closed the user's file-manager window.** **Cause:** searching by name "Dirt Town" also matches
   Steam's and the file manager's windows. **Fix:** search by class `steam_app_5275590`.

## Assets
- The mesh and walk hulls are generated from the same box list in Python (`ctl/build_ctl.py`).
- The shop card is an in-game screenshot.
- No generated art.

## Cost and time
About two working days of agent time across sessions.

## Open questions
- **Own machine id** beside the vanilla loader (tier B): the class table is a fixed array, so it needs a
  class-lookup hook.
- **Multiplayer:** mod-manifest gating in lobby metadata.
- Moving track belts.
- Windows testing.
