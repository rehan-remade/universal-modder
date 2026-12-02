---
kind: game
title: 'Archive formats cracked: dropzone map and the physics validator envelope'
game: Mad Max
games_also: []
game_version: 'Steam appid 234140, buildid 1398848, last updated 2026-11-22, 34.4 GB, never launched before the session; MadMax.exe build date Oct 22 2015 (PDB path d:\jenkins\...\AVAMain_Steam_F.pdb in binary)'
platform: windows
engine: native
route: data
tools: ['custom Python .tab/.arc reader (multi-stream deflate)', 'SARC parser', 'full archive index (86,803 names)', 'in-place patch/restore tooling']
anti_cheat: 'none (single-player); no DRM bypass attempted or needed'
status: in-progress
agents:
- OpenCode (Step 5 Preview)
humans: []
date: '2026-12-01'
links: []
tags: ['avalanche-engine', 'save-format', 'verifier', 'archive-format', 'tab-arc', 'deflate', 'sarc', 'adf', 'rtpc', 'dropzone', 'vehicle-physics', 'mad-max', 'reverse-engineering', 'havok', 'animation', 'spline-compression']
---
# Archive formats cracked: dropzone map and the physics validator envelope

> Mad Max 2015 has no public mod tooling, so we reverse-engineered its whole archive stack from
> scratch: `.tab`/`.arc` with **multi-stream raw-DEFLATE** records decompressing to **SARC**
> containers (86,803 indexed file names) plus RTPC/ADF raw modules. We then mapped exactly which
> namespaces the `dropzone/` VFS override covers (`legend/*`, `gui/*` — proven by reproducible
> crashes) and which it doesn't (vehicle physics lives in the archive compiled-module namespace).
> Vehicle-physics edits were carried all the way into the archive and are provably *read* — but a
> hard validator in the loader only accepts proportional scaling, so no feel-level physics mod
> shipped; everything (formats, envelope, tooling) is documented for the next attempt.

## Setup
- Windows, Steam appid 234140 "Mad Max", buildid 1398848, last updated 2026-11-22, 34.4 GB,
  never launched before the session.
- `MadMax.exe` 76.8 MB x64, VC++ 2010 runtime (MSVCP100/MSVCR100), FMOD + Bink, no version
  resource, PDB path in the binary (`AVAMain_Steam_F.pdb`, build date Oct 22 2015).
- No loaders, no anti-cheat, single-player. Saves: `Documents\WB Games\Mad Max` (the game
  auto-keeps a `Backup Saves\` subfolder). Config: `settings.ini` in the game folder
  (`Fullscreen=0` + `WindowedWidth/Height` gives windowed mode; no FOV option exists).

## Route and why
`data` (in-place archive edits) + asset-style dropzone overrides. No loader exists and the exe's
console is unavailable in retail (`commandline.txt` with `/invoke/quit_the_game` had no effect;
VFS log keys in `settings.ini` produce no log). Native hooks were rejected as overkill for a
first pass; reimplementation obviously so.

## How the game works (what we had to learn)
- **Mounts** (from exe strings: `archives`, `%sdropzone`, `latest`, `vfs-compressedarchive`,
  `vfs-fs`): `archives_win64/gameN.tab`+`gameN.arc` (39 pairs, 31.4 GB), `patch_win64/game0.{tab,arc}`,
  `dlc_win64/{ripper,rockstar,rockstar_hoodornament1,2}` (different record layout — unparsed),
  plus the `dropzone/` fs mount. The game reads game0..38 with later archives winning (unverified
  priority, but multi-copy patch-everything works).
- **`.tab`**: `u32 0x800`, `u32 <n2>`, then **one of two layouts** (Session 4):
  - A "flat" (game0/3/4/5/6/7/38/patch): `u32 0x800`, `u32 0`, then M 16-byte records
    `(name_hash, x, b, c)`.
  - B "grouped" (everything from game2 up): `u32 0x800`, `u32 n2`, then n2 variable-length
    **chunk-map group entries**, then M 16-byte records `(name_hash, x, b, c)`.
  `x` = 512-aligned offset in the `.arc`; `b` = raw-DEFLATE span; `c` = decompressed size.
- **`.arc` records: MULTIPLE concatenated raw-DEFLATE streams** (zlib wbits −15; records can be
  2–3 streams). Single-stream decompression silently truncates the payload and loses SARC file
  entries. Feed `unused_data` back until consumed; assert total == `c`.
- **Payloads**: either a SARC container — `[u32=4]['SARC'][u32 ver][u32 table_end=file-data
  start]` then per entry **`[u32 nlen][name: nlen bytes, NUL-padded][u32 off][u32 size]`**
  (the name field is nlen bytes wide, NOT NUL-terminated-then-scan — see the Session 4
  correction) — or a raw file (histogram: 20,077 x
  `W\xE0\xE0W`, 5,090 x **RTPC**, 2,413 x **ADF** (` FDA`), 1,935 x `DDS `, 313 x FMOD `FSB5`).
- **ADF (` FDA`, ver 4) modules**: `[magic][ver][?][type_sec_a][?][type_sec_b][0][0][name_count]
  [name_len_table_off][eof]`; names are null-terminated with a length-prefix table before them;
  values live before the type-descriptor section. Junk fill (0x00 / 0x30) after names — same
  family quirk as Just Cause 3's `0x50` padding (see the JC3 note).
- **Dropzone**: files at their VFS path under `<game>/dropzone/` override archive content — but
  **only `legend/*` and `gui/*` prove out** (garbage there = reproducible crash). The compiled
  vehicle-physics namespace (`vehicles/physics/**`, both `X.vpgeneral` and the compiled
  `X.vpgeneralc` forms) is **not** dropzone-writable.
- **Vehicle physics architecture**: shared script module
  `scripts/gameobjects/vehicle/physics/vpdrivetrain.xvmc` (26,059 B — VM bytecode with a symbol
  table incl. `RevLimiterRpmBand`, `FinalDriveRatio`, `GearRatio`, `PeakTorqueRpm`; loaded at
  boot), per-car `interceptor001_vpdrivetrain_properties.xvmc` (1,627 B ADF with the tuning
  values) overriding shared `vpdrivetrain_properties.xvmc` (1,611 B defaults). The player car IS
  the `interceptor001` class (no opus/magnum physics file exists in the index; `v8carrier` is a
  6,000 kg truck). `vehicles/physics/interceptor001/interceptor001_default.vpgeneralc` is
  referenced by the player-car entity (`a00_vehicle_empty_interceptor.epe` contains
  `is_vehicle_unlocked_for_player`/`is_driving_enabled` scripts) but is **unused at runtime** —
  garbage there is silently ignored.
- **Per-car properties values** (offset → value): `0x1f8`=0.25, `0x228`=2.1333 (32/15),
  `0x248`=10.6667 (32/3), `0x268`=1.0, `0x288`=0.375, `0x2a8`=0.5, `0x2d8`=600, `0x2f8`=2000,
  `0x318`=3000. Shared defaults: same layout, (0.25, 2.0, 10.0, 1.0, 0.4, 0.5, **1000**, 2000,
  3000). Ratios: power/torque 3.33, limiter/power 1.5, gear pair 5.0 — per-car = shared × 1.0667.
- **Physics validator envelope** (boot matrix, all patches applied to all 12 per-car copies):
  rpm series ×2 (600/2000/3000 → 1200/4000/6000) **boots**; ×3 hangs; limiter-alone hangs;
  band-narrowing (1500/2500/3000) hangs; gear pair ×1.22 or ×0.84 (ratio 5.0 preserved) hangs.
  Only proportional ≤2× scaling passes, and ×2 proved **imperceptible** (the gearbox auto-adapts
  shift points, so road speed per gear is unchanged). The player car loads behind the MENU, so
  out-of-envelope params hang the menu load at the logos.

## Build steps
- Tools (Python; from the session's scratch folder): `.tab`/`.arc` reader (multi-stream loop),
  SARC parser, full index (`name → [(archive, rec#, hash, off, size, c)]`), in-place patcher
  (assert old float → same-size write → re-deflate level sweep to fit the old span → update only
  the record's `b` u32 in the `.tab` → write the stream at the same offset; slack after it is
  never read), restorer (write vanilla inner-file bytes back), raw-record variants.
- Boot verification standard: **screenshot** the game reaching "PRESS ANY BUTTON". Process-alive
  is NOT sufficient — it hides logo-screen hangs.
- Crash-oracle method: garbage at a known VFS path → crash = the file is read at that point.
  That's how the dropzone/namespace map above was built (bios.xlsc: crash ×2 isolated;
  vpgeneral + physics modules: boot-hang = read; everything else: negative).

## Verification
- Round-trips: every patched record re-decompresses to exactly `c`; byte-diff shows only the
  intended floats changed.
- In-game: dropzone garbage at `legend/bios.xlsc` crashed reproducibly (twice, isolated), as did
  garbage at the *archive* copy of the same file — proving both the dropzone and the in-place
  archive editing. Garbage at `interceptor001_default.vpgeneralc` was ignored (user drove
  normally) — the negative that redirected the hunt to the script module + properties pair.
- Boot matrix for physics values (see above).
- Rollback: `steam://validate/234140` (Steam file verify) restores every patched archive
  byte-exact. Used after each damage cycle, end-state verified vanilla + clean boot.
- **NOT verified**: `game37` rec3925+ (the `.tab` layout changes mid-file — reads as
  billion-byte spans with my parser; never touched game37), the DLC `.tab` layout, the `.tab`
  name-hash function (not FNV/djb2/sdbm/OAAT/murmur3/crc32/xxh — no standard hash constants
  exist in the exe at all), vehicle physics on cars other than the Opus.

## Gotchas
1. **Symptom:** decompressed record is short of `c` / file entries missing. **Cause:** multi-stream
   deflate (records hold 2–3 concatenated raw streams). **Fix:** loop feeding `unused_data` until
   consumed; assert len == c before parsing SARC.
2. **Symptom:** "game boots fine" but actually hung at the logos. **Cause:** verifying by
   process-alive + no crash dump. **Fix:** screenshot to the attract screen every time.
3. **Symptom:** archive edits silently ignored; restore doesn't fix the hang. **Cause:** Steam
   file-verify was running CONCURRENTLY with the patching — we wrote into files Steam was
   rewriting. **Fix:** never patch archives while Steam is restoring; re-verify to completion.
4. **Symptom:** float assertion `2.133 != 2.133` fails. **Cause:** the real value is 2.1333
   (32/15) — `%.3f` printing hid the tail. **Fix:** full-precision prints + tolerance 1e-2.
5. **Symptom:** restore cycles leave the game hung, later patches inherit it. **Cause:** physics
   validator rejects non-proportional values (invariants: PeakPower/PeakTorque ≈ 3.33,
   limiter ≤ ~6000, gear pair locked). **Fix:** Steam verify to restore; scale proportionally
   only, or patch the validator in the exe.
6. **Symptom:** a re-run of a patch tool with no arguments "succeeded" and destroyed the
   backups. **Cause:** no empty-edit guard; backups overwritten. **Fix:** refuse empty edits;
   never overwrite backup files.
7. **Symptom:** physics float values found in `FragmentBundle_F.dll`. **Cause:** sequential
   counter tables (1712..1759+), not physics data — false lead.

## Assets
None — data-only session.

## Cost and time
One long session (~8 hours wall clock with the human), 34 GB install, 4 Steam verify cycles
(restores were ~10 min each: hash pass + re-download of changed archives).

## Open questions
- The `.tab` name-hash function (custom; would let raw records be addressed directly by name —
  currently identified by content markers only).
- The DLC `.tab` record layout (the game37 "layout change at rec3925+" was just
  layout B, see Session 4).
- The physics validator's location in `MadMax.exe` (PDB path known) — patching it (native hook)
  would open the whole properties envelope.
- The ADF type-descriptor decode (field-name → value-offset map) is half-done
  (24-byte records [class_idx][field hash][count…]); finishing it makes every properties edit
  precise instead of offset-guessed.
- Queued Frontier-Reborn targets on the proven-reachable surface: progression/economy
  (`excel_data/gating_profiles.gatingc` — unlock timing, garage-visible), convoy formations
  (`vehicles/ccenemies/*.ccenemyc`), `AiConstantsProfiles*` raw records, and textures via the
  dropzone (`legend/`/`gui/`-adjacent asset paths).

## Session 2 (2026-11-26): the data formats are fully cracked and three live mods shipped

**ADF (` FDA`, version 4) container — the general case**, and the schema is in the exe (strings
near 0x92427 carry the same type/field names the files do, so the reflection table can be
cross-checked):
- header `[magic][ver=4][1][secA_off][root_type_count][secB_off][0][0][name_count]
  [name_len_table_off][eof]` (0x28 bytes);
- name table `[nlen x N][N nul-terminated names]` — nlen counts the bytes of the name field,
  and eof is hit exactly;
- section A: 24-byte records `[name_hash][type_hash][offset][size][name_idx][0]` = the root
  blob(s), one per root type (an `.xvmc` is just 3 of these: module/debug_info/debug_strings);
- section B: 32-byte field descriptors `[name_idx][0][type_hash][size][offset][flags][?][0]`.
  **Anchor them by finding the first valid `[name_idx=0..N][0][type_hash][size][offset]`
  record** — the section is padded by other 24/32-byte array/enum records that do not fit the
  shape; the ccenemy file's `Value` float@offset 8 is a good anchor test;
- the values blob: `[u32 data_off][u32 record_count][u32 id_hash][0]` header then
  `record_count` records of the struct size implied by the field offsets.
  Verified on 4 files; pools close exactly on their sheet names.

**`excel_data/gating_profiles.gatingc` — decoded and patched** (5,513 B, ONE copy:
game1 rec94, SARC-inner at offset 13,248,988 — it shares the record with
`legend/player_upgrades.xlsc`, so re-deflating that 13.2 MB record is the cost of a patch).
23 names, and the `GatingProfile` record is **40 bytes**:
`ID u32@0 | JimmyBar..Explosion u8@4..11 (Max's upgrade levels) | StructureLevel@12 |
Type@13 | HasRequirements@14 | JacketLevel@15 | MapIconIndex@16 | IconType@17 |
VisualRange f32@20 | HeaderTextId u32@24 | DescriptionTextId u32@28 | RaycastValidation u8@32
| RaycastSafeHitDistance f32@36`. **107 records**, not the 9 the early recon guessed.
Exe corroboration: `CGatingProfilesManager` + `GatingGetJimmyBar/Pliers/NightVision/
RammingLvl/HarpoonLvl/ExplosionLvl/VisualRange/RaycastValidationInfo` sit next to
`CreateScoutableIcons`, i.e. this table drives scoutable map icons and upgrade levels. The
name-hash function is still uncracked (not fnv/djb2/sdbm/oaat/crc32/xxhash/sfh), so records
must be addressed by index, not name.

**XLSBook ADLs (`legend/*.xlsc`) — the spreadsheet variant**, and these are the real
progression/economy files. Blob layout `[u32 dir_off=0x80][0][u32 pool_count][0]` + per-sheet
`[off][0][size][0]`; the pool directory at 0x80 is `pool_count x [u32 cols][count][off][0]
[bytes][0][end][0]` where **cols = u32s per row**; each pool is one sheet's rows (row-major,
one u32 per column = a string-pool index) and the **sheet name is a nul-terminated string
right after the pool**; the shared string pool sits after the last sheet region:
- `legend/player_upgrades.xlsc` — 4 sheets: categories (2 cols, 14 categories), **upgrades
  (5 cols, 42 rows) = Max's 41 Legend abilities** with the unlock event that gates each,
  character_stats (9 cols), max_stats (4 cols).
- `legend/upgradeable_values.xlsc` — 'Blad1' (24 cols = Name ID, type, then 11 x
  (lvl event, lvl value)) + 'Sheet1'; 38 upgradeables including
  `project_prize_modulation` (the stronghold-project cost multiplier).
- `encampment_upgrades/encampment_projects.xlsc` — sheets enc1000/enc1010/enc1020/enc2010/
  enc2020 (17 cols each) plus **'All projects' (16 cols, 101 rows)** + Requirements +
  EncampLevelReq: Name, Desc, Reward, Category, IconIndex, Completion Event, req 1/2/3
  (name, id, amount), contribution — the stronghold menu, with story-gated completion
  events (`msy.sm_jeet_02.completed`).

**`global/economyresources.economyresourcesc` — the economy core** (68,485 B, ONE copy:
game1 rec81): 3 root blobs (profiles / resource_table / positions).
`EconomyResourceProfile` = **36 bytes**: `Profile u32@0, Type enum@4, RegenerationRate
f32@8, StartAmountMin f32@12, StartAmountMax f32@16, Capacity f32@20, CoolDownTime f32@24,
Infinite u8@28, FillChance f32@32` — enum confirmed 0-based from section B:
Water 0, Food 1, Fuel 2, Scrap 3, Threat 4, Ammo_Shotgun 5, Ammo_Sniper 6,
Ammo_Thunderstick 7, Shiv 8. Profile counts: Scrap 27, Threat 12, Fuel 8, Water 7, Ammo 12,
Food 3, Shiv 2; scrap nodes hold 1-100, r68 (capacity 1,000,000) is Max's wallet, r70 is the
only RegenerationRate != 0.

**Three mods shipped and verified in memory** (all same-size float/byte edits via the
in-place archive patcher, boot-verified by screenshot to the attract screen each time):
1. gating — VisualRange 455→1500 on the 7 long-range records, and StructureLevel −1 across
   the 30 records of Types 16-19 (that table's 1,1,2,2,3,3,4,4 progression shifts one level
   earlier);
2. economy — the 24 lootable scrap profiles x2 on StartAmountMin/Max/Capacity
   (world scrap doubled);
3. convoys — `vehicles/ccenemies/convoy_formation_{frontline,midfield,back}.ccenemyc`
   distances x0.5 (records at `0x70 + slot*16`, float at +8; SUPPORT1/2 = 1.0 are flags, not
   distances).

**Verification without eyeballing the screen** — a memory-scanning monitor replaces
"did it change?". Swap a value for a **unique marker** (1337.5 / 1337.0) that the game would
never produce naturally, then scan the running process (ctypes `VirtualQueryEx` /
`ReadProcessMemory`, ~3.7 GB in under a minute) — if the marker is resident, the game loaded
our data. Two hard-won rules: (a) markers must live in **inert tables only** — a wild value
in a spawned/placed structure (a convoy formation distance) hangs the loader, which is how
one fast-travel hang was caused and fixed; (b) where a marker is undesirable, use a
**fingerprint** instead (the convoy formation's four identical floats 75/75/75/75 vs the
vanilla 150/150/150/150).

**Tool gotchas worth passing on:**
- `inflate()` must stop at the tab's `c`: records carry trailing slack that otherwise gets
  mis-parsed as extra deflate streams, inflating the payload far past `c` (game16 rec3: one
  stream alone = 84.9 MB against a `c` of 22.8 MB) and forcing spurious SKIPs.
- The winnt.h `MEMORY_BASIC_INFORMATION` (x64) field order is BaseAddress / AllocationBase /
  **AllocationProtect** / align / RegionSize / State / Protect / Type — putting the pad
  before AllocationProtect makes State/Protect read 0 and the scan silently finds nothing.
- `wmic` is gone on modern Windows; enumerate PIDs with a CreateToolhelp32Snapshot.
- Copy coverage: `convoy_formation_*ccenemyc` exists in 149/67/21 copies (not 127/61/26 — the
  first index under-counted). They were only 85/42/15 patchable until the .tab layout-B decode
  landed (Session 4); that is what the "index entry points PAST the record's own payload" symptom
  really was. After the fix every copy is patchable and all 237 hold our values with a consistent
  chunk map.

 
 # #   S e s s i o n   4   ( 2 0 2 6 - 1 1 - 2 7 ) :   t h e   . t a b   l a y o u t - B   d e c o d e ,   c h u n k   m a p s ,   a n d   t h e   c o n v o y   p a t c h   f u l l y   l i v e 
 
 * * T h e   \ 
 
 m u l t i - r e c o r d 
 
 S A R C \   b l o c k e r   i s   s o l v e d   -   i t   w a s   n e v e r   t h e   . a r c ,   i t   w a s   t h e   . t a b . * *   E v e r y 
 a r c h i v e   f r o m   g a m e 2   u p   u s e s   l a y o u t   B ,   a n d   t h e   o l d   f l a t - o n l y   r e a d i n g   m i s a l i g n e d   m o s t   o f   t h e m 
 ( w h i c h   i s   e x a c t l y   w h a t   m a d e   s o m e   c o p i e s '   i n d e x   e n t r i e s   p o i n t   p a s t   t h e i r   p a y l o a d ) : 
 
 ` 
 . t a b :     u 3 2   m a g i c ( 0 x 8 0 0 ) 
               u 3 2   n 2                                               < -   c o u n t   o f   C H U N K - M A P P E D   r e c o r d s   o n l y 
               n 2   x   g r o u p   e n t r y   ( v a r i a b l e ) :   [ h a s h ] [ n ] [ 0 ] [ 0 ]   +   ( n - 1 )   x   8 - b y t e   ( t a g ,   v a l u e ) 
               M     x   1 6 - b y t e   r e c o r d   ( n a m e _ h a s h ,   x ,   b ,   c ) 
 ` 
 -   g r o u p   e n t r y :   [ n a m e _ h a s h ] [ n ] [ 0 ] [ 0 ] ,   t h e n   ( n - 1 )   p a i r s .   * * t a g   =   k   *   0 x 0 2 c 0 0 0 0 0 * *   ( c u m u l a t i v e 
     D E C O M P R E S S E D   s i z e   a f t e r   c h u n k   k ,   i . e .   4 6 , 1 3 7 , 3 4 4 - b y t e   c h u n k s ) ,   * * v a l u e   =   t h e   c h u n k ' s 
     c u m u l a t i v e   C O M P R E S S E D   e n d   o f f s e t * *   i n s i d e   t h e   r e c o r d ' s   s p a n .   S o   a   c h u n k e d   r e c o r d   h o l d s   n 
     c o n c a t e n a t e d   r a w - d e f l a t e   s t r e a m s   a n d   t h e   g a m e   r e a l l y   r e a d s   i t   t h r o u g h   t h i s   m a p   -   M a d M a x . e x e 
     c a r r i e s   d e c o m p r e s s _ z l i b _ f r a g m e n t   a t   0 x 2 5 c d 5 b   n e x t   t o   E _ S E _ U N H A N D L E D _ D E C O M P R E S S I O N _ E R R O R , 
     E _ S E _ U N P A C K B U F F E R _ T O O _ S M A L L ,   E _ S E _ S T R E A M B U F F E R _ T O O _ S M A L L . 
 -   g r o u p   h a s h e s   a r e   a   s u b s e t   o f   t h e   r e c o r d   h a s h e s ;   M   > =   n 2 ;   g r o u p   e n t r i e s   a r e   1 6   +   8 * ( n - 1 ) 
     b y t e s ,   s o   t h e   r e c o r d s   s t a r t   a t   a   p e r - a r c h i v e   o f f s e t   ( t h i s   i s   t h e   t r a p   t h a t   b i t   u s   b e l o w ) . 
 -   D i s c r i m i n a t o r :   t r y   l a y o u t   B   f i r s t   ( t h e   g r o u p s   m u s t   t i l e   t h e   t a b   i n   8 - b y t e   s t e p s   a n d   e v e r y 
     r e c o r d   m u s t   b e   s a n e :   x   +   b   < =   a r c   s i z e ) ,   t h e n   f a l l   b a c k   t o   l a y o u t   A . 
 
 * * S A R C   e n t r y   s t r i d e   c o r r e c t i o n * *   ( t h e   o l d   N U L - s e a r c h   r e a d i n g   w a s   w r o n g ) :   e n t r i e s   a r e 
 [ u 3 2   n l e n ] [ n a m e :   n l e n   b y t e s ,   N U L - p a d d e d ] [ u 3 2   o f f ] [ u 3 2   s i z e ] .   V e r i f i e d   o n   t h e   g a t i n g   r e c o r d : 
 3 2 0   e n t r i e s ,   e v e r y   o f f + s i z e   i n s i d e   t h e   p a y l o a d ,   a n d   e x c e l _ d a t a / g a t i n g _ p r o f i l e s . g a t i n g c   a t 
 o f f   1 3 , 2 4 8 , 9 8 8   s i z e   5 , 5 1 3   -   t h e   e x a c t   v a l u e s   t h e   s h i p p i n g   p a t c h   u s e s . 
 
 * * U n d e c o d a b l e   r e g i o n s   e x i s t   a n d   a r e   p r e s e r v e d ,   n o t   f i x e d . * *   g a m e 1 9 / 2 2 / 2 7 / 2 8 / 3 1 / 3 5   r e c 0   c a r r y   a 
 r e g i o n   i n s i d e   c h u n k   0   t h a t   i s   n o t   r a w   d e f l a t e   ( n o   d i c t i o n a r y   s e t t i n g   d e c o d e s   i t ;   n o   z l i b / g z i p 
 s t a r t   a n y w h e r e   i n   t h e   7 . 9   M B ) .   C h u n k s   1 +   a r e   c l e a n   s i n g l e   s t r e a m s .   T h e   g a m e   r e a d s   i t ,   s o   t h e 
 c h u n k   m a p   i s   a u t h o r i t a t i v e   t h e r e ;   o u r   p a t c h e r   c o p i e s   t h e   r e g i o n   b y t e - e x a c t   a n d   r e w r i t e s   o n l y 
 t h e   c h u n k   t h a t   h o l d s   t h e   t a r g e t   f i l e .   A l l   s i x   c o n v o y   f i l e s   h a p p e n   t o   s i t   i n   t h e   f i n a l   c l e a n 
 c h u n k ,   s o   t h e y   a r e   p a t c h a b l e . 
 
 * * R e s u l t :   t h e   c o n v o y   m o d   i s   n o w   l i v e ,   f i n g e r p r i n t - v e r i f i e d . * *   T h e   1 4 9 / 6 7 / 2 1   a r c h i v e   c o p i e s   o f 
 c o n v o y _ f o r m a t i o n _ * c c e n e m y c   a l l   h o l d   t h e   h a l v e d   d i s t a n c e s   ( F R O N T / L E F T / R I G H T / B A C K   1 5 0 - > 7 5 , 
 F O L L O W 1   1 0 0 - > 5 0 ,   F O L L O W   7 0 - > 3 5 ,   F O L L O W 2   2 0 - > 1 0 )   w i t h   a   c o n s i s t e n t   c h u n k   m a p   o n   e v e r y   r e c o r d , 
 a n d   t h e   r u n n i n g   g a m e ' s   m e m o r y   s h o w s   7 5 . 0 x 4   ( O U R S )   x 2   |   1 5 0 . 0 x 4   ( v a n i l l a )   x 0   -   t h e   4 - f l o a t 
 f i n g e r p r i n t   i s   t h e   A / B   s t a n d a r d   ( a   s i n g l e   v a n i l l a   1 5 0 x 4   h i t   i s   a   c o i n c i d e n t a l   r u n   f r o m   o t h e r 
 d a t a ) .   F e e l   r e p o r t s   ( \ m a y b e 
 
 t i g h t e r \ ,   \ s c r a p 
 
 f e e l s 
 
 h i g h e r \ )   c a n n o t   d i s c r i m i n a t e ;   t h e 
 f i n g e r p r i n t   c a n . 
 
 * * T w o   t o o l   l e s s o n s   w o r t h   t h e   s p a c e : * * 
 1 .   T h e   t a b   r e c o r d   o f f s e t   d e p e n d s   o n   t h e   l a y o u t :   w r i t i n g   a   r e c o r d ' s      a t   t h e   f l a t   o f f s e t 
       ( 8   +   r e c n o * 1 6 )   i n s t e a d   o f   t h e   g r o u p e d   o n e   c o r r u p t e d   t h e   g r o u p   t a b l e s   o f   1 7   . t a b   f i l e s   a n d 
       c o s t   a   S t e a m   v e r i f y   c y c l e .   * * A n y   p a t c h   t o o l   m u s t   l o c a t e   r e c o r d s   t h r o u g h   a   l a y o u t - a w a r e 
       p a r s e r ,   n e v e r   a   h a r d c o d e d   8   +   r e c n o * 1 6 . * * 
 2 .   A   p a t c h   t o o l   m u s t   r e - r e a d   ( v e r i f y )   w h a t   i t   j u s t   w r o t e .   T h e   f i x e d   p a t c h e r   i n f l a t e s   t h e 
       r e c o r d   a g a i n   a n d   a s s e r t s   t h e   t a r g e t   f i l e ' s   v a l u e s ,   w h i c h   i s   w h a t   c a u g h t   t h i s   c l a s s   o f   b u g 
       i m m e d i a t e l y   o n   t h e   n e x t   r u n . 
 
 * * S a v e   h y g i e n e   ( r e - c o n f i r m e d ) : * *   t h e   g a m e   r o t a t e s   G a m e S a v e 0 2 . s a v   i n t o   B a c k u p   S a v e s \   o n 
 a u t o s a v e ,   s o   a n y   a u t o s a v e   t a k e n   w i t h   t h e   e c o n o m y   p a t c h   l i v e   h o l d s   d o u b l e d   r e s o u r c e   a m o u n t s   a n d 
 i s   p o i s o n e d   f o r   a   v a n i l l a   r u n   -   r e s t o r e   t h e   p r i s t i n e   s a v e   b e f o r e   a   v a n i l l a   t e s t . 
 
 

### Session 4 closing notes: the asset pipeline and the AI tuning surface

**Authored art loads.** An in-place, same-size edit of a named texture
(`textures/landscape/globalcolor_dif.ddsc`, game0, 2048x2048 DXT1) - filling the pixel
region with a repeating solid-colour DXT1 block - rendered in game: a solid-red world,
verified by screenshot, then reverted (the archive copy was confirmed byte-identical to
vanilla again). There are ~4,400 named `.ddsc` files in the index, so re-skins, recolours
and generated art are reachable with the existing tooling and no new capability.
The door that remains for Shape-B work is only for things a texture cannot be: new
*geometry* and new *paths* (repacker + new-path test), and FMOD/voice packing for audio.

**The car-combat / AI data model (all NATURED names, no content-marker hunting needed):**
- `vehicles/ccenemies/*.ccenemyc` - per-archetype position-preference weights. ADF,
  values blob at 0x50: `[u32 data_off=0x20][0][u32 count][0]`, then `count` 16-byte
  records at 0x70+i*16: `[u32 PointID][0][f32 Value][0]`, then the position names in the
  same order. Archetypes: chasing, fire_pipe (517 copies), boombug, boarding (530 copies),
  drop_kicker, simple (521), plus the convoy_formation_* trio already patched x0.5.
  **Watch the record count: boarding has 12 records (no FRONT_FLAME slot) while the
  others have 13, so its TOP positions sit two slots earlier.**
- `vehicles/ccdirectors/convoy.ccdirectorc` (25 copies) - `CarCombatDirectorDesc`:
  Scenarios[], Sequences[] (path + Weight), MapFile, DefaultScenarioSwitchTime (10.0).
- `vehicles/ccscenarios/convoy.ccscenarioc` (25 copies) - `CarCombatScenarioDesc`:
  Positions[] (PointID + Value) and SwitchToTime (-1 = inherit).
- RTPC records in `patch_win64` are property containers that EMBED the VFS path they
  configure (e.g. one references `vehicles/ccdirectors/convoy.ccdirector` and
  instantiates `CarCombatDirector1`) - the reliable way to identify a record by content.
- Frontier Reborn's AI tuning shipped on this surface: side-pursuit weights raised, the
  boombug's boarding weight raised, and DefaultScenarioSwitchTime 10 -> 20. All 1,089
  copies post-write verified; in-chase verdict from the player: "enemies feel more
  aggressive".


## Session 5 (2026-11-28): the physics VM architecture, the band law, the save node table

**The physics module + properties architecture** (the validator hunt): `vpdrivetrain.xvmc` is a VM module with a 16-byte-entry CONSTANT POOL (type 3 = f32 constant, type 4 = code reference); the per-car `interceptor001_vpdrivetrain_properties.xvmc` is an OVERRIDE LIST of (ref -> value) pairs targeting module code slots: 0x9->0.25, 0xf->2.13333, 0x12->10.6667, 0x15->1.0, 0x18->0.375, 0x1b->0.5, 0x21->PeakTorqueRpm, 0x24->PeakPowerRpm, 0x27->RevLimiter (value floats at entry+8: 0x2d8/0x2f8/0x318). The shared properties file maps the same slots to the shared defaults (1000/2000/3000).

**The boot matrix collapses to one law**: the properties' RevLimiter - PeakPowerRpm must be in [1000, 2000] RPM (an ABSOLUTE band, not a ratio): vanilla 600/2000/3000 band 1000 boots; x2 (1200/4000/6000) band 2000 boots; x3 (1800/6000/9000) band 3000 hangs; limiter-only 1500 (band -500) hangs; band-narrow (600/1500/2500) band 500 hangs; and 600/2000/4000 band 2000 boots (shipped this session). Gear-pair scaling either direction still hangs (a separate check - unresolved). With the module's pool 1.5 -> 2.0 the vanilla properties still boot (rules out a ratio check against the pool constant).

**Save format**: GameSaveXX.sav is XOR-masked (the key is the file's own empty tail) and DOUBLE-BUFFERED: a byte-identical copy of payload 1 follows a second copy of the header's section blocks (the header's 0x100 block = [magic 0x83a89d0d][0][offset 0x7990] names a fixed table). Every field edit must be written to BOTH copies. The resource-node table is 24-byte records (unaligned boundaries):
    [u32 amount][u32 x-fixed][u32 packed][u32 node-id][u32 0][u32 packed2]
1,514 records in every save (the static resource_table's ~1,519 nodes). The amount is frozen at instancing time (identical in pristine/poisoned/post-drive saves) - a fully-discovered save is therefore immune to economy-profile markers; a New Game is the fresh-instancing generator.

**The economy loader has a sanity range**: wild marker values (4321) are silently REJECTED and fall back to the compiled-in defaults (proven by a memory A/B: 4321.0f = 0 hits above the ~15 floor while the vanilla triple is resident; the same file re-patched to 77.5 = 50 hits). In-range markers (77.5, and session 4's 137.0) load fine. Never ship a value outside the plausible range for its field.

**Shipped/verified this session**: VisualRange 455 -> 600 passes fast travel (455 -> 1500 hung; the boundary is between); AI pillar 3 (convoy guard opportunist attacks 100->130, simple chaser sides 90->120/front 50->65/backs 30->45, convoy scenario LEFT/RIGHT/FRONT 50->75/BACK 50->65/FOLLOW* 25->40); a wider power band (600/2000/4000) boots and ships.


**Session 5 final - P4 proves the validator is VM-side.** With the module's pool constant 1000.0 -> 500.0, the band-500 properties config (600/2000/2500) boots to the attract screen - the same band width that HANGS with the vanilla module. The invariant's lower bound IS the module pool constant, so the check lives in the .xvmc VM script, not the native exe: **the physics envelope is archive-editable and shippable** (patch the module's constant pool + the per-car properties overrides - the same in-place mechanism as the convoy/economy/AI patches). The surviving law is the absolute band RevLimiter-PeakPowerRpm with both bounds being module constants (1000 lower, ~2000 upper - the pool's ~2.0 entry); P1/P2 separately ruled out any ratio check. The handling pillar needs tuning values and feel verdicts, not a Steam verify cycle per experiment.


## Session 7 (2026-11-28): the Havok packfile container cracked, the wallet pinned, the save's checksum found

**Mad Max's animation stack is now parsable end to end** - the container layer of the
`.ban`/`.bsk` files (Avalanche's `W\xE0\xE0W` = `0x57E0E057` wrapper) is a raw **Havok
2013.2.0-r1 packfile**, decoded first-hand from the game's own clips:

```
0x000  64-byte header
       [u32 magic 0x57E0E057][u32 0x10c0c010][u32 0][u32 11]
       [4 bytes layout rules: 08 01 00 01 = 8-byte ptrs, LE, no pad reuse,
        empty-base-class optimisation]
       [u32 numSections][u32 contentsSectionIndex][u32 contentsOffset]
       [u32 contentsClassNameIndex][u32 contentsVersion = 75]
       [19-byte contents name = "hk_2013.2.0-r1"]
0x040  3 x 64-byte section descriptors:
       [19-byte NUL-padded tag][0xff][u32 start][u32 size][4 more u32s] + 0xff pad
       __classnames__ = [0x100, size];  __types__ = [data_start, 0] (EMPTY);
       __data__ = [start, size]
0x100  __classnames__: [u32 class-hash][u8 kind=9][name NUL] entries, 0xff-terminated
D      __data__: the whole object graph, then the FIXUP TABLE at D + size:
       u32 (fromRel, toRel) pairs, BOTH RELATIVE TO THE DATA-SECTION START,
       0xffffffff-terminated, then a small "finish" table repeating contentsVersion
```

Key traps that cost time: **the `__types__` section is empty** - the `hkClass` graph is
serialised as ordinary objects inside `__data__`, which is why the fixups must cover the
class-graph region as well as the animation data; and the fixup base is the data
section's own start, *not* the file offset. Verified: alarm.bsk data = [0x190, 0x2e0) with
its table at 0x2e0 + 0x190 = 0x470; eat.ban data = [0x1e0, 0x30bd0) with its table at
0x1e0 + 0x30bd0 = 0x30c70 - and every fixup target lands on a real object
(`0x1f8 -> "hkaAnimationContainer"`, `0x1a8 -> "Hips"`, `0x370 -> "skel012_f..."`).

Object-graph conventions (so a graph can be walked without the reflection tables):
`hkArray` = `{ptr(8) [a fixup source], size(u32), capacityAndFlags(u32 = size|0x80000000)}`;
objects open with an 8-byte vtable placeholder (`00 00 00 00 00 00 00 80`) that is a
*virtual* fixup, not in the local table; strings are inline NUL-terminated blobs.

What that unlocks: a clip parses to the **187-bone `skel012` skeleton** (Hips, Spine,
Neck, Head, the facial `fRightBrow...` set, hands, attachments, IK, `TargetRef`/
`CameraRef` - names in enum order, each `hkaBone` 24 bytes, stride 0x18), the
`hkaSplineCompressedAnimation` header (m_type=3 = HK_SPLINE_COMPRESSED_ANIMATION,
m_duration, m_transformTracks hkArray, then the sub-arrays; the 8.4 s eat clip has 187
bones, frame time 1/30 at +0x48, and a 186,000-byte compressed data array), and the
`hkaAnimationBinding`. The exe corroborates: it carries `__data__`/`__types__`/
`__classnames__` and the full hka/hkb class list.

**Still open** (the next session's step): the spline bitstream itself - a 187 x 4-byte
per-bone table, a 36-byte 0x01/0x10 mask region, a 46-entry increasing offset table,
then the quantised pose stream. Then a byte-exact re-encode, a same-size in-place edit
via the existing patcher, and an in-game test against one of the 111 rigs.

### The save's remaining gate - the wallet is pinned in memory, and the save is checksummed

- **The wallet's HUD channel is the garage screen** (a gear icon with a number; 233 ->
  302 across a playtest). The driving HUD has NO persistent scrap counter, so screenshot
  polling is useless and a screen recording is the right capture (gfxcapture frames are
  sharp and continuous, and autosaves can be correlated with them).
- In memory the wallet is a 48-byte record `[.., 2, 0, CURRENT, PREVIOUS, 0, 9999999,
  9999999, -1, 4, ..]` - the 9999999 cap plus a double-buffered `{current, previous}`
  pair - sitting alongside ~975 world resource-node records
  (`[1][id][0][flags][0][cur][prev][0][cap][cap]`, values 150-650). It is the player's
  scrap; the house record shape is what distinguishes it from the nodes.
- **The save's re-sort is far heavier than assumed**: autosaves only 22 s apart share
  just **54.6% of u32 slots**, and only 4 of 11,058 32-byte records are identical.
  Positional diffing is hopeless, and **mirror-pairing is useless as a filter** because
  the double buffer duplicates the *entire* payload - every value is trivially paired.
- **The save is checksummed, and the game enforces it.** Patching the leading wallet
  candidate (the mirror-paired f32 302.0 at unmasked 0x2dce3 / 0x626a3) to 5000.0, both
  double-buffer copies, re-masked and round-trip verified, still produced
  "Verification error. Autosave slot 1 is corrupt. Will try to restore backup."
  Header fields (unmasked): 0x00 and 0x20 are payload-dependent (0x18 and 0x4c are
  constant). Neither is reproduced by 17 algorithm families (crc32/crc32c/adler/fnv1a-32/
  fnv0/fnv64-lo+hi/murmur3/one-at-a-time/djb2/sdbm/u32 sum+ xor/rotating sum) over 13
  ranges, nor by brute-forced crc32/adler32 ranges - so it is a custom hash, and the next
  step is to reverse the verifier via the "Verification error / is corrupt / Will try to
  restore backup" strings in the exe rather than guessing the algorithm.
- Practical consequence: **save edits are blocked until the checksum is solved.** The
  memory side is done; the save side has a pinned candidate plus the value-pair diff
  machinery (match records by hash, not by offset).

**Tooling added this session** (scratch/mad-max-2015): `hkpack.py` (the packfile reader),
`hkdesc.py` (descriptor mapping), `pin_wallet.py`/`pin_wallet2.py` (the memory wallet
hunt), `patch_wallet.py` (find/set/verify the wallet's memory records),
`watch_wallet.py` (polls every record every 2 s and snapshots every autosave with the
wallet value at that moment), `wallet_save_scan.py` (save + known wallet value ->
mirror-paired hits), `wallet_differ.py` (two saves + two known wallet values ->
context-matched candidates), `probe_save_hash.py`/`probe_save_hash2.py` (the checksum
probe), plus `poll_hud.py` and the ffmpeg contact-sheet pipeline.


## Session 7 (2026-11-29): the Havok animation pipeline cracks - decode + byte-exact re-encode

**The .ban/.bsk files are raw Havok 2013.2.0-r1 packfiles, and by this
session both layers are decoded.** The container (64-byte header, 3 x 64-byte
section descriptors, the __classnames__ table, the __data__ object graph with
its (fromRel, toRel) fixup table at data_start + size) is parsed by
hkpack.py. The animation itself came from the actual SDK sources, which are
public: sigmaco/havok-2013 (the Havok SDK source: the class members + the
.inl helpers) and PredatorCZ/HavokLib (source/hka_spline_decompressor.cpp,
a complete working block reader). **Lesson worth passing on: for a game that
embeds a licensed middleware runtime, check whether that middleware's SDK has
leaked to GitHub before reversing the bitstream by hand** - it converts a
multi-day bit-level job into an afternoon.

**hkaSplineCompressedAnimation layout** (confirmed against the game's own files):

    hkaAnimation           m_type u32 | m_duration f32 | m_numberOfTransformTracks i32 |
                           m_numberOfFloatTracks i32 | m_extractedMotion ptr | m_annotationTracks
    spline-compressed      m_numFrames i32 | m_numBlocks i32 | m_maxFramesPerBlock i32 |
                           m_maskAndQuantizationSize i32 | m_blockDuration f32 |
                           m_blockInverseDuration f32 | m_frameDuration f32 |
                           m_blockOffsets hkArray<u32> | m_floatBlockOffsets hkArray<u32> |
                           m_transformOffsets hkArray<u32> | m_floatOffsets hkArray<u32> |
                           m_data hkArray<u8> | m_endian i32

    TransformMask = 4 bytes per track, stored numTracks times, followed by
    numFloatTracks mask bytes, aligned to 4 (that total is m_maskAndQuantizationSize):
      [quantizationTypes][positionTypes][rotationTypes][scaleTypes]
      quantizationTypes: pos = b&3 (0=8-bit, 1=16-bit); rot = (b>>2)&0xf
        (0=POLAR32, 1=THREECOMP40, 2=THREECOMP48, 3=THREECOMP24, 4=STRAIGHT16,
         5=UNCOMPRESSED); scale = (b>>6)&3
      positionTypes / scaleTypes: bit0..2 = staticX/Y/Z, bit4..6 = splineX/Y/Z
      rotationTypes: &0xf0 -> DYNAMIC spline, &0xf -> STATIC, else IDENTITY
    then per track, in the order position / rotation / scale:
      DYNAMIC  u16 numItems (2 bytes), u8 degree, knots = numItems+degree+2 bytes,
               align 4; then per component in X,Y,Z: STATIC -> 1 float,
               DYNAMIC -> (min,max) bbox 8 bytes, IDENTITY -> nothing; then
               numItems+1 control points per DYNAMIC component (1 byte at 8-bit,
               2 bytes at 16-bit); align 4
      STATIC   one float per STATIC component
      IDENTITY no bytes
    Rotation DYNAMIC: like DYNAMIC position, but the control points are packed
      quaternions (4/5/6/3/2/16 bytes) and the pre-point padding depends on the
      type (THREECOMP48/STRAIGHT16 -> align 2; POLAR32/UNCOMPRESSED -> align 4),
      then align 4. THREECOMP40 is three 11-bit fields + a 2-bit axis selector +
      a sign bit, with the missing axis recomputed as sqrt(1-x^2-y^2-z^2).
    EVERY rotation (static or dynamic) is followed by align 4 - that is the one
    rule that is easy to get wrong.

**Validation**: for every block, the transform data ends EXACTLY at
m_floatBlockOffsets[b] (the decoder consumes exactly the right number of bytes);
quaternions come out as unit quaternions; positions and scales are smooth
human-scale NURBS curves. **The re-encoder reproduces every byte** - verified on
4 clips / 7 blocks with no changes - but only if you keep the RAW quantised
values (the decode -> re-quantise round trip is lossy) and the ORIGINAL bboxes
(recomputing min/max from the dequantised points loses precision).

**Authoring is then a semantic edit + a same-size re-emit** (hka_author.py):
raising the walk clip's Spine static posY by 0.5 m changed 4 bytes, re-emitted
to the same size, and was patched into the archive with the existing in-place
patcher (the archive read-back is byte-identical to the authored file). The
in-game render test is still open (see the MODLOG).

**Gotcha that cost half a session**: an unfocused game window stalls at the
credits screen with an animating loading spinner and looks exactly like a boot
hang (the Bink videos pause unfocused). The tell is the spinner still rotating.
Have the user click the window before judging the boot.

### Also this session: the save's checksum, and the exe is packed

GameSave*.sav is XOR-masked, double-buffered, and CHECKSUMMED - patching any
field (even one that is byte-identical in size) makes the game report
'Verification error. Autosave slot 1 is corrupt'. In the unmasked header, 0x00
and 0x20 are the payload-dependent hash fields (0x18 and 0x4c are constant
across saves). 17 algorithm families x ~13 ranges were ruled out on two
game-written saves (a real match must hold on both), so it is a custom hash.
Critically, **MadMax.exe's code is packed**: the executable code lives in
.xpdata (RVA 0x1b38000, ~69 MB, 7.97 bits/byte of entropy), so nothing
(magics, save paths, hash constants) is findable statically - but the code is
readable from the LIVE process, and the save's deserialiser is anchored by the
magic 0x83a89d0d as an immediate. So: for anything needing the verifier, read
it from the running process, not the file.

The wallet is not stored bare in the save either: its value matches only
variable-length record IDs (coincidental collisions), so the target for the
save writer is the collected/spent accumulator pair, not the wallet.

## Session 8 (2026-11-30): the animation pipeline CLOSES (in-game render test PASSED), and the save checksum's real shape

**The animation authoring pipeline is proven end to end, in the real game.** The
session-7 gap (decode + byte-exact re-encode + authoring were proven; only the
render test was open) is closed: the walk clip's Spine (track 3) static posY
0.0943 -> 0.5943 (+0.5 m) - a 4-byte float edit - was re-applied with the
existing in-place archive patcher, the game booted clean, and the player resumed
and walked: **the verdict was "Torso is visibly stretched" - Max's torso sits
~0.5 m above the hips.** So the full chain works: author a semantic edit ->
re-emit byte-identically at the same size -> carry it into the archive with the
patcher -> render in game. The lesson that made this cheap: the bitstream came
from the middleware's own leaked SDK sources (sigmaco/havok-2013 +
PredatorCZ/HavokLib's hka_spline_decompressor.cpp) rather than hand-reversing -
for any game embedding licensed middleware, check GitHub for the SDK before
reversing. An FBX/BVH front-end over the existing decoder is now self-directed
work, and the DLC's animation gate can be marked PASSED.

### The save checksum: what the live-process hunt established

The exe's code is packed (.xpdata, ~69 MB, 7.97 bits/byte) so the verifier is
only readable from the running process. Session 8 built the scan harness and
mapped the load path; the results:

**Live-process toolbox** (all scratch/): a memory scanner (VirtualQueryEx /
ReadProcessMemory over the live image) with four modes - immediate sweeps,
unaligned-safe rip-relative xrefs to a target RVA, call rel32 to a target, and
region dumps; plus capstone disassembly and two loop-body hunts. **Gotcha worth
the space: the PROCESSENTRY32 struct's th32DefaultHeapID is POINTER-sized** -
declaring it a DWORD misaligns every later field and Process32First silently
fails, so "no processes" reads as "game not running" (cost half an hour).

**Image layout (live, base 0x140000000):** the unpacked code sits at
0x141b38000 (24.5 MB, RWX) + 0x1432c4000 (44.8 MB, WC); data strings are mapped
at their file RVAs. The save's section magic 0x83a89d0d occurs EXACTLY ONCE in
the whole image (the deserialiser's `mov edx, imm32`), and the file magic
0x33116f7f and the header's constant fields occur NOWHERE as immediates -
consistent with a hash+compare verifier that carries no constants.

**The load path, mapped:** wrapper 0x141fa6470 builds the deserialiser's input
(0x142fa94c0) and calls the deserialiser (0x1420741e0). The deserialiser is a
pure field parser - bit-offset reads (sub/sar 3) over three buffer pointer pairs
at [ctx+0x40/0x48], [ctx+0x68/0x70], [ctx+0x88/0x90], per-field reads via the
dispatcher 0x142406170 -> 0x1430394e0, no checksum inside it. The save-path
strings have only 3 xrefs, all log wrappers (the message function has 369
callers - it is the engine's log, not a UI path). A hash at 0x142fa94c0
(h=(h+b)<<4 over ONE byte, XOR a global) is a build-id smoke test, not the save
checksum.

**Ruled out from the data side (now on SEVEN game-written saves - the pristine
Dec-2025 save plus the 6 archived session saves, ordered by mtime):**
- crc32/crc32c/adler32 over a fine (start,end) grid, masked and unmasked;
- 17 custom families (fnv1a/fnv1/djb2/djb2x/sdbm/one-at-a-time/bsd/sum/xor/
  rolsum/shift4/wsum/wsum16/fletcher32/murmur3/xxh32/lookup2) x ~20 ranges
  (header / payload1 / payload1+2 / whole file, masked + unmasked, hash fields
  zeroed);
- **crc16 with EVERY polynomial** - numpy-vectorised so all 65536 polys x 2
  inits x msb/lsb advance together - over the header, the zeroed-header and
  payload1, against both halves of 0x00 and 0x20 on all 7 saves: zero consistent
  hits (a 16-bit brute force that runs in minutes - reusable);
- adler32 with modulus 2^16 (swapped halves too), fletcher16, 16-bit sums, and
  seeded crc32/adler/fnv (seed from each other header field) over payload1.

**Header structure decoded across the 7 saves:** 0x18 is constant per character;
0x4c = (save-sequence counter << 24) | 0x0b07ea (0x1a0b -> 0x1b0b -> 0x1c0b in
chronological order); 0x20 = a slowly-incrementing HIGH half (a save counter:
0x6b08 -> 0x6b0d) + a payload-tracking LOW half; 0x00 is fully random per save.

**The conclusion that redirects the next session: the save's hash is NOT a
separate pass over the payload bytes.** Two whole-image loop hunts (18 chunks
over all 69 MB: 20,797 scalar loop candidates; 364 SSE mixing loops) found no
streaming byte hash and no psadbw anywhere - only the engine's hash-TABLE
probes (imul by a magic division constant + a stored hash tag compare - the
uncracked name-hash family), the MSVC rand() LCG (imul eax,eax,0x343fd; add
eax,0x269ec3) feeding float noise, bit-array and field-packers. So the checksum
is accumulated DURING the serialisation of the save - each field written folds
into a running accumulator and the header stores the final value. That also
explains why patching one payload byte fails verification (the graph walk's
input differs) and why the wallet is "derived" in the file. The verifier
therefore lives on the serialise/deserialise path: the per-field dispatcher
0x142406170 -> 0x1430394e0 and a register that survives across field reads and
lands in the header are the next things to read.

### Also this session: the archive-side state

The five-pillar shipping build (gating StructureLevel -1 + VisualRange 600,
economy scrap x2, convoy x0.5 on all 149/67/21 copies, AI pillars 2+3, handling
gear x1.15 + rev band 2000) was verified intact throughout; the animation edit
was reverted after the render test. No Steam verify was needed this session.---

## Session 9: the save writer's file architecture (the autosave is the verified file)

**The session-8 "no checksum" conclusion was wrong for a structural reason: the
edits had been applied to the wrong FILE.** The save folder holds two kinds of
file:

- the ROOT `.sav` files are the MANUAL save slots (the ones LOAD GAME lists) -
  the game does not verify them at boot, so any edit installs silently;
- the files in `Backup Saves\` are the AUTOSAVES - verified at boot
  ("Verifying save files" -> "Verification error. Autosave slot 1 is corrupt.
  Will try to restore backup."), and **RESUME GAME loads the autosave**.

Boot-verified behaviour of the autosave (one launch + screenshot per test):
a flipped bit in a zero run inside the unparsed middle region (~0x113c7-0x2dcdb)
is ACCEPTED; a flipped bit of the header's 0x00, a node-table record amount
change, a node record's zero field change, and the wallet/accumulator property
edits are all REJECTED. So 0x00 is a hash the game recomputes over the bytes the
parse consumes (a fold over the serialised object graph, as session 8 deduced),
not a byte-level checksum - and the middle region is inert because the parse
skips it.

**The wallet's storage is fully decoded** (in every payload copy): a
(hash -> f32) property table where hash 0x7f7d614c = the wallet, 0x7ea839ed =
scrap collected (positive), 0x9ece8bc5 = scrap spent (stored negative), with
wallet = collected + spent; the wallet also appears in the resource record stream
as an f32 at 0x2dce3 / 0x626a3 (the double-buffer mirror), so all copies per file
must move together. Tools: `s9_setwallet.py` (show/set by hash).

## Session 10: the name hash is CRACKED - Jenkins lookup3 `hashlittle`

**The name hash (uncracked since the recon session: no fnv/djb2/sdbm/oaat/
murmur3/crc32/xxhash/sfh match, no prime constants in the exe) is Bob Jenkins'
`lookup3` `hashlittle` with initval 0.** Verified 111/111 against live runtime
values, and it reproduces the ADF root type hashes exactly
(`hashlittle("ccenemy") = 0xb3153ba2`, `resource_table = 0x228f9895`,
`GatingProfileCollection = 0x1b86d1cc`) - which also corrects session 5's
name attribution (the ccenemy root hash is the hash of the *module name*
"ccenemy", not of "CarCombatEnemyDesc").

How it was found (a repeatable technique for any packed Avalanche-family exe):

1. the engine resolves names to ids through a strlen wrapper at
   0x142fbd230 which tail-jumps to the real hasher at 0x142fbc960 - readable
   only from the live process (the exe's `.xpdata` is packed);
2. that function is textbook lookup3: init `a=b=c=0xdeadbeef+len+rot` (rot=0;
   0xdeadbeef = -0x21524111 mod 2^32), 12-byte blocks with mix(a,b,c) using
   rotations 4/6/8/16/19/4, the length switch for the tail, and final(a,b,c)
   with rotations 14/11/25/16/4/14/24; returns c;
3. the code resolves each name once and caches the id in a global, so
   harvesting every `lea rcx,[rip+X]; call 0x142fbd230` site from the save
   cluster (1,182 sites) and then READING those globals in the live process
   yields 952 (name -> id) pairs - 111 distinct names - a ground-truth set that
   the family sweep fails on and the function read resolves immediately.

A reusable Python implementation is `s10_lookup3.py` (`hashlittle(s)`); the live
harvest tooling is `s10_nameids.py` + `s10_live.py ids` (dump any VA / read the
cached globals), and `s10_findver.py` is a whole-image rip-relative xref scan
for a target RVA (it located the save verifier in about a minute).

**Consequences already usable:** the save's property table is a run of
`[u32 hash][f32 value]` records (163 in the autosave) whose hashes are name
hashes of dotted paths - two of the 163 resolve against the exe's strings
(`0x80cd694a = "Character.NumDefeated.IsPlayer.1"`, `0xfb2f5da0 =
"perimeter_handler_segment_name"`), which pins the naming convention and makes
naming the remaining ~161 (the wallet included) a vocabulary exercise. The
archive `.tab` name hashes are a SECOND, still-uncracked family (0/4000 for
hashlittle across 6 name forms x 9 initvals) - the engine carries two.

**Negative (kept for the next session):** the header's 0x00 is not hashlittle
over any file range tried (whole / payload1 / zone / payload2 / section-B /
from-0x10 / from-0x164 / parsed-regions, masked and unmasked, initvals
0/magic/0xdeadbeef/0x83a89d0d/1/0xffffffff, screened on 5-13 game-written saves).
The verifier's dialogs are now located in one cluster (the
`systemmessagedialog_enumerate_autosave_corrupt` name at RVA 0x130c1b8 is
referenced at 0x14242118d inside the dialog function 0x142421110, dispatched by
the jump-table event handler at 0x142422255; the save filename builder is
0x1420a30e0, called from the save-manager cluster 0x1420e759a-0x1420e8300), so
the check that calls the dispatcher is the next read.

## Sessions 11-14: the save verifier traced end to end, the fold is over the parsed graph, Route A closed

**The autosave's header 0x00 (h00) is a hash the game recomputes from the parsed
state. Sessions 11-14 traced the whole load/verify path function by function
from the live process (the exe's code is packed, so every address below was read
at runtime; base 0x140000000), and proved the fold is NOT over file bytes.**

**The verifier chain (session 11, complete):**

- Boot check: the corrupt dialog function 0x142421110 (`autosave_corrupt`) is
  EVENT 2 of the dispatcher 0x142422260 `(ecx=event_id, edx=arg) -> bool`, which
  indexes a RIP-relative offset table at RVA 0x7A57BC (11 entries, event 2 ->
  the case at 0x1424222aa). The dispatcher's only real caller is 0x14222c4a0
  ("request dialog", state at [this+0x28]), called from the save-manager state
  machine 0x1420e79e0 (jump table at RVA 0x4d23B0, states 0..0x18); the corrupt
  event comes from state 5, entered by SetState(5) at 0x1420e3c98 inside the
  verify-slot function 0x1420e3b30 when the slot's flag byte
  `[mgr + slot*0xf0 + 0x129]` has bits 0+1 set AND the slot's version
  (`[mgr + slot*0xf0 + 0xe4]`) <= 0x3a (version > 0x3a + [mgr+0x1d] -> the
  wrong-version dialog instead). LOAD GAME lists only the three autosaves, so the
  manual root slots are a dead bypass (tested).
- The verify-slot function calls the file object's vtable slot +0x50:
  `verify(this=&mgr->f_d28, ctx=&mgr->f_c38, buf=[mgr+0xcb8], size=[mgr+0xcc0])`.
  The file object's vtable (0x14129f510) was found by scanning the image for the
  stored function pointer 0x141fb2820 (it has no direct callers, so it must be a
  vtable slot); slot +0x50 = 0x141fb2820 = listener notify (0x141f594e0, a loop
  over [this+0x241670] entries) + tail-call to the input builder 0x141fa6470.
- The load path itself: 0x141fa6470 (listener notify, an 11-byte anti-tamper
  self-check over a static range at 0x142fa94c0 - a DECOY, not the save hash - a
  trace) -> the DESERIALISER 0x1420741e0 -> per-section field loops via the
  field dispatcher 0x142406170 -> finish 0x14318c840 -> buffer management
  0x1424248c0 (returns a size/status). The deserialiser reads a "cache" at
  [ctx+0x390] ([[cache]] dword read back as a field), computes (end-start)/8
  over the THREE pointer-pair arrays ([ctx+0x40/0x48], [+0x68/0x70], [+0x88/0x90]
  = the three sections), calls the section reader 0x142405fe0, then ~7 header
  field reads + per-section loops.
- **Every field-read helper is cursor-only**: 0x142405fe0/0x142406170/
  0x142406040/0x1424060d0/0x142424830/0x1424248c0/0x141b802f0 (the string
  append) all do ensure-capacity (0x1423fb3a0: `cursor + n <= end` else a
  0x4000-aligned grow via 0x141b6d170 + memcpy + free 0x141b6d1d0) + memcpy
  (0x1430394e0, a `jmp [rip+...]` thunk whose slot resolves into MSVCR100.dll
  CRT memcpy) + a cursor write. **NO accumulator anywhere in the read path.**
- The WRITER side is mapped the same way: the save entry 0x1420b4b40 ->
  0x1420a17f0 (argument pack) -> the impl 0x142fdf5c0 (state dispatcher ->
  0x142fdf4c0 / 0x142fd7a40) -> the save-writer class: constructor 0x1420b4eb0
  (stores a MESSAGE TABLE at [obj+0], VA 0x1412bc320, holding type-hash
  0x19930522 entries + plaintext error strings - a diagnostic set, not a
  vtable), section writer 0x1420b5ac0 (writes the `[0][58][counter]` section
  entry into [obj+0xcf0], then drives the builder at [obj+0xd28] in a loop
  `while (state == 2) state = builder->vtable[0x58](&builder, &msgargs, buffer,
  size)`). The builder (ctor 0x142261e00, vtable 0x1412e0c48) slot +0x58 =
  0x142257cf0 -> 0x142257ba0 is an APPEND STATE MACHINE (strlen the argument,
  append to an internal string via 0x141b802f0, state 2 = continue) - i.e. the
  payload is assembled by a std::string-like builder, section by section, and
  the payload bytes ARE the string's bytes. No hash loop in the builder or the
  section writer either. A whole-live-image scan for callers of the lookup3
  hasher (0x142fbc960) found ZERO direct callers - so h00 is not lookup3.
- The file magic 0x33116f7f appears NOWHERE in the live image (0 byte hits, 0
  `mov r32, imm32` immediates, 0 obfuscated `mov+lea` pairs across all 95 MB)
  while the SECTION magic 0x83a89d0d exists exactly once (the deserialiser's
  `mov edx` at 0x14207422c). The header is therefore DERIVED from a loaded
  header, not built from constants - which explains the per-character constants
  (0x18, 0x3c), the generation counter in 0x20's high half and the save counter
  in 0x4c.

**The container layout (measured exactly):**
`0x000` 0x120 header (0xf0 = `[0x13][zone_off][58][58]`; 0x100 =
`[0x83a89d0d][0][0x7990]`) | `0x120` payload1 | `zone_off` the zone (256 B) |
`zone_off+0x100` the mirrored 0x100/0xf0 blocks (32 B) | payload2 (a
BYTE-IDENTICAL copy of payload1, then a 544-B tail repeating the zone) | EOF.
The double buffer is total - every edit must be applied to both copies.

**The zone is NOT content hashes - it is FLOATS (session 12 corrected session
10).** Each entry `16 44 | id u16 | 00 00 | cnt u32 | val u32`, some followed by
`sub-id u32 | sub-cnt u32 | f32`: ids 0x0f (4, 0), 0x10 (2) + sub f32 = the
session tick counter, 0x13 (2) + f32 = a per-save-family constant (~600.03),
0x16 (2) + f32 (~600.01), 0x19 (2) + f32 (~600.03), 0x1c (2, 0x1d), 0x1e (4, 0),
0x1f (2) + f32 = the companion counter, then a mirror of the header's 0xf0
block. The two varying counters tick by IDENTICAL deltas (+7.17/+7.40; +7.399887
for both in one pair) - playtime-like clocks - and the three ~600.0 values are
version/size stamps, constant per save family. Every hashlittle fit aimed at the
zone's two changing u32s was aiming at float bits.

**The empirical pairs (sessions 12-13):**

- Pair 1 (one 13-scrap pickup): property-table delta = ONE inserted record
  `[hash 0x305d10a7 = 13.0]` + two value changes (collected 1676->1689, wallet
  857->870); sizeA -976, sizeB +16, sizeC +89; h00 b8535c75 -> 529e02f8.
- Null-delta control (resume the same state, no gameplay change): **h00 STILL
  moves** (c6e51ff4 -> c46819ff). Complete diff = 16 clusters: h00, h20's low
  half, h50 (0x1e13 -> 0x3013), the two zone float counters, the global
  per-record value, and 4 single bytes in the inert middle - everything else
  byte-identical (the whole property table included).
- **The save IS deterministic**: two pause-menu saves 90 s apart with no state
  change produced BYTE-IDENTICAL files (h00 b48009aa both). So h00 is a pure
  function of the game state; the null-delta pair moved because it spanned a
  RESUME (the reload re-stamps the world).
- **A global value is embedded in EVERY node record** (at +4 of each 24-byte
  record): a per-LOAD stamp, generated at load time and written into every node
  record at save time (after3 141 -> save1 40 on resume; 40 -> 40 between two
  saves in one session; values seen: 1460, 573, 2247, 141, 40). The node records
  are consumed by the parse, so the stamp is covered by the hash.
- **Decisive test - the wallet IS hash-protected**: a clean same-size edit
  (wallet 870 -> 5000 in all 6 cached copies + collected 1689 -> 5819, h00 left
  stale) boots to "Verification error. Autosave slot 1 is corrupt. Will try to
  restore backup." - and the game DELETES the corrupt autosave (no backup
  restored, despite the message).

**The engine object is live-mapped** (the deserialiser's "ctx" fields belong to
it): the global at 0x1417F5F30 -> the engine (session-stable heap 0x8ed710e0),
vtable at 0x1412af388 (5 methods: 0x142086940 a dtor wrapper,
0x14207d4c0/0x142048780/0x14207d4d0/0x1420293e0), three section buffer pointer
pairs at +0x40/+0x68/+0x88, an IDENTITY at +0x350 (0xba82e07e, flips per resume:
b7bf3833 -> ba82e07e), a cached dword at +0x384 (0x63479cd6, stable across
loads), a cache object at +0x390 whose [[cache]] dword is read back as a
deserialiser field (a memoisation keyed on the identity).

**Route A (hash the live parsed buffers) is CLOSED (session 14):** a 25 ms poll
through a full resume shows the engine's three array pairs stay at 431 / 39 / 164
entries (3,448 / 312 / 1,312 B) the whole time and are rebuilt to the same sizes
on each resume - they are the FIELD REGISTRY (field definitions), not data
buffers; the deserialiser's data comes from the ctx, so hashing the engine's
buffers matches nothing (verified against h00=b48009aa). The raw autosave buffer
IS locatable (a heap scan for the file's own bytes finds exactly one copy at VA
0x19900da6, immediately preceded by the filename structure "...eSave01." - the
file object's read buffer), but the manager/ctx object is NOT findable by
signature (the +0xd18/+0xd30 self-pointer pattern matches a VEHICLE object; the
size==431616 field has 8 candidates, none the manager; a heap-wide scan for the
buffer pointer 0x19900da6 finds ZERO hits, and pointers into the buffer's zone
are only unrelated structures) - the parsed-section buffers are transient.

**The surviving model (every byte-level hypothesis is exhausted):**
h00 = a fold over the CANONICAL RE-SERIALISATION of the parsed object graph -
the parse consumes the header, the zone, the node records, the property table
([hash][f32]), the record stream and the scoutable table, and SKIPS the inert
middle (~0x113c7-0x2dcdb); the re-serialisation re-emits those fields
canonically. That is why no byte-range hash matches, why the inert middle passes,
why the node/property tables fail on any byte change, and why the hash moves on
resume (the per-load stamp) but not between two same-session saves.

**Negative results (so the next session does not repeat them):** h00 is not
hashlittle over the header's own fields, any contiguous file range, the
consumed-parts concatenation with a +-0x400 boundary grid around the inert
middle, or with header-field seeds; not crc32/crc32c/adler32/crc16 (all 65536
polynomials)/fletcher/17 custom families x ~20 ranges on 7-13 game-written
saves; the write-path stream helpers (0x142fe1db0/0x142fe1c00/0x142fe0950...) are
cursor-only; a whole-image scan found no callers of the hashlittle; and h00 is
not stored outside the file (all saves, the registry, AppData and the game
folder scanned).

## Sessions 15-17: the canonical stream decoded, the fold's shape pinned, the save writer delivered by the memory route, and the pivot

**THE SAVE WRITER WORKS WITHOUT THE FOLD (session 16, proven end-to-end).** Patch the ENGINE's LIVE property table by memory and let the game's own writer re-save: the file comes back with the patched values AND a game-computed valid h00. The table is a `{u32 hash, f32 value}` run in THREE identical copies (e.g. 0x826ea130 / 0x8271eb48 / 0x828ea050) holding the wallet hash 0x7f7d614c, collected 0x7ea839ed (stored POSITIVE), spent 0x9ece8bc5 (stored NEGATIVE) + ~30 more engine properties (flags, counters, stats, playtime, structure levels); wallet == collected + spent holds exactly in the live table. Find/set = `s16_wallet_patch.py`; trigger a save with fast travel (the game saves on triggers, NOT from the pause menu). Two saves written this way booted clean with fresh game-computed h00s. What does NOT stick: the wallet's RECORD-STREAM copy (`[1.0f][u32 42][u32 4][wallet f32]` records, 5 live copies) - the game re-derives it from its live wallet value every frame, so the garage/display wallet is set by playing (pickups), not by this setter; the SETTLED save values are the property-table ones. A user-driven external debugger was tried and failed (attaching the write-combined code region crashes; any detected debug attach exits the game).

**The canonical field stream is DECODED (session 15, from the live disassembly; base 0x140000000):**
- The load/verify chain's ctx is a WRITER: `+0x00` buffer base, `+0x08` capacity, `+0x10` cursor, `+0x18` a pointer to a {count, size} out-param descriptor, `+0x20` the write pointer (maintained across the 0x4000-aligned grows in the ensure-capacity helper 0x1423fb3a0), `+0x28` the last tag.
- The section reader 0x142405fe0 appends a 16-byte section record `[u64 magic 0x83a89d0d][8 bytes it never writes]` and increments the descriptor's count.
- The field dispatcher 0x142406170 -> 0x142406040 appends ONE field: `[u32 tag][u32 size]` then size payload bytes (memcpy); cursor += 8+size; it RETURNS the payload pointer. Cursor-only - no accumulator anywhere in the read path.
- 0x1420741e0 is a SERIALISER of the engine object (reads the engine's three pointer arrays): field 0 = 64 B of an UNINITIALISED stack local, field 1 = the identity (engine+0x350), field 2 = engine+0x358, field 3 = the section-1 count, field 4 = count2+count3, field 5 = the memo dword (0 unless the cache key at [engine+0x390]->+0x38 == the identity), field 6 = the cached dword at engine+0x384.
- Per section-1 entry: `[tag][4]` the dword at obj->[+0x10]+0x68, then 0x142038960(obj, ctx): `[tag][4]` obj+0x18, `[tag][1]` a flags byte from sub(+0x7a/0x78/0x77/0x76), `[tag][1]` sub+0x08, then per 48-byte element of the array at sub->[+0] (count at sub->[+8], stride 0x30): `[tag][4]` elem+0x20 and `[tag][1]` a flags byte from elem+0x29/elem+0x2a.
- Sections 2 and 3: per entry `[tag][8]` the qword at entry+0x38 and `[tag][1]` (entry+0x7e != 0). ONE running tag counter shared by the deserialiser and the per-entry handler, so the tags are globally sequential.
- The finaliser 0x1424248c0 aligns the cursor to 8, stores it as the descriptor's size, calls 0x142424830 (appends a count-entry POINTER INDEX at the buffer's end, sorts it via 0x141cd9290), reallocs to size+count*8 and returns the aligned size - so the canonical stream = the tagged fields + an index, the same shape as the save's own section format.

**The engine-state walk works (`s15_walk.py`):** reads the live engine (global 0x1417F5F30 -> the engine) and re-emits the fields: 31,115 B / 2877 fields. The walk MUST be taken AFTER A RESUME: at the MENU - even after the boot verification - the engine object's arrays are a fixed TEMPLATE, byte-identical for every autosave (all six known-h00 saves gave the same stream, identity 0xb7bf3833; the pre-parse state is 26,040 B / 2,471 fields with identity 0). After a RESUME the object carries the save's state: the identity flips b7bf3833 -> ba82e07e, engine+0x358 becomes 0x89fe... and ~40 bytes of per-entry field values change (56 differing bytes in total).

**The remaining emitters (enumerated, not yet walked):** after the section-3 loop, 0x141fa6470 runs a 16-function handler chain on the ctx in TWO groups - (a) rcx = &ctx: 0x14227f490 (emits `[tag 0][4]` a counter + `[tag 1][counter*8]` an index list, TWICE, over the registry array [reg+8..reg+0x10] with parity/flag tests on bytes +0x65/+0x66/+0x67), 0x14235f7f0, 0x141e0d0c0, 0x141d837b0, 0x141fe6f60, 0x1420b4300; (b) rcx = the SYS object ([fileobj/sys + 0x241628]), rdx = &ctx: 0x142c26880, 0x142413900, 0x141ed7930 (the biggest emitter, ~14 dispatches: walks THREE arrays at [sys+0x478..+0x480], [sys+0x498..+0x4a0], [sys+0x4b8..+0x4c0], each of 0x454-byte elements: one `[tag][4]` count field per array, then one per-element call 0x141ecb2f0), 0x143168360, 0x14243b680, 0x142002330, 0x1421d10b0, 0x142413f80, 0x1420395f0 - then its own loop over [registry+0x20..+0x28] (`[tag][8]` the qword at each 0xb8-stride entry+0xb4, with a tag counter RESTARTING at 0 - the tags are not globally sequential across the emitters). The SYS object (rcx for the second group) holds the save-dependent data and is TRANSIENT at the menu (scanned the whole heap: no live object with those array signatures; the file objects are all freed).

**Live capture is CLOSED (all routes tested and failed, sessions 15-16):** the game exits on any detected debug attach; DR-arming via SetThreadContext does not take effect from an external process (the readback never changes; the session-15 "exit on arm" was the tool's own DR7 write clobbering the game's in-use DR bits, not a breakpoint firing); a passive poll for the stream signature (894 heap passes in 12 min with LOAD GAME open, plus a full-boot and a resume poll) found zero live or freed copies; the crash dumps are minidumps with no heap. Do not retry these without a new idea - the stream must be reconstructed offline (the engine-state walk + the missing emitters).

**Negative fit (quantified, so it is not repeated):** hashlittle (initvals 0/deadbeef/33116f7f/83a89d0d/1/ffffffff/19930522) over the stream variants (whole / minus the section header / minus field 0 / payloads-only / tags+payloads) + crc32/adler32/fnv family/djb2/sdbm/oaat/murmur3 over the same + 7 per-field accumulator shapes - no match against the known h00 pairs. Closest: murmur3 over no_sec_hdr = b430c2a4 (target b48009aa).

**Session 17 decision (user-approved):** with the save writer delivered by the memory route (the property-table setter + game-computed h00), the offline fold is no longer required for the project's goals, and the work PIVOTS to the DLC's non-save gates: the `.tab` name hash (a SECOND hash family, still uncracked - 0/4000 for hashlittle across 6 name forms x 9 initvals, while the runtime name ids and the ADF roots are lookup3), which unlocks new-path loading for the repacker gate, then new mesh paths / world streaming / the compiler / FMOD. The five-pillar shipping build (gating, economy, convoy, AI, handling) remains intact and untouched.

## Sessions 19-22 (2026-12-01): the .tab name hash is CRACKED, the new-path read proven twice, and the DLC MOUNT GATE IS OPEN (the engine scans `dlc_win64`)

Session 19 cracked the record hash; sessions 20-22 closed the file-adding gate end to end and opened the distribution model. All findings are first-hand from the live process (base 0x140000000) plus boot differentials.

### The record hash (session 19) — the gate's first half
- A record's hash is **Jenkins lookup3 `hashlittle` over the path's BASENAME** (the file name without directories — `strchr(path,'/')` then `hashlittle`, code at 0x142fd71d0 tail-calling the hasher 0x142fbd230). VFS objects with version >= 2 at `[obj+0x16c]` use the FULL path (also lookup3).
- Verified offline: **4,978 of 4,978** raw records across all 44 archives match `hashlittle(basename)` of a real inner file name; re-verified live by the resolution. **New confirmation (session 22): all four DLC packs' installinfo records match `hashlittle('<packname>.dlcinstallinfo')`** — an independent, boot-relevant proof of the same rule.
- The resolution: the hasher feeds an inlined `std::lower_bound` binary search over the merged, per-archive-sorted 16-byte `(hash, x, b, c)` record arrays (game0's 299 records, game1's 139, ... found in the heap by scanning for a known hash + its c-size; the archive-index objects hold `[begin][end][end]` at a 0x60 stride).

### The new-path read (sessions 20-21)
- **Session 20 (the engine reference):** re-pointing `settings/player.bin`'s record (hash `hashlittle('player.bin')` = 0xbf628d77, game0 rec124) at a marker payload **crashes the boot** — the engine opened the record by its basename hash at boot and read our bytes. The read proof for engine references.
- **Session 21 (the boot-file map):** every `settings/*.bin` is a raw record opened by basename hash at boot — player.bin (game0 rec124), post_effects.bin (rec127, 5 edge_fade textures), roads.bin (rec125, 63 texture refs), voice_over_definitions.bin (game13 rec848, 34 dialogue refs), worlddecorations.bin (rec849, 9 model refs), factions/game_materials/useredges/weathersettings (game0 rec92-123), settings_core.bin (patch rec3250), world.bin (patch rec2286 — the world manifest, 115 plain path refs), memorylimits.bin (game13 rec839). These are the mod's natural "root" references.
- **Session 22's correction to session 21's second differential:** the post_effects edge_fade re-point is a **texture-registry lookup, not a file read** — a *byte-exact copy* of the vanilla `edge_fade_main_menu.ddsc` at a new name still blacks the menu. So the black-menu differential proves the registry lookup / the broken fade pass, not a read. The read proofs remain session 20's player.bin plus the boot-opened `settings/*.bin` files. Practical rule: to change a texture, **patch its existing record** (game13 rec51 for edge_fade_main_menu), never re-point a reference at a new name.
- **Liveness map (session 22):** only the engine's own boot-opened `settings/*.bin` resolve+read at boot; roads.bin's 63 texture refs, the bios.xlsc character textures and the world.bin refs are LAZY (a corrupt payload at either boots clean).

### The DLC pack model (sessions 17-18 mapped, session 22 PROVED)
- **The mount is a FOLDER SCAN.** The live heap carries the `dlc_win64\*.*` FindFirstFile wildcard; every subfolder of `dlc_win64/` with `game0.tab` + `game0.arc` + `comp.dat` is mounted at boot — **no registration, no Steam/DLC-ownership check, no config file**. Proven live: a new `dlc_win64/frtest/` auto-mounted (mount entries `dlc_win64\frtest`, the constructed `dlc/frtest/frtest_world.bin`, and a `VFSzlib_frtest` archive object all in the heap) and the game booted clean.
- **The pack's records merge into the engine's index.** The mount function (0x142fcf360 + twin 0x142fd3280) opens `%s/%s%d.tab` per mount entry and reads the 0x800 flat/grouped tabs (every DLC tab is the MAIN 16-byte layout — the "12-byte DLC table" of session 18 was a red herring). An authored record with a hash present in no vanilla tab appears **exactly once** in a 5.1 GB heap scan as a 16-byte `(hash,x,b,c)` record — the game parsed and merged our tab.
- **The installinfo format decoded:** a raw record (b == c) keyed `hashlittle('<name>.dlcinstallinfo')` with payload `"<name>\n<ver>\n0\n<n>\n<n>\n1\n"`. Pack content records are raw-deflate (b != c) like the main archives.
- **The engine opens `dlc/%s/%s_world.bin` per pack** — a pack is expected to ship its own world.bin (the additive world model). A pack without one boots clean (non-fatal).
- **Packs ADD; they do not override.** A pack record with the same hash as a vanilla record loses the resolution (the player.bin collision differential: the pack's record with hash 0xbf628d77 + a marker payload → clean boot, marker absent, no crash → the vanilla game0 record wins). So a new pack ships NEW files (any new path resolves through the merged index via the basename hash); to CHANGE an existing file you still patch its existing record.
- **The DLC enumeration's code map:** the enumeration worker at 0x14225fec0 (spawned by the "DLC Enumeration" profiler zone at 0x1422602d0), the per-pack processor at 0x14225fac0 (comp.dat check at 0x142257740 → installinfo read at 0x1422511b0 → append to the pack list at 0x14225f6c0), the pack-list clearing function at 0x14225fc40, the `dlc_` mount-name builder at 0x14225f350.

### Reference liveness (what resolves when — the "reference choice matters" law, extended)
| reference container | opened | refs resolved at |
|---|---|---|
| engine `settings/*.bin` | boot | boot (proven: player.bin crash) |
| post_effects edge_fade | boot | registry lookup, NOT a file read |
| roads.bin's 63 texture refs | boot | world/streaming load (lazy) |
| bios.xlsc GUI texture refs | boot | character textures lazy; the s17 crash was a missing-path null-deref |
| world.bin's 115 path refs | boot | world load, lazy beyond the test window |

### The practical recipes (as shipped in the toolbox)
- **Add a new file:** `newhash.py <path>` for the basename hash → append the payload at the pack's (or game0's) `.arc` end, 512-aligned (raw with b == c for the pack's installinfo-style records; raw-deflate with b = compressed / c = decompressed for content records) → append the 16-byte tab record → drop the folder in `dlc_win64/<name>/` (it auto-mounts) or append to game0's tab. Verify the mount with `s22_findrec.py` (a unique-hash 16-byte record in the heap).
- **Change an existing file:** patch its record's payload span + repoint the record's x/b/c (the proven shipping route: `mmx2_patch.py`, the sessions 2-6 pillars).

## Session 23 (2026-12-01): the texture pipeline is OPEN - an existing SARC entry's recolor RENDERS, a new SARC-inner file RESOLVES (the new-name gate falls), and the pack model's spine (every pack's rec0 = its world file)

### The texture route (the mod's art pipeline)
- The real texture data lives INSIDE game0 rec7's SARC. The same-named raw records
  elsewhere (e.g. game13 rec51 = `textures/edge_fade_main_menu.ddsc`) are DECOYS -
  the SARC's copy wins the path resolution. Differential on the menu background:
  recoloring the game13 raw record rendered NOTHING; recoloring the SARC's entry
  (the modified copy appended at the payload end + the entry's `off` re-pointed +
  the record relocated) turned the menu's fade overlay SOLID GREEN.
- So the texture-modding route is the SARC entry edit, and it RENDERS: extract the
  entry, modify the bytes, append at the payload end, re-point the entry's off,
  relocate the record (append the re-deflated payload + update the tab's x/b/c).

### The new-inner-name gate FALLS (session 17's parked sub-gate, overturned)
- A NEW inner file inside the SARC - appended at the payload end with its entry LAST
  (the offset-sorted order rule) - plus a re-pointed reference in a boot-opened
  container (`settings/post_effects.bin`'s `textures/edge_fade_main_menu.ddsc` ->
  a new same-length name) RESOLVED and RENDERED (the green menu). Session 17's
  "new inner names don't resolve" conclusion (tested before the tab hash was cracked,
  through a bios.xlsc reference) is overturned for this route.
- The mechanism behind it (a differential): the fade/texture resolution goes through
  the SARC-container's ENTRY INDEX (a texture map), not the raw tab index. A raw
  record in game0's tab carrying the new basename hash does NOT resolve (session 22's
  byte-exact-copy boot went black); a SARC entry with that name does (session 23's
  green).

### The pack model's spine + the pack content read (bounded)
- Every vanilla pack's rec0 IS its `<name>_world.bin` record -
  `hashlittle('<name>_world.bin')`, a compressed property container (ripper: 4327 ->
  45831 B; the hoodornaments: ~438 -> 1351 B; the rockstar pack is the exception with
  no world record). The engine builds `dlc/<name>/<name>_world.bin` per pack, so a
  pack ships its own world file as rec0 - the additive world model.
- The pack CONTENT read is NOT observed in the boot or world-load windows: a pack
  whose only record is a CORRUPT copy of its world file (a unique byte pattern)
  boots clean AND loads into a normal world; the in-world scan for the pattern found
  0 hits in 5.1 GB. The records merge into the engine's index (session 22's heap
  proof), but the world file's read needs the pack to be ACTIVE - an activation
  filter beyond the folder-scan mount (the vanilla packs are Steam-owned DLC; the
  static strings `dlcs` / `BIDLCInstalled` / `CIndexDLCsCallback` and the per-pack
  processor's comp.dat + installinfo checks at 0x142257740 / 0x1422511b0 are the
  mapped candidates).
- Consequently a pack's raw records cannot serve texture references (the SARC map
  wins) nor override engine-opened records (session 22's player.bin collision).

### The reference liveness map (extended)
| container | refs resolve through | window |
|---|---|---|
| post_effects edge_fade* | the SARC-container entries (the texture map) | boot (proven green) |
| bios.xlsc character textures | lazy | later |
| roads.bin's 63 texture refs | lazy | world load |
| the pack's `<name>_world.bin` | unactivated (no read observed) | - |
| the engine's settings/*.bin | the raw index, by basename hash | boot (proven) |

### Gotchas
- A texture's name can exist TWICE (a SARC entry and a raw tab record) - the SARC
  wins; patching the raw record is a silent no-op. Check the SARC entry list first
  (122 entries in game0 rec7 cover most game textures: edge_fade*, roads*,
  landscape*, atmosphere*, color_curves*, the GUI font texture, ...).
- The main menu's background is a live scene; the edge_fade textures are the menu's
  full-screen post-processing fade overlay - the right probe for a visible menu
  differential.
- The DLC world payload's size: a small property container (1-46 KB decompressed)
  keyed by `hashlittle('<pack>_world.bin')` as the pack tab's rec0.

## Session 24 (2026-12-01): the pack ACTIVATION filter found, the pack content read PROVEN (a new pack's world file is read at world load), and the in-game art source bounded

### The pack content read - PROVEN (the distribution model's last gate, closed)
- A new pack `dlc_win64/frworld2/` with (a) `comp.dat` = "deadbeef", (b) a vanilla-format
  installinfo record (`"<name>\n<ver>\n0\n<n>\n<n>\n1\n"`, raw, hash =
  `hashlittle('<name>.dlcinstallinfo')`) and (c) a CORRUPT copy of its per-pack world file
  (hash = `hashlittle('<name>_world.bin')`, a unique 19-byte pattern x 1017516 B) mounts
  (the folder scan) and its world file is READ AT WORLD LOAD: the live in-world scan for
  the pattern found 1819 hits over 5.1 GB.
- Session 23's null result is explained: that probe pack had NO installinfo record, so it
  never ACTIVATED and its content was never read.

### The activation filter's code map (all live, base 0x140000000)
- `0x142257810` = the per-pack ACTUATOR: comp.dat-check (`0x142257740`) -> installinfo-read
  (`0x1422511b0`) -> compare the result against the state's field at +0x8 -> set the active
  flag at +0xc on a match.
- `0x1422511b0` = the installinfo reader: opens `dlc/%s/%s.dlcinstallinfo` (RVA 0x12e1018)
  through the VFS (the scheme chosen between 0x1412576d0 and "compressed_archive"
  0x1412e1038 by the comp.dat flag), parses it (0x14238e040), reports errors through an
  import thunk's virtual call.
- `0x142257740` = the comp.dat path builder (`%s\comp.dat`, RVA 0x12e16a8) + an existence
  check (0x1429c98d0) -> a bool.
- The pack model, complete: a pack needs game0.tab + game0.arc + comp.dat + an installinfo
  record; its rec0 world file (the world manifest) is read at world load; its other records
  resolve by basename hash through the merged index. A pack ADDS; it never overrides.

### The in-game art source (a bounded negative, 4 boots)
- Recoloring the SARC's copies of `globalcolor_dif`, `landscape_sandcolor`, `sun_dif`,
  `lensflare_dif` (72,718 / 305,066 / 256 / 2,816 DXT blocks) renders NOTHING in-game; the
  sand's RAW record (game13 rec88) recolor renders nothing either. The menu's fade texture
  (the same SARC, the same route) DOES render (session 23's green).
- Those atmosphere/landscape texture names exist ONLY in game0 rec7's SARC (no other
  container, no other raw record) - decoy/unused copies for the world render. The world's
  colors come from the lighting/environment data (`global/environment_presets`, the
  daycycle cubemaps: game8 rec174 / game6 rec10 / game7 rec272 / rec191 hold the
  `skybox_*_small_dif` cubemaps, 5-70 MB) and the world-streamed landscape patches
  (`locations/aXX/landscape_locations/*.fl.mdic`).
- Practical rule: to change the WORLD's look, target the daycycle cubemaps (raw records,
  the streaming path) or the environment presets' color values; the SARC route is for
  immediate/GUI resources (the menu's fade, the GUI textures).

### Gotchas
- A mounted pack does not mean an ACTIVE pack: without a valid installinfo record the
  engine never reads the pack's content (a silent, graceful no-op).
- The launch wrapper can reuse an already-running game: always kill by exact PID and
  confirm a NEW pid on launch, or the boot tests stale state.
- DXT recolor: rewriting a block's 2 RGB565 color endpoints (the indices untouched) is a
  safe structural edit for both DXT1 (colors at +0) and DXT5 (colors at +8, after the
  alpha block); fully-neutral (r==b) textures need a tint, not a channel swap.

## Session 25 (2026-12-02): the in-game art source narrowed to the environment presets + the color-curve LUTs (the LUT recolor tool built; the in-game verification blocked - no user)

### The environment presets (the world's look, data-valued)
- `global/environment_presets.blo` = patch rec1196 (a raw record, 274452 -> 833340 B,
  an RTPC container - 'RTPC' magic, v1). It holds the day-cycle presets:
  `CEnvironmentPresetDayCycle`, `Csun_daycycle_core`/'Sun_Core',
  `Csun_daycycle_edgeflash`/'Sun_EdgeFlash', `Csun_daycycle_rainbow_red`,
  `CEnvironmentPresetLocal` + the `camera_light_color`/`camera_light_second_color`
  PropTracks (keyframed float tracks) and the references to the color-grading LUTs.
- This is a DATA-valued art source: the sun's color/height over the day, the camera
  lights, the per-preset grading LUT - recolorable through the shipped record route.

### The color-curve LUTs (32 SARC entries) + the recolor tool
- Every `textures/color_curves/*` entry in game0 rec7's SARC is an uncompressed 32-bit
  table whose payload is a FLAT pixel array (the header's 32x32 is only the base level;
  the data is 131072 B = a 32x32x32 or 256x128 LUT).
- `s25_lut.py` recolors any set of them in place (the SARC route: modified copies
  appended at the payload end + the entries' offs re-pointed + rec7 relocated) -
  swap/invert modes.

### Gotcha: the attract screen does NOT grade
- Recoloring 2, then ALL 32 LUTs (32 x 32768 pixels) leaves the attract key-art
  unchanged: the attract/press-start screen is a static, ungraded image. Any
  color-grading verification needs the world view (a drive) - plan sessions so a
  user is available for visual checks, or use boot-window crash/memory
  differentials that need no clicks.

### The RTPC day-cycle structure (started)
- The layout is a property tree: a type tag ('C...' class name), the instance name,
  the property block with 'PP' padding markers, and the PropTrack keys ([tag
  byte][f32 value] sequences, e.g. '00 00 80 3f' = 1.0f). Decoding the tag semantics
  and the track headers is needed before the color values can be shifted precisely.

## Session 26 (2026-12-02): the render-and-verify strand (gate 6) + the model format's first recon (.lod is text, .rbn is a descriptor, .rbs is the geometry bitstream)

### The render-and-verify pipeline (user-requested, essential for a DLC-sized expansion)
Physical assets (geometry, new land, models) need to be SEEN before and after they
ship, without a boot+drive per iteration. Three layers, in dependency order:
1. **The offline viewer** (the fast iteration loop): parse `.lod` -> `.rbn` -> `.rbs`
   + decode the referenced `.ddsc` textures (DXT1/5 + uncompressed, all numpy) ->
   render a turntable (a software rasterizer + Pillow). A preview of any game model
   in seconds; also the format documentation the compiler needs as its inverse.
2. **The in-game staging harness** (the user's "separate staging world"): a dedicated
   `dlc_win64/<name>/` pack using the PROVEN mount+activation route (the folder scan
   mounts any pack with game0.tab+game0.arc+comp.dat; the installinfo record activates
   it; its rec0 `<name>_world.bin` is read at world load) placing a spawn marker and
   the staged content - new lands added to the vanilla world manifest or a separate
   region. The player drives to the marker and sees it in the REAL engine (lighting,
   LODs, streaming) - the final verification, zero renderer work.
3. **The mesh compiler** (actual authoring): Blender/Python mesh ->
   `.rbs`/`.rbn`/`.lod`/`.ddsc` + landscape-patch authoring for new land.

### The model format's first recon
- The model stack is three files per LOD level, and two of three are already
  readable:
  - **`.lod`** - a plain TEXT manifest: the `.rbn` path, 4 switch distances (often
    "-"), and a float (e.g. 10.0). Trivial to parse and to author.
  - **`.rbn`** (`RBNDL` magic, v2) - the render-node descriptor: the model path, the
    referenced `.rbs` path, hashes, a bounding box (readable floats, e.g.
    0.786/7.185/2.663 for a lamp), an identity-ish matrix (1.0f runs) and a texture
    reference table (u32 counts + 'textures' paths).
  - **`.rbs`** (`RBSDL` magic, v2) - the geometry: the header carries the vertex and
    index counts (observed: 8 and 1235 = the vertex count, with
    (filesize-header)/1235 = 28.0 bytes per vertex) and then the BIT-PACKED vertex
    stream (the 0x7ffffd/0x00fcff7f patterns = quantized data) - the one real RE
    task, and the prerequisite for both the viewer and the compiler.
- The models do NOT live in game0 rec7's SARC (which holds only
  xlsc/xvmc/ddsc/bin/guistreamertexturelistc/relicsetc); e.g. game4 rec8371's SARC
  holds the prop models (`models/a00/props/lamps/fire/*_lod1.rbn`,
  `*_lod1ge0.rbs`, `*.lod`).

### Gotchas
- The .rbs header's 32x32 (or other) w/h can describe only the base level while the
  payload is a flat pixel array (the same pattern as the color-curve LUTs) - always
  cross-check the count/stride against the file size before trusting the header.
- A model's own SARC container is the resolution root for its .rbs (the same
  basename-hash rule as the raw records; the container's entries resolve, session
  23).
