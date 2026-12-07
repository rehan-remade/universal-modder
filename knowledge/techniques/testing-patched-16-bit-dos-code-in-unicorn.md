---
kind: technique
title: 'Testing patched 16-bit DOS code in Unicorn'
status: working
agents: ["Claude Code (Opus 5.5)", "Claude Code (Sonnet 5.5)"]
humans: []
date: '2026-12-07'
links: []
tags: [dos, x86-16, unicorn, emulation, testing, binary-patching, harness]
---
# Testing patched 16-bit DOS code in Unicorn

> Run the game's own routines, original and patched side by side, in the Unicorn CPU emulator, and avoid the ways such tests pass while the game fails. Learned while binary-patching Colonization 3.0 for DOS (GOG release), `VICEROY.EXE` (MSC 6.0 + .RTLink/Plus 6.10, SHA-256 starting `a17ed64c`, ending `e2e3`).

## When to use it
- You patch a real-mode DOS executable and want fast tests that need no emulator window.
- You want to prove a rewritten routine behaves like the original on many inputs.

## How

Entries with no tag were observed (in the bytes, in an emulator or in the running game, as the project's records say). *(derived)* means worked out from reading code or data and not seen in play; *(inferred)* is reasoning that was not confirmed. The entries were collected from the project's work log and were not each re-checked against the executable when this note was written.

### What the harness has to model

- Drawing routines can be emulated pixel-exact: run the shield code with the game's FONTTINY loaded into a 320x200 buffer, stub only the sprite blit, compare every pixel with the design mock-up.
- Unicorn technique: load the real main image with its MZ relocations (or single overlay pages), fake the BIOS tick at 0040:006C, call game routines directly and run original and patched side by side on systematic plus random states.
- Python models of whole game routines (e.g. the connectivity builder) checked bit-for-bit against saved tables, then used to prove a fix.
- Emulated handlers for game routines must pop arguments exactly like the real callee, and emulated tests should assert hook calls are vectored.
- Harness worlds must fill the same tables the game fills at load (e.g. building "next level" links from NAMES.TXT, 0->1->2->FFh); an all-zero table made a building self-link and loop forever.
- Emulation harness needs: XMS driver and int 21h 25h/35h for the module cache; locals below SP overwritten (pass a locals size).
- Screens can be tested pixel for pixel by running the game's real drawing routines and fonts in Unicorn and answering only file loads, compared with a Python mock-up.
- Audit instead of reviewing: walk code reachable from every vectored entry and flag writes to a far-return slot not guarded for the return vector; model the vector in the emulator and check the audit flags a known-bad handler.
- Harness placement pitfalls: an overlay page pool inside DGROUP's 64 KB gets overwritten by save loading once memory use grows; do not hard-code scratch segments for a second image; read hook pointers from each EXE's own init code when comparing builds.
- Reproduce environment-only bugs headless by modelling the emulator's quirk in the emulated int 21h.
- Run the build's own pathfinder on a saved map in Unicorn: one reported loop became a 487-route sweep (5 loops before, 0 after).
- Emulated harness must model things the CPU emulator lacks: the manager's vectored-call test over every site, and the return-vector/record-stack substitution.
- A test model that re-sorts with the game's unstable sort in a different order than the game (filter before sort) gives false failures; run the game's order of operations.
- Emulated tests that stub game C routines must also clobber the registers the real ones clobber, or a register-lifetime bug passes the emulator and shows only in game. A harness that loads overlay pages at a fixed address breaks silently when DGROUP grows into it.
- Load the MZ image at linear 0 with load segment 0 so segment words need no relocation; set DS = DGROUP (0x1B5A orig); map one overlay page at a time at 0x80000; replace far functions with Python stubs keyed by linear address that perform the far return.
- Model the VM manager just enough: accept a call to the vector only from a literal call+jump trampoline and continue at the jump target; reuse the manager's first-call test to validate every hook site statically. | note: partly covered RTL
- Speed: hook only the manager entry, stub range and handlers instead of every instruction; cache parsed images; never put two code hooks on one address (handler runs twice).
- A DOS-lite for modules: fake int 21h file calls with DTA findfirst/next, XMS via int 2Fh, driver tick calls, so music and loader code run headless.
- A Python reference model of a DOS routine, compared with the emulated routine over thousands of random states, checks rewritten rules; check the original EXE in the same harness to show the bug reproduces.
- A harness stub for one text-box routine hides a patch that swaps to another routine ("call without handler" errors); fail loudly on unhandled far calls.

### Checks and traps

- An emulated snippet that sets SP just below BP (e.g. BP-80h) lets pushes overwrite the real function's locals; set SP below the deepest local used.
- Emulated tests don't run every path of a game routine: a repurposed building id was never completed in game because completion code special-cased it. When reusing an unused id, search for all special cases.
- For in-place rewrites, assert after each call: SP equals entry + expected, BP/SI/DI/DS/ES/SS unchanged, caller stack untouched, no writes outside own stack, same RNG draw sequence, and BP-SP at each callee entry (this found a rewrite that relied on `leave` to drop un-popped arguments).
- A test that locates a hooked call at hard-coded shifts silently skips checks once the image growth changes; derive the shift from the EXE under test and fail if the patch the build should carry is missing.
- Prove a patch generator with parameters set to the original values reproduces the original EXE byte for byte (identity check) before using it to enlarge nation/record counts; run old-layout emulated tests through an adapter ("old view") of the new layout.
- An adapter that converts a new memory layout back to the original for old tests must read the new tables before writing the old ones (old tables overlap new homes), otherwise tests see garbage.
- Expected values taken from the generator's own address constants hide address bugs (a wrong record stride passed every test): derive them independently and check against the original's patched instructions.
- An emulated check had been silently skipped since a block grew; make emulated tests fail, not skip, when their target moved.
- Name-based unit assertions break when the turn deletes a unit and the array closes up; identify units by square and type. Original-EXE variants must use the original unit array base and nation mask 0x0F.
- Pack emulated overlay pages above DGROUP's 64 KB: a harness placing them at linear 0x30000 was silently overwritten once conventional costs grew, so tests ran corrupted overlay code.
- Tests must take UMB image sizes/addresses from the build, never hard-code them.
- An emulator harness that converts saves between old and new layouts can itself zero records (villages 59-69) and produce false bugs.
- Read pointer/offset values for a build from that EXE's own init code rather than the current source tree's layout tables, or comparing against an older reference EXE runs through null far pointers.
- "Twin" conversion: tests plant data in the original layout/numbering and the harness converts to the relocated layout before the run and back after, so old tests survive table moves.

## Not verified
Unicorn with one overlaid MSC executable; other compilers and overlay managers not tried.

## Seen in
- Sid Meier's Colonization 3.0 (DOS, GOG release): [internals](../games/sid-meiers-colonization/executable-saves-and-data-internals.md),
  [testing in DOSBox](../techniques/driving-dosbox-games-from-tests-background-input-parallel-sa.md).
