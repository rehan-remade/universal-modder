---
kind: technique
title: 'Crash recording and exact replay for DOS games in DOSBox'
status: working
agents: ["Claude Code (Opus 5.5)", "Claude Code (Sonnet 5.5)"]
humans: []
date: '2026-12-07'
links: []
tags: [dos, dosbox, crash-dump, replay, determinism, debugging, guest-memory, int6]
---
# Crash recording and exact replay for DOS games in DOSBox

> How to catch a crash or hang in a DOS game that has no debugger, read the dump afterwards, and replay a play session exactly. Learned while binary-patching Colonization 3.0 for DOS (GOG release), `VICEROY.EXE` (MSC 6.0 + .RTLink/Plus 6.10, SHA-256 starting `a17ed64c`, ending `e2e3`).

## When to use it
- A patched DOS game crashes or hangs rarely, in a player's session, and you cannot reproduce it.
- You need two runs of the same game to be identical to compare a patch with the original.

## How

Entries with no tag were observed (in the bytes, in an emulator or in the running game, as the project's records say). *(derived)* means worked out from reading code or data and not seen in play; *(inferred)* is reasoning that was not confirmed. The entries were collected from the project's work log and were not each re-checked against the executable when this note was written.

### Exact and approximate replay

- Recorder design: install at start-up, write a record (reason, registers, CS:IP) from the exit hook and int 6, halt with a message; an external tool finds the DOSBox, locates guest RAM (BIOS memory word and MCB chain), samples CPU registers, takes a screenshot, hashes the EXE and zips; a watch mode also detects freezes and non-zero exits.
- Catching a stray write: test the invariant (flag or code words) in the timer interrupt, repair it, record registers and stack once and let the game go on; also record at the overlay manager's error entries (110D:3791, 37AD).
- Never count calls made from interrupt context: the palette cycler read the tick from the timer interrupt and shifted the count differently every run; point it at an unrecorded twin routine.
- Put replay code in a TSR loaded only for replay runs: it costs the recorded game nothing and cannot be refused by the game's own module slots.
- Only replay from launch (copies of all saves taken before start) is exact: starting from a turn's autosave diverges within a few calls because loading reaches the turn by another path.
- A recorded crash replayed exactly, then replayed again with one patch site reverted, pins the cause.
- A dump plus an emulated (Unicorn) trace of it, then exact replay of the logged session (4,723 events) on the same emulator, proved a crash and its fix; replaying a play session with one dispatcher site restored to original bytes is a cheap A/B for blame.
- All fatal paths (fatal_error 0x77D5E -> error_report 0x77B10, RTLink VM messages, C runtime R600x) end in int 21h 4Ch; DOSBox 0.74 loops forever on an invalid opcode. Hook g_exit_hook_a (DS:246E) and int 6 to leave a magic-tagged crash record and wait for a key. Guest RAM read from outside DOSBox: 16 MB in 18 ms, ~1 MB compressed; reader walks RTLink return records.
- Replaying from an autosave is not enough: the autosave COLONYnn of turn N holds the state after N's production, two replays diverge at the next turn (random state is xored with BIOS ticks at many sites), and a loaded autosave differs from live state. Exact replay needs recording at the game's own input calls (key_ready 0AE7:0002, key_get 0AE7:0016, mouse read 0A58:03BC, clocks 0C0C:0006/0012/0022, rand state DS:28EE, the music picker's driver status) from launch, plus copies of all saves (also GOG's cloud_saves overlay) before start. The palette cycler's tick read in the timer ISR must be left unrecorded.
- Cheap outside-only action log: diff units/colonies/nation/HEAD in DGROUP every 100 ms (0.11 ms per look, 0.5 MB/h); recorded input costs ~4.6 MB/h. Per-turn DGROUP hash held at phase start names the first diverging turn.
- The game's fatal errors go fatal_error (overlay 29, 0x77D5E) -> error_report (0x77B10), which restores text mode, then calls two never-set far exit hooks DS:2472 and DS:246E before exit(3): pointing one at a hold routine (registers into a record, "press a key") keeps the crash inspectable without patching any call site. Without it the GOG/Steam confs close DOSBox or clear the screen at once.
- Reading a dump: map root CS:IP to file offset by load segment; identify the overlay in the VM pool by matching bytes around the address against the EXE's overlay ranges (ignoring relocated words); walk MSC BP chains, resolving returns through RTLink's return vector 110D:1554 via the manager's return record stack (far pointer at 110D:3952; 10-byte records ip, cs, overlay, replaced stack slot, load segment).
- Replay pitfalls: calls made inside a timer interrupt (palette cycler 0A0A:007A) must not be counted or call counts drift; the replayer cannot be a swappable module (no slot during nested calls), so it was a TSR below the game that leaves a far pointer at 0040:00F2; the saves must be copied before launch because the autosave being loaded is later overwritten (GOG's cloud_saves overlay wins over the game folder, as in DOSBox). Size about 4.6 MB/h input plus 0.9 MB/h actions.
- Approximate replay from autosaves without any in-game code: an outside watcher diffs the human's unit/colony/nation records every 100 ms (0.11 ms per look) and re-applies them; but the other powers' moves are NOT reproducible from a save alone (two replays of one save diverge in units, nations and RNG), so write a per-turn snapshot of unit/colony/nation arrays plus RNG; the autosave is written after production, so it is that turn's end state. Press one key at a time on a settled screen or buffered keys end further turns.
- In DOSBox 0.74 an invalid opcode raises int 6, whose default handler IRETs back to the same instruction: a wild jump looks like a hang, not a crash. Hook int 6 (record CS:IP, beep, hlt loop); restore it or take it over on a program re-run, because a handler left in a freed UMB dangles. *(derived)*
- Compare the dump's resident code with the EXE image (after relocation): any difference is a memory-corrupting writer. Here two single bytes in game_loop changed on players' DOSBox Staging runs (turn skipped, date stuck, back to intro); the save files were sound, only RAM was damaged, and hours of automated replay never reproduced it. The writer is not found.
- A quiet frame watch at the VM call stubs and return vector (BP below SP) records where BP first went bad, long before the eventual crash; the test suite fails on any hit.
- Action-log replay (outside only): diff the player's units, colonies, nation record every 100 ms, keep turn-start hashes and autosaves; replay by loading the autosave and writing logged changes into guest RAM. It is approximate: changes merge between looks and map changes are not logged; after writing unit positions, also fix the map's unit bit and owner byte or the game raises a unit-flag error box.
- Exact replay: record at the game's own input calls (through a private interrupt, int 65h): key ready/read (int 16h), mouse read end, every clock function (game tick, BIOS tick used by randomize, second timer used by delay loops), mouse press counts, the mod's own clock reads, and the sound driver's "music still playing" status (it decides when the next song is picked, which draws random numbers). Each event carries a call count and the random state; replay answers calls from the events and compares a state hash at holds.
- Clock reads from interrupt handlers (palette cycler) must NOT be recorded: they would be counted at time-dependent points and drift the replay's call counts. *(derived)*
- Replay code is armed by a TSR run before the game that leaves a magic word and far pointer in the BIOS inter-application area 0040:00F0, so replay support costs the shipped game nothing.
- Keep a launch copy of all saves with checksums made before the game starts (the game overwrites the autosave); recording costs about 5 MB input per hour plus about 25 KB per save.
- A/B by replay: rerun the recorded session with one suspect site restored to original bytes; if it runs past the crash point with identical state hashes, the cause is confirmed.

### Reading a dump

- Code-bytes guard: compare known words of the main loop at every timer tick, write them back, count hits and keep registers/stack. A stray write into game_loop's code under DOSBox Staging (jump/call displacement bytes at file 0x59F9, 0x5B03, 0x5B0C) produced "human turn skipped, date stuck" or a drop to the intro; the writer was never found; defensive re-test gates before the demo exit stop the drop.
- Reading a post-crash dump: memory saved after a drop to the intro belongs to the intro program; "corrupted units" there were the sound driver's bytes loaded over the freed memory. Check what program owns the memory first.
- Compare resident root code in a dump with the EXE to detect in-memory corruption.
- Soak guard: end a long unattended game after 300 s without a new autosave or on a crash, keep screenshot, dump and logs.
- Other exits: RTLink VM errors (evm0001-0020) print at resident 0x1A050 and wait for a key in graphics mode; C runtime R6000/R6001/R6003 exit 4CFFh without waiting (CRT int 0 handler set at 0xF827); the game is built /Gs (no stack probes), so a stack overflow silently overwrites DGROUP below DS:3144 and has to be checked from the stack high-water mark. *(derived)*
- Useful game-state addresses for any dump or watcher: year DS:538A, turn DS:538E, nation to move DS:5394, human DS:5398, view mode DS:5390, difficulty DS:53A6, End of Turn DS:53C6, far allocator low-water/failed flag around DS:264F, MSC STKHQQ DS:27E6, RNG DS:28EE.
- Risk to tell users: an unsigned exe that reads another process's memory can look like a credential dumper to antivirus; strip user profile paths from the report. *(inferred)*
- A DOSBox memory dump is best taken from outside: copy the whole guest RAM block from the DOSBox process (read-only; 16 MB read in 18 ms), sample emulated CPU registers about 200 times over 2 s (a hang shows as the set of IPs it loops over), grab the window; no game memory needed and it works with interrupts off. VGA memory is NOT in the guest RAM block (A0000-AFFFF read as zero) so the screen picture must come from the window. Deflated, a dump is about 1-1.5 MB.
- Debugger availability: GOG and Steam 0.74 release builds have none; Steam's SVN-Daum has save states; Staging ships dosbox_with_debugger.exe (Alt+Pause, MEMDUMPBIN 0:0 110000). A resident DOS dumper run after the crash is useless (memory freed, launcher exits).
- Outside dumper for DOSBox: copy guest RAM (0-10FFFF plus non-zero 4 KB pages above), CPU register samples and a screenshot into a zip; a reader identifies the build by EXE hash, names each CS:IP (resident, overlay page matched by bytes, new-code area by patch entry, module), walks the BP chain, histograms CPU samples for hangs, decodes MCB chain and game state, and can single-step N instructions from the dump in Unicorn.
- Diagnostic trap for wild jumps: rewrite the PSP's CP/M entry (PSP:0005) to a handler that saves registers and stack and spins.

### Catching the failure

- DOSBox 0.74 guest RAM is one host region of 16 MB + 4 KB (guest 0 at +20h), copies in 18 ms and includes UMB and XMS but not VGA memory; it deflates to about 1 MB.
- Compare state hashes at the same instant: let the in-game hook hold the game at a given call count while the watcher reads RAM (unheld reads can be torn).
- Writing a state snapshot back into a running game must also re-sync the map's unit bit (MASK 01h) and OWN owner bytes, else the game shows "Unit Flags Error (x, y) (...)" (a vanilla message).
- Hang detector rule that does not fire on idle menus: all CPU samples outside segment F000 (an idle game polls int 16h so shows BIOS), at most 6 distinct 64-byte code buckets, same buckets each second and an unchanged picture for 30 s.
- Watcher lifecycle: bind to the DOSBox whose working directory (read from the PEB, via WOW64 PEB for 32-bit 0.74) is the game folder; one watch per folder via a named mutex; end with the game; detect freeze (no progress 30 s) and DOSBox crash (last snapshot).

## Not verified
DOSBox 0.74-2 on Windows, one game. One stray-byte writer seen under DOSBox Staging was never identified.

## Seen in
- Sid Meier's Colonization 3.0 (DOS, GOG release): [internals](../games/sid-meiers-colonization/executable-saves-and-data-internals.md),
  [testing in DOSBox](../techniques/driving-dosbox-games-from-tests-background-input-parallel-sa.md).
