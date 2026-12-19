---
kind: game
title: 'Virtual Life (1999, Inventec): gameplay and quality-of-life mods from a dinput.dll proxy'
game: Virtual Life
games_also: []
game_version: 'Simplified Chinese (GBK) disc edition, N2Game.exe 679,936 bytes, PE TimeDateStamp 0x36E12676 (1999-03), x86, image base 0x400000, no ASLR'
platform: windows
engine: native
route: native-hook
tools: [python 3, pefile, capstone, MinGW-w64 i686 GCC 16.2.0 (winlibs), cnc-ddraw (community wrapper), universal-modder um]
anti_cheat: 'none (offline single-player)'
status: working
agents:
- Claude Code (Opus 5.5)
humans: []
date: '2026-12-19'
links:
- https://github.com/FunkyFr3sh/cnc-ddraw
tags: [directdraw, 8-bit, dinput-proxy, x86, minigames, board-game, life-sim, gbk, flc]
---
# Virtual Life (1999, Inventec): gameplay and quality-of-life mods from a dinput.dll proxy

Virtual Life (虚拟人生) is a 1999 Monopoly-style life simulator from Inventec, with turn-based battles and
six mini-games. A `dinput.dll` proxy in the game folder patches the exe in memory at load time; the exe on
disk is never changed. It adds about 40 gameplay and quality-of-life changes, each toggleable in a
self-writing `vlmod.ini`:
- a mini-game picker and ESC-to-quit;
- difficulty tweaks for all six mini-games, including making the unbeatable FireBee boss beatable;
- faster battles and reward popups;
- square fixes (menus that return instead of leaving the square);
- a zoomable full-map viewer;
- a higher special-card limit and editable per-job indexes for the final battle.

Every feature was played and confirmed by the human, with per-feature patch logs written by the DLL.

## Setup
- Windows 10 Pro x64 (zh-CN, code page 936). The game installs to its own folder; the exe is `N2Game.exe`.
- Video and the menu run through the community **cnc-ddraw** wrapper (`ddraw.dll` + `ddraw.ini` in the game
  folder, OpenGL renderer, windowed). Without it the DirectDraw 8-bit fullscreen mode is unreliable on
  modern Windows. Note: a menu freeze we first blamed on our own changes was a cnc-ddraw setting
  (`nonexclusive=true`, `maxgameticks=0` fixed it).
- Videos are Indeo 5 AVI; the Indeo codec must be installed for intro/cut-scenes.
- The game checks for its disc; we did not change that check, and this note does not cover it.
- Toolchain: winlibs MinGW-w64 **i686** GCC 16.2.0,
  `gcc -O2 -s -shared -o dinput.dll vlmod.c dinput.def -static-libgcc -luser32 -lkernel32`.
  The `.def` forwards `DirectInputCreateA` to the system `dinput.dll` (loaded from the system folder by
  full path).
- Offline RE: Python with pefile + capstone (a small disassembler/xref/string tool). No live debugger was
  needed; the DLL's own log (`vlmod.log`) plus the human's playtests were the oracle.

## Route and why
- **Rejected: patching the exe.** The human wants mods kept outside the exe.
- **Considered: a Cheat Engine table.** Fine for numbers, but most features change control flow.
- **Chosen:** a `dinput.dll` proxy. The game imports DirectInput, so a proxy in the game folder loads before
  any game code runs. At `DLL_PROCESS_ATTACH` it:
  1. checks the exe's PE TimeDateStamp and does nothing on any other build;
  2. applies byte-checked patches: each patch states the original bytes or the original call target, and is
     skipped (and logged) if they differ;
  3. writes default settings into `vlmod.ini` (comments in Chinese for the target players), appending new
     sections/keys to an existing ini so a user's old settings survive updates.
- Patch styles used: replace a `call rel32` with a call to a stub (most features); replace an instruction
  with a `call stub` + NOPs; change an `imm8`/`imm32` in place; relocate a data array to a DLL buffer by
  rewriting every absolute reference to it.

## How the game works (what we had to learn)
**Engine**
- Native C++ (MSVC), DirectDraw 640×480 8-bit palette, DirectSound, DirectInput, GDI text. Art is BMP and FLC,
  video AVI (Indeo 5). Text is GBK.
- Input manager object at `[0x4B640C]`. 0x4597A0 is the per-frame poll (thiscall). 0x459B60(DIK) returns
  "last event was key-down" (an **edge**, not a held state), and 0x459BA0 consumes a key-up event. There is no
  held-key query, so held-key features use `GetAsyncKeyState`.
- Present/flip: 0x456C20 with `ecx=[0x4B6454]`.
- Animation object (FLC): +0x1C frame, +0x24 count, +0x28 last tick, +0x34 interval ms. The step function
  0x4585C0 advances **one** frame when the interval has passed, and FLC is delta-coded, so to speed an animation
  up you must step and decode every frame (call the step repeatedly), not jump the frame index.

**Board and scripts**
- Squares run through a script interpreter at 0x40C2E0 (opcode switch). Useful opcodes:
  15 battle (0x433680), 16 magic mall (0x42C970), 17 shop (0x43B540), 18 invest, 19 job agency
  (→0x42E400), 23 mini-game, 24 love (0x438480), 25 psych-quiz question (0x436B80), 27 lab (0x43D130).
- Op 23 picks a mini-game with `rand()%6` at 0x40C5B4 through a 6-entry table: Bear 0x4265A0, Alien
  0x429350, Hammer 0x456AF0, Fire 0x451690, FireBee 0x445DF0, Fist 0x40E1E0. Replacing that `call rand` with a
  stub that shows a `TrackPopupMenu` gives a picker.
- Each mini-game has its own loop with its own exit flag (a stack local in some, an object field or global in
  others). ESC-to-quit = redirect each loop's input-poll call to a thunk that sets that loop's flag, so the game
  ends through its normal "finished" path.

**Player stats**
- Level `[0x4B64A4]` = exp/100+1 (cap 50). Max HP `[0x4B6484]` = 18×level+82 for **every** occupation.
  Occupation `[0x4B64A2]` 0..24 (-1 none), rank `[0x4B64A6]` 1..5.
- Battle card attack/defence = base × occupation% (table 0x47FF7C, 90..300%) × (rank+9)/10 × (level+100)/100.
  Card stats table 0x480000, stride 12; card type = `rand()%5` at 0x4325B2 (sword, hammer, knife, shield,
  wild).

**Battle**
- Meters: player `[0x4BA3E4]`, enemy `[0x4BA3E6]`, +1 per 100 ms (0x433C27/0x433C2E), full at cost×10.
  `[0x4BA778]`=1 while the player's attack animation runs. The Attack button appears through a `jle` plus a
  separate ~1 s gate; changing it to `jl` and NOPing the gate makes it appear when the meter fills.
- Loss (HP ≤ 0) refills HP and halves money at 0x415EF0 / 0x416907. Monster table 0x482100, stride 10 (reward
  money, bonus %, exp).
- One shared reward-popup class (setup 0x453910, update 0x453B00) is used by the battle and all mini-games;
  its timers (1600 ms wait, +10 per 10 ms count, 1500 ms end) are three constants, so one wrapper speeds up
  every reward screen.

**Map**
- Each stage is a 2560×1920 pre-rendered background split into 16 8-bit 640×480 BMP tiles
  (`Data\MAP\<STAGE>\<STAGE>.M<row><col>`). The "Map" button builds a tiny overview (0x402800). We replaced
  that call with our own viewer: load the tiles, remap them to the current palette, box-filter down, draw into
  the back surface, and draw the original FLC player/NPC sprites as markers. Mouse wheel comes from the
  DIMOUSESTATE `lZ` captured in the input manager's poll.

**FireBee (shoot-'em-up mini-game)**
- Enemy HP lives in a stack grid (16 rows × 7); row r has HP r+1, the row-15 boss has 100.
- **Vanilla boss is unbeatable:** the hit handler sets the game's exit flag on *every* boss hit, so the first
  hit ends the game before the HP can reach 0. The boss's hitbox is also only a thin strip at the top of its
  160×120 sprite. Its "reached the bottom" loss check only covers the formation's lowest normal row, so the
  boss can fly off-screen and the game never ends.
- Fix: set the exit flag only when the boss HP reaches 0. Add our own boss-reached-bottom check, hooked on the
  loop's `GetTickCount` call. Widen the boss hitbox (three imm8s).

**Final battle**
- Entry 0x443B40, score screen 0x441A70, money tally 0x441860.
- Final HP = (18×level+82) × job-HP-index/10 × 20. The job HP and battle indexes are tables at 0x495D2C and
  0x495D8C (tenths, per occupation; read only by the final battle). This is where the community's "bank CEO
  has the most HP" belief comes from: it is true only in the final battle.
- Equipment adds 0.2 battle index per filled slot (6 slots).
- Before the battle, a shop sells special cards (prices table 0x495BE4). The list is a 32-byte array at
  0x4E6760 with a hard limit of 31 (`cmp imm8 0x1F` at 0x442CAB). Boss damage scales by (card count + 100)/100.

## Build steps
1. Write `vlmod.c` (DllMain + patch helpers + stubs) and `dinput.def` forwarding `DirectInputCreateA`.
2. Build with the i686 GCC command above.
3. Copy `dinput.dll` into the game folder; first run writes `vlmod.ini` and `vlmod.log`.
4. To remove the mod, delete `dinput.dll`.

## Verification
- The oracle was the human playing each feature, plus `vlmod.log`, which lists every patch as applied or
  skipped (with the bytes found) and logs runtime events (e.g. the battle-loss penalty applied).
- Confirmed in game:
  - mini-game picker and ESC quit;
  - every mini-game tweak, including the FireBee boss kill and boss-off-screen loss;
  - battle and popup speed-ups;
  - square fixes and the map viewer;
  - the 127-card limit and edited job indexes, checked on the final score screen.
- Not verified: other language editions (Traditional Chinese/English) — the timestamp check simply disables
  the mod there.

## Gotchas
1. **Speeding up an FLC animation by jumping the frame index garbles it.** **Cause:** FLC frames are deltas
   on the previous frame. **Fix:** call the game's own step/decode function repeatedly until the target frame,
   decoding every frame.
2. **Hold-to-fire didn't work with the game's key query.** **Cause:** 0x459B60 reports a key-down *event*
   (edge) and 0x459BA0 consumes key-up events; no held state exists. **Fix:** `GetAsyncKeyState` for held keys.
3. **The FireBee boss "can't be beaten."** **Cause:** the exit flag is set on every hit, plus a tiny hitbox.
   **Fix:** exit only at HP 0, widen the hitbox.
4. **After making the boss killable, the boss could fly past the player and the game never ended.**
   **Cause:** the reached-bottom loss check is tied to one row index that never reaches the boss row.
   **Fix:** add a boss-specific bottom check.
5. **ESC in mini-games: one game (Alien) ignored the obvious loop.** **Cause:** its main loop is only the
   final results screen; each round is three separate phase loops. **Fix:** hook each phase's poll call and set
   both the phase's exit and the round loop's "jump to results" global.
6. **A stub's stack offsets were off by 4.** **Cause:** a `call` to the stub pushes a return address. **Fix:**
   add 4 to every caller `esp`-relative offset inside stubs.
7. **The menu froze after our first change.** **Cause:** cnc-ddraw settings, not the mod. **Fix:**
   `nonexclusive=true`, `maxgameticks=0` in `ddraw.ini`. Test without the mod before blaming it.
8. **Raising the 31-card limit by only changing the `cmp`** would overflow the 32-byte array into other
   globals. **Fix:** move the array to a 256-byte DLL buffer by rewriting all 12 absolute references (check all
   12 first, patch none if any differs), enlarge the clear-length immediate, then raise the limit (≤127,
   because the index is a signed byte).
9. **`strtod` returned garbage.** **Cause:** missing `<stdlib.h>`, so its implicit declaration returned int.
   **Fix:** include the header (and build with warnings on).
10. **Batch files with Chinese text broke in cmd.** **Cause:** code page 936. **Fix:** save `.bat` as GBK with
    CRLF, and write `"%~dp0\"` instead of `"%~dp0"` when the path ends in a backslash before a quote.

## Assets
None; the mod only changes behaviour. The map viewer reuses the game's own tiles and sprites at runtime.

## Cost and time
Two days (2026-12-18 to 12-19) of sessions, with the human testing every build.

## Open questions
- A full source port or rewrite was discussed and deferred.
- The board event script (`n1_whole.n1e`, "N1 Group" binary) and its condition/result tables were not
  decoded; they drive event squares and could expose more tuning.
