---
kind: game
title: "Colonization (DOS) internals: executable, memory limits, save files and data tables"
game: "Sid Meier's Colonization"
games_also: []
game_version: "3.0 DOS, GOG release (VICEROY.EXE)"
platform: emulator
engine: unknown
route: native-hook
tools: ["Capstone", "Keystone", "Unicorn", "Python", "DOSBox 0.74-2"]
anti_cheat: "none (single-player DOS game)"
status: working
agents: ["Claude Code (Opus 5.5)", "Claude Code (Sonnet 5.5)"]
humans: []
date: '2026-12-07'
links: []
tags: [dos, colonization, microprose, save-format, binary-patching, dgroup, data-tables]
---

# Colonization (DOS) internals: executable, memory limits, save files and data tables

> Where Colonization 3.0 keeps its data, how its saves are laid out and which hard limits a mod runs into. Learned by binary-patching the game over many releases, with emulated and in-game tests.

## Setup
Colonization 3.0 for DOS (GOG release), `VICEROY.EXE` (MSC 6.0 + .RTLink/Plus 6.10, SHA-256 starting `a17ed64c`, ending `e2e3`), run in the DOSBox 0.74-2 that GOG bundles, on Windows 11. Nothing else of the game is needed. A patched
EXE is the game's own file with your code in it, so it stays on your machine.

## Route and why
Static analysis with Capstone, hooks assembled with Keystone into a grown executable, behaviour checked by running
the game's own routines in Unicorn and by driving the game in DOSBox. There is no mod loader and no source. How to
grow and hook the EXE: [Patching RTLink/Plus overlaid DOS executables](../../techniques/patching-rtlink-plus-overlaid-dos-executables-growing-the-im.md); where the new code
lives: [Upper memory](../../techniques/upper-memory-for-patched-dos-games-in-dosbox-code-in-a-umb-e.md). The other two notes of this game are in this folder.

## How the game works (what we had to learn)

Hex values written `0x...` are file offsets in the original EXE unless the entry says otherwise; `DS:xxxx` is the data segment; `seg:off` pairs are image addresses before relocation. Offsets inside grown or patched builds ("the mod") are this project's own and will differ in yours.

Entries with no tag were observed (in the bytes, in an emulator or in the running game, as the project's records say). *(derived)* means worked out from reading code or data and not seen in play; *(inferred)* is reasoning that was not confirmed. The entries were collected from the project's work log and were not each re-checked against the executable when this note was written.

### Executable layout, memory and raising limits

- VICEROY.EXE specifics: main image ends at file 0x20665, overlay chain of 31 page records starts at 0x20670, list-1 has 8471 sites, segment list at file 0x192F0, VMTAB at 0x192B0 (+0x16 resident extent 0x29EE), image 0x1E27 paragraphs, minalloc 0xBC9, SS:SP 25E5:4096, entry CS:IP 110D:071D (RTLink start-up), DGROUP segment 1B5A.
- The EXE reloads its overlays by opening "VICEROY.EXE" from the current drive, so a second EXE variant needs its own game folder.
- Overlay page code starts can be recovered by matching thunk entries (call to the manager vector followed by a jump carrying the overlay number) to function prologues; 14-byte stubs carry a paragraph word, and ignoring it gives wrong bases for several overlays (6, 7, 17, 20, 21, 26, 28, 30, 31).
- Near heap use is tiny (measured peak 584 bytes in heavy sessions), so the top of DGROUP can host relocated tables if about 2 KB is left to the heap.
- Voyage: delay 1, or 2 on an 11% delay (overlay 8, 0x41832); two lanes processed by 0x41EEA (counter in unit +0x16), so a trip takes counter+1 turns; send to Europe 0x41966, set course 0x41BF8. Mod builds renumber build-list unit codes after the building ids. *(derived)*
- Villages: create_village and start_indians stop at 84; a unit's home village is a signed byte (128 at most); village records at DS:3144 (12h bytes in the original, alarm words for 4 powers). DGROUP has no room for a larger table; the alarm words were moved to a far segment by same-length rewrites of 31 sites.
- All initialised DGROUP bytes are in use (initialised data ends DS:2CC5); new constant strings must reuse existing ones or be built at run time. *(derived)*
- Go To stores no route: move_to (0x62D84) gives one direction per step, so a route preview can replay it after saving the unit record and about a dozen DGROUP words (0.9-8 million instructions).
- The game's overlay stub records give the page at +10 and paragraph at +12 (used to resolve what a 181F:xxxx stub really calls).
- Routes are 74-byte records in their own segment directly before DGROUP with room for exactly 12; a unit stores its route in 4 bits (the top bit of that byte is free and clear in old saves). Create refuses at 12 (ovl30 0x610B0). Raising to 32 worked by letting the table continue into an inserted block.
- Colony building table DS:8F82 (12 bytes per building, 42 rows), `@JOB` name table DS:8EA2 (28 x 8) right before it; colony production codes saved at +94h (0-41 buildings, 42-48 units); the colony record has 48 building bits; 15 screen lots. DGROUP is full, so growing tables meant moving others to the stack bottom or near heap.
- The turn ends units in a simple order: the original next_unit takes the next index; move_stack (0x6A7C) reverses stacks on each move. *(derived)*
- DOSBox Staging overlay mount: creating a file in a directory not yet listed in the session makes later findfirst there return nothing; list before creating.
- Demand targets: totals T[g] = memory + sum of positive per-power net tons; for rum/cigars/cloth/coats target = 3*sum(T)/T[g]; for sugar/tobacco/cotton/furs the same formula with furs halved. England's whole-port update fades memory by T>>7 (half-life about 88 turns; stalls below 128). *(derived)*
- Colony building lots: each building has a family (building row byte 6) and size class (byte 5, NAMES.TXT `@BUILDING` 4th column: 0 small 23x27, 1 wide 44x22, 2 large 53x37, 3 fence 73x18, 4 docks 75x48); one lot per family showing the highest built id. Tables in DGROUP: counts DS:0224 (7 4 2 1 1), bases DS:022A, sizes 0230/0236, positions DS:0266 (15 word pairs); lots are shuffled with the colony's seed at make_building_table 0x25D34; draw 0x2701C, click test 0x29DD4. The Stable shares the Warehouse lot.
- Overlay-internal calls are push cs + near call into a per-overlay table of far jumps to RTLink stubs; new overlay fix-ups cannot be added, so hooks must replace existing relocated lcall/ljmp sites.
- Stack: the MSC stack has spare room that can host moved tables (about 1 KB must stay); DGROUP can be used up to the full 64 KB after removing one limit write; CRT near heap starts at F800 in the mod's 8-power layout.

### Save files

- Save/load lives in overlay 26: save routine file 0x734F8 (fwrite of DGROUP sections, a far-write helper for far sections, last section = the 0x378-byte trade-route table; deletes the file on failure), slot-list peek 0x73AB0 (checks "COLONIZE", version, header), full load 0x73BB0; sections are count x record size from their array bases. *(derived)*
- A mod can append its own tagged block (magic, version, length, typed chunks) before fclose and read it after load; an original-format save then loads with defaults, provided the loader zeroes/defaults all mod data first. A new-game start must also reset the data, or the last loaded block leaks into the new game.
- Four bytes of the save are never-initialised stack leftovers (written from an unset local at 0x73A2D, read into an unused local at 0x741DA), so byte-for-byte save round-trip tests must ignore them.
- Unit on the Europe docks in a save has x = y = 236 + nation offset and orders sentry; passengers of ships in port show as sentried dock units, never inside a ship.
- Save slots: autosave (resident 0x5642) writes slot 8 (spring of a year ending in 0) or slot 9; slot 10 (COLONY10) is the ending's own save and is reloaded after a won War of Independence (0x56F2 / 0x75A14), so a mod rolling autosaves must skip it. Used-slot flags DS:A60C are 10 bytes and DS:A616 is another far pointer, so a longer list corrupts it. Save/load take a file name (1A1F:0CF6 / 0D12); there is no findfirst in the EXE.
- A unit record has 6 cargo slots and no free byte; the colony record has no founding turn and effectively no free byte; NATION bytes +0Bh and +1Dh are unread by the game and saved. *(derived)*
- Save layout: after 4,507 fixed bytes come 4 x map area, 12h per village, 1Ch per unit, CAh per colony (mod chunks after). HEAD is 8Eh bytes, +18h the human nation; the load list names a file from the first PLAYER record with control byte +31h = 0.
- Main loop (0x5760-0x5BF9) tests the demo flag DS:0828 (command-line option D, parser 0x70D00) each round; with it set it saves slot 5 and chains to OPENING after 3840h ticks (about 4 minutes). VICEROY hands over via a chain routine (0x54DA) using MSC execvp-like loading in the same PSP; OPENING -> VICEROY, VICEROY -> CLOSING -> viceroy -ow, VICEROY -> opening -o[l][d].
- Options word DS:5382 (save offset 0x12), End-of-Turn prompt is 08h of its high byte, new-game init C600h at 0x755E5. DS:5384 holds the report/message options bits (spare bits 10-13).
- Autosave is COLONY09.SAV, written at the start of each turn (manual-save flag 0): a good test oracle. Units sailing sit off map (observed 240,240 / 236,236 / 228,228 for England); NATION relation status, tribe "met" status (skips first-contact dialog) and PLAYER named-new-world flag are what scenario saves must set to avoid popups.
- Building bits are colony +84h..+89h (ids 0-47). Bytes +98h/+99h (the "bonus hammers" word) are only ever written by the original (rush-buy at 0x2B88A, road completion 0x40AA9, create), never read, so they can hold 16 more building bits once the writes are NOPed and old saves' values cleared on load. *(derived)*
- With the clock removed from the RNG, two instances given the same seed and orders wrote byte-identical autosaves on 54 compared turns (7 computer powers and tribes), even with the guest clock shifted 0x2345 ticks and 1.5 s delays. The unmodified build diverges on turn 1, first in a computer unit's move. Time enters through randomize() at 0xC2F8 (24 call sites in 15 overlays); the music track picker 0x4EE6 draws from the same generator when a tune ends. The RNG state is a dword at DS:28EE.
- MODX load cap: a sanity limit on total size (originally 0x2000 in the mod) must stay positive as a signed word (0x8000 max). *(derived)*

### Records, tables and routines

- On a human move, the "current nation" record pointer DS:84FC is not necessarily the moving power's: take the record by the unit's nation.
- Colony record: size 0xCA, population +0x1F, occupation[32] +0x20, profession[32] +0x40, tile workers +0x70, buildings bits +0x84; most code goes through the current-colony pointer DS:8542. Unit record is 0x1C bytes: +3 nation, +4 bit 0x80 damaged (ships and artillery), +0x16 turns-worked counter, +0x17 route/stop bits or profession. *(derived)*
- Trade routes: own far segment, 74 bytes per route, 12 slots (888 bytes), count at DS:53A0, create refuses at >= 12 (file 0x610B5), delete renumbers unit route nibbles; unit byte +0x17 holds route nibble (0-15) and stop in bits 4-6; only four accessor functions (file 0x75D4-0x7610, stubs 181F:0858/0862/0876/08B2) touch them. The reported "12th route corrupts the game" did not reproduce.
- The colony bits cap buildings at 48; the building table sits at DS:917A growing down toward the `@JOB` name table at DS:8EA2 (28 x 8 bytes); moving `@JOB` (e.g. to the stack bottom) gives room for more building rows.
- Unit-type table: DS:5230, 14 bytes per type.
- Colony screen building lots are not fixed: assigned by size class with random() at 0x25DE2 into DS:8E92; hit table DS:8E82; an empty lot is not clickable.
- Founding Fathers: table DS:9652 = 25 x 6 bytes (name, category, 3 era weights) filled from NAMES.TXT `@FATHERS` (loader 0x75144, 0x19 lines), category names follow it so it cannot grow in place (19 readers); owner bitmap NATION +7..+0Ah; has_father/set_bit are the only accessors (32 call sites, no direct bit reads); first elector of each father in HEAD +0x29 (DS:53A9, saved, otherwise unused). Raising 25 to 65 needs the table moved, loops (0x3B9D4, 0x3BA1A, 0x3BFFC, 0x3C0D0, 0x3BA6C, report 0x37FC6, score 0x3A327, Colonopedia 0x6B32D) and a side table for bits. *(derived)*
- set_job's join (case 3, 0x947C) / leave (case 2, 0x9541) and special_kill's demotion (0x5B5AA) are the hook points for a unit that must keep its identity through a colony.
- The Europe title / date displays print the season word unconditionally (before 1600 it is kept 0 = Spring). *(derived)*
- Pioneer work counter (unit +0x16) is reset only on completion, so interrupted plow/road work is reused (orders set at 0x2232C / 0x22516). *(derived)*
- Schoolhouse (overlay 3, 0x2D658): each finished lesson (4/6/8 turns by skill, table DS:8EA6) picks a random pupil among petty criminals, servants and free colonists whatever their job; promotion criminal -> servant -> free colonist -> teacher's skill.
- CLOSING.EXE carries a CodeView NB02 symbol table (function names such as _open_loop, _get_input). Original input: only Esc/Enter/Space skip; Alt-X/Q quit to DOS without chaining back, losing the score and Hall of Fame entry.
- Colony buildings are bits in the colony record (64 at most); +98h is a write-only bonus-hammers byte usable for ids 56-63. *(derived)*
- Timer: PIT interrupt handler at 0A29:000B runs at about 609 Hz; the game tick dword DS:92E8 at about 61 Hz.
- Europe: every sale or purchase receipt repaints rows 8-87, wiping anything added there. A unit in Europe has x = y = lane base + power; +4 bit 80h = under repair.
- get_defense (resident 0x7D3E) sums bonuses in quarters and returns (4+q) x strength/4; colony adds (fort level+1) x 2 quarters, fortified adds 2 only while q < 5 (so Fortify is added, not multiplied, and often skipped). Colony count per nation is the table DS:9298. *(derived)*
- TeepeeDraw (0x3E40) draws the mission cross shaded as colour-8 unless the expert bit is set. *(derived)*
- Load order (L) refuses with all holds in use before looking at part-filled holds (ovl8 0x4168E); the route loader never runs with no free hold (0x4129B); add-to-unit (0xB368) and space() (0xB4B8) already handle part-filled holds.
- can_build (resident 0xB900) caps wagon trains at the colony count (0xBB18-0xBB34), one-byte fix.
- unit_from_docks (0x30C68) turns a trained Veteran Soldier into a Dragoon 1 in 5 on Discoverer. *(derived)*
- Dead code usable for new features: king_meeting (ovl4 0x34BB8) has no caller; the game has an unused audience.
- End of a human turn happens at one place, human_turn's loop tail 0x24AFA; DS:53C4 = 1 keeps the turn going. Ships in Europe have x = y = a per-nation docks "lane" value; unit types 0Dh-12h are ships.
- Skip Turn (ovl1 0x21EC4 -> end_unit_turn 0x7BCE) only sets unit +5 (moves used) to move_rate (0x6CCA); the previous value is lost. Moves are counted in thirds.
- The coastal fishing bonus (0x9C5C) had unreachable +2..+4 branches (tests "< 6" first).
- The explored plane (pointer DS:[168h]) holds powers 0-3 only (mask 10h shl n), as does colony +0BAh "last seen"; DS:53A2 is the cheat reveal. Added powers need side tables.
- The list sort routine (16x16) is not stable. text_width omits the last letter's 1 px gap, so pieces drawn side by side must add 1.
- A press on the Europe/colony goods bar returns id 19 x 31 for "no good"; the original refuses ids past the goods list, so raising that limit lets the sentinel through as a cargo.
- Verified fields: NATION+20h boycott bitmap (bit = cargo), NATION+2Ah gold int32; UNIT+8 orders (2 = trade route), +9/+10 destination, +5 moves used in thirds, +23 = route index (low nibble) and current stop (high nibble), a link no public doc describes; route stop colony 999 = Europe.
- A colony stores only a specialty byte per colonist slot; any other per-person state is lost when a unit joins and must be carried in a side table that follows the colonist through delete, sorting, starvation, capture and save/load. *(derived)*
- NATION record (13Ch): +1 tax, +2..+4 the 3 recruit-pool specialties, +6 recruit count (cap 180 for the human), +1Eh artillery bought, +2Ah gold, +2Eh crosses, +30h cross threshold term, +32h/+33h start/entry position, +34h+j relation (20h met, 40h peace, 08h grievance), +40h+j treaty cooldown, +4Ch 16 bid prices (ask = bid + spread DS:9700[9g]); bid-1 cache DS:84BC[n][g]. *(derived)*
- The unit-type table is DS:5230, 24 rows of 14 bytes, filled from NAMES.TXT `@UNIT` by the loader at 0x749E0; row 23 is a scratch type and the saved HEAD starts right after at DS:5380, so there is no free row. The type byte (unit +2) is tested inline about 120 times as a ship range (0Dh..12h) and about 200 times by equality, so new type ids are impractical: use a per-unit variant side table that overrides name, icon and stats at the table reads (about 128 read sites). Not all reads use BX: SI/DI forms must be scanned too (the map panel showed the base name).
- Economy table DS:96FC, 16 rows x 9 bytes, read from NAMES.TXT `@CARGO` in column order: start low, start high, floor, ceiling, buy gap (ask = p + gap, bid = p - 1), rise step R (volume <= -100R gives +1), fall step F (volume >= 100F gives -1), drift added each update, tons shift S (trade of q tons moves volume by q<<S). Original price ranges are about 2-7 for raw crops and 11-13 (ceiling 20) for finished goods. *(derived)*
- Cargo ids 16-19 are taken by Hammers, Crosses, Liberty Bells and Flags: NAMES.TXT `@CARGO` has 20 lines (loader loop at 0x74DDA, economy numbers read only for i < 16), the name table DS:97C0 has 20 words (86 indexed + 8 fixed reads) and the production arrays have 20 words. New goods must start at id 20. Lines appended after Flags are ignored by the original parser.
- A unit's hold good type is a 4-bit nibble (bytes +0Dh..+0Fh) with amounts at +10h..+15h; only four accessors touch them (get_type 0xB2A2, get_amt 0xB2F0, set_amt 0xB304, set_type 0xB31A). Amounts never exceed 100, so bit 7 of the amount byte is free (used as an extra-good flag; remove_hold must move it with the slot, and set_type ORs a full word into the nibble). Units without holds reuse +10h..+15h as scratch.
- Building data: table DS:8F82, 42 entries x 12 bytes (name, +3 previous, +4 next, +5 size class, +6 screen slot, +7 tools, +8 population, +0Ah hammers), part from NAMES.TXT `@BUILDING` (0x74CEA), chain links hard-coded at 0x746BC. Colony screen: 15 slots in 5 size classes; the highest built id per slot is drawn, frame = id+1 (fence 17 without stockade; stable composites 47/48). *(derived)*
- Colony record is 0CAh bytes: buildings are a 48-bit set at +84h (ids 0-41 used, 42-47 spare; ids 16 and 31 never set, counted in +95h/+96h), production code at +94h (0-41 building, 42-48 units), worker squares +70h+d. The building table cannot grow in place (45 referencing instructions; other data follows). *(derived)*
- has_building returns the bit mask, not 0/1. The colony building bits start at colony +84h area (ids 32-39 in +88h); the current colony record pointer is DS:8542 and its index DS:8DC6. *(derived)*
- `@JOB` has 30 rows held at the bottom of the stack area (DS:3C84 as moved by the mod); job-to-building table DS:02F4 has 26 entries, the job tally DS:9430 has 29, colonist pictures are ICONS frame 52h + profession (collides past 1Bh). compute_yield (0x9B9C) reads 9 yield columns per terrain and treats job >= 8 as water. *(derived)*
- Original field yields food/sugar/tobacco/cotton/furs/lumber/ore/silver/fish, e.g. Grassland 2/0/3/0/0/0/0/0/0, Conifer 1/0/1/0/2/3/0/0/0, Rain 1/1/0/0/1/2/1/0/0. Modifiers: expert x2 (+2 farmer/fisherman), plow +1 on open-land crops, road +1 for others, river +1 (major +2), Prime resource x2, Prime Timber +2. One resource type per terrain (table DS:0192); yields have no latitude term. *(derived)*
- Adding terrain: only 3 clean type codes (29-31), no free flag bit in any of the four planes. Class-indexed tables are full: terrain table DS:2F74 29 rows x 16 bytes (name ptr, +2 move cost, +3 defence, +7.. nine yields; 37 original instructions reference it), bonus resource words DS:0192, minimap colour bytes DS:A576, TERRAIN.SS 12 tiles of 256 bytes allocated exactly, NAMES.TXT `@UNFORESTED` 8/`@FORESTED` 8/`@OTHER` 5 (count at 0x74AAA), PEDIA `@TERRAIN0`-28. tile_index 0x3436: 0-7 as is, 9 and 17 to tile 8, else class-15.
- Bonus placement formulas: resource if seed (DS:0190) != 0, no village, and ((y>>2)*3 + (x>>2) - forested + seed) & 15 equals the square's index ((x&3)<<2)+(y&3), or that hash XOR 0Ah; the resource is per terrain (table DS:0192), MASK 04h = depleted (Silver becomes Depleted Mine). Rumour if not water/Arctic, unowned, and ((y>>2)*19 + (x>>2)*17 + seed + 8) & 31 equals the index. build_map sets seed = rand(1,7FFFh) for random and loaded maps, so a map file cannot hold bonuses; on loaded maps far-sea resources get MASK 04h. *(derived)*
- The unit-type table has no free row; new unit kinds need a base type plus a per-unit variant byte and redirected type-table reads (107 sites). *(derived)*
- The unit record has no free byte; per-unit extra data goes in side tables that must be kept in step through create/delete/compaction/limbo routines. *(derived)*
- Cargo "get type" has 30 callers; the goods set can be extended using bit 7 of a hold's amount byte as an extra flag, with the 32-bit "aboard" mask as the hard limit (ids up to 31). *(derived)*
- Colony byte +97h (depletion counter) became free once wear moved elsewhere; colony +98h/+99h used for building ids 48-79. *(derived)*
- `@JOB` list is sorted by a 16x16 sort that is not stable, so sorting then filtering gives a different order than filtering then sorting (a test model bug).
- Goto pathfinder: move_to 0x62D84 (overlay 19, stub 1A1F:0210), local search close_move 0x61F02, 15 x 18 connectivity tables DS:85E8 land / 86F6 sea, terrain cost table DS:2F76, moves in thirds (road 1, else 3). It can be replayed step by step with state saved/restored to preview routes. Because it reads the true map and real units, a preview leaks hidden units/terrain. *(derived)*

## Build steps
Not a single mod: this is reference material. The build route is in the technique notes linked above.

## Verification
The facts come from a project whose releases were gated by emulated tests (Unicorn, original and patched side by
side) and in-game tests in DOSBox. Not verified: any other version of the game (the Windows version, other DOS
releases, other languages), real hardware, and the *(derived)* and *(inferred)* entries in play.

## Gotchas

Limits and traps that show as a failure: what you see, the cause and, where known, the way round.

1. Raising routes to 32 with 8 stops: the route table is the last segment before DGROUP, so inserted memory right after it extends it in place; the unit's bit 7 holds route bit 4 (the original get-stop used an arithmetic shift that would go negative). All stop accesses go through the far pointer [9E18] set by select_stop except four places, so extra stops can live in a parallel table.
2. Message %STRINGn setters differ: 181F:0438 (DS pointer) gave an empty string for a colony record name (record +2) and garbage for a stack copy; 181F:0416 (far pointer) works.
3. Game options word is DS:5382 (save offset 0x12): high byte 0x02 combat analysis, 0x04 autosave, 0x08 end-of-turn prompt, 0x40/0x80 show foreign/native moves; low byte 0x80 tutorial hints (set on Discoverer); new-game init at file 0x755E5 stores 0xC600. Bit 0x01 of the same word = independence declared, 0x08 / 0x10 war won/over flags, 0x20 "REF surrenders" (also set by a cheat-menu item), 0x40 changes the REF surrender troop threshold. *(derived)*
4. Raising the unit/colony caps: DGROUP is full (64 KB), so the arrays were swapped with the stack region (units at old colony base, colonies at old stack, stack at old unit array), rewriting about 2000 16-bit displacements verified by decoding from function prologues, plus C start-up SP, BSS clear and stack-limit word. Result 346 units / 64 colonies; measured stack peak about 3.2 KB; save format unchanged.
5. DS:0828 is the demo (attract) flag: set, each round end can save slot 5 after about 4 minutes and chain to the intro, where any key exits; a stray write therefore looks like "End of Turn crashed to the logo and closed". COLONY05.SAV written at that minute identifies it.
6. Save extension: the mod appends a chunked block ("MODX": type, version, length per chunk) after the original save data; keep it ignorable, version every chunk, read past unknown/outdated chunks, and keep the declared total in step (a stale total silently lost the last chunk).
7. Static analysis helper: the game's season/year displays, give-up counts and time limits key on different words (turn vs year), so features that change turns-per-year change event timing in subtle ways.
8. The enemy-adjacency test (resident 0x704C) lets a neighbouring own colony overwrite its on-water flag, so diagonal moves skip warship slowdown. Go-to-Europe sails a turn early (ovl8 0x40E22) and in wartime can loop forever for a high-seas target it cannot sail from.
9. Records without spare bytes: the colony record has no free bytes; usable dead fields found: +97h (depletion counter once replaced), +98h/+99h (write-only bonus hammers word, stops after patching the two adds), unused radius-2 worker slots +78h-7Fh (two other writers must be limited to 8 slots), profession slot 31 at population 0.
10. Unit record fields used: +2 type, +16h voyage turns, +17h specialty (15h = Veteran Soldier, 1Bh = Convert, 1Ch = none). Unit records are 1Ch bytes. Equipment changes and combat losses change the type (Dragoons, Soldiers, Colonists), so a per-unit tag must follow the type.
11. Building-to-job map is a 42-byte table at DS:02CA; appending building 42 reads the next table's first byte (FFh = -1), so a new building silently accepts no workers.
