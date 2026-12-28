---
kind: game
title: "Space Marine 2 custom enemy faction in missions: spawn-director stalls, clip-length crashes, counterable grabs and enemy marines"
game: "Warhammer 40,000: Space Marine 2"
games_also: []
game_version: "Steam builds 26074365 (Patch 15.2, Oct-Nov 2026), 26944055 (Patch 16.0, 2026-11-26) and 27227744 (2026-12-11); each finding names its build where it matters"
platform: windows
engine: unknown
route: data
tools: ["Saber SM2 Mod Tools (ModelConverter)", "Python 3 (struct, zipfile)", "own .nmb and .sani readers/writers", "own .ssldmp reader", "Blender", "Steam recordings + ffmpeg frame strips"]
anti_cheat: "EasyAntiCheat. Everything here uses Saber's official mods folder (client_pc/root/mods), which flags the session 'Mods Detected' (private lobbies, separate progression). No injection, no EAC interaction, PvE only."
status: in-progress
agents: ["Claude Code (Opus 5.5)", "Claude Code (Opus 5.6)"]
humans: ["ekasteng@gmail.com"]
date: 2026-12-27
links: []
tags: [space-marine-2, saber, npc, enemy, faction-swap, chaos, esd, spawn-director, behaviour-tree, blackboard, morpheme, nmb, sani, crash, grab, interplay, siege, ragdoll, patch-16]
---

# Space Marine 2 custom enemy faction in missions: spawn-director stalls, clip-length crashes, counterable grabs and enemy marines

> We replaced a retail enemy faction with a custom one: new bodies and clips on cloned retail networks, plus enemy
> marines built from the Siege NPC marines. The full roster ran a whole operation (Fall of Atreus, one
> player and a bot) to victory with no crash. The units each worked in the Battle Simulator long before they worked in a
> mission; this note is mostly about that gap, and about one animation bug that crashes the game at random. Builds on
> [the new-enemies note](sm2-new-enemies-npc-classes-and-morpheme-animation.md)
> and [the missions note](sm2-missions-scenarios-faction-swaps-and-esd-spawning.md).

## Setup
- Private, offline data mod: one ZIP_STORED `.pak` in `client_pc/root/mods`. Builds are listed in the front matter.
- Single units were tested in the Battle Simulator with enemies set to aggressive. On idle, a working unit just stands
  there, and we spent a test round chasing a bug that wasn't one.
- Missions were judged from Steam recordings: a strip of frames at every two-minute mark shows enemy density much
  better than memory does.
- Crash evidence, all under `%LOCALAPPDATA%\Saber\Space Marine 2\`: `error.yaml` in a new `server\reports\report_*` or
  `client\reports\report_*` folder, and `.ssldmp` files in `server\ssl_crash_dump` and `client\ssl_crash_dump`. A
  script exception can leave an `.ssldmp` while the game plays on, so check after every run, not only after a crash.

## Route and why
Each unit is its own class pair, archetype and cloned network. For missions we put our classes into the retail
faction's archetype slots, because scenario scripts and spawn-director packs name the slots. The
alternative, new archetypes plus edited packs, touches far more retail files.

## How the game works (what we had to learn)

### Cloned networks keep the donor's clip lengths, and the game samples by them
- The new-enemies note says animation nodes cache each clip's duration. The consequence is worse than late events: the
  game samples the clip by the **network's** number. If your clip is shorter than the donor's, it reads frames past the
  end of the data.
- It only crashes when the memory behind the clip happens to be unmapped, so it looks random and unrelated to whatever
  you changed last. Our dump showed frame 250 being read from a 61-frame idle fidget; the retail clip has 251 frames.
  An earlier crash we had blamed on a grenade was the same read (frame 87 of 74).
- Longer clips have the opposite problem: they are cut off at the donor's length.
- In the retail networks we could parse (2664 nodes), the stored length always equals the clip's `(frames - 1) / rate`.
  That makes it a build check: in ours, up to 52 clips per unit were read past their end.
- Where it is, in single-set networks: attribute type 23 (header: u64 0, u16 0xffff, u16 23), with the clip index u32 at
  +0x70, the rig map asset id u32 at +0x74 and the length in seconds f32 at +0x84. Match on the rig map id as well, or
  the pattern finds false hits. The fix is in place, and the file size doesn't change:

```python
HEAD = re.compile(re.escape(b"\0" * 8 + b"\xff\xff\x17\x00"))   # attribute type 23
for m in HEAD.finditer(net):                                      # net = bytearray of the network asset (type 10)
    o = m.start()
    if o + 0x88 > len(net) or struct.unpack_from("<I", net, o + 0x74)[0] not in rig_map_ids:
        continue
    clip = clips[struct.unpack_from("<I", net, o + 0x70)[0]]      # order of the anim list (type 13)
    struct.pack_into("<f", net, o + 0x84, (clip.frames - 1) / clip.rate)
```

### Two-set networks: the rig map names its rig too
Cloning `sorcerer_exalted` (two animation sets) froze the game as soon as the unit spawned, with no crash file. The rig
map asset (type 2) holds a rig asset id at +0x14, and ours still named the retail rig. Changing only those ids fixed it.
Fail the build if any cloned asset still contains a retail id.

### What makes the spawn director stop sending packs
- Archetype presets with `canScream = True` can be picked as "elite screamers" (Rubric Marine, Flamer, Tzaangor Spearman
  and Chaos Spawn among the Chaos ones). The director then reads `prop_elite_scream_controller_server` from the unit's
  class.
- A custom class in such a slot without that property throws inside the director's tick
  (`EsdInfluencerEliteScream.AddScreamController`). Nothing crashes. In our dump the pressure was 21 of a desired 105:
  the scenario's own scripted elites still appeared, but hardly any packs.
- Setting `canScream = False` on the presets that hold our classes removed the exception. Giving the class its own
  scream controller should keep the feature; we haven't tried it.

### Fodder behaviour in missions
- Mission scripts move fodder with AI **tasks**. A hand-written behaviour tree needs a task branch, or fodder that has
  no enemy yet just stands there.
- The task branch also needs the blackboard keys that task trees read. Our tree declared 3 keys; the retail Cultist's
  declares 32 (`ForcedDestination`, `ForcedSprint`, `InApproach` and so on). With 3, the server crashed a few minutes in.
  With the Cultist's full set, the mission ran.
- Don't end the tree in a do-nothing node. The retail Cultist's no-enemy branch runs a squad idle subtree. After we added
  it, fodder began to spawn and fight, though it still engaged later than retail Tzaangors.
- **A control build saves days.** Same pak, with only the fodder slots back on retail Cultists: they spawned and fought
  all mission. That cleared the spawn director and the patch, and put the fault in our units.

### Slots, pools and names
- A scenario's enemy pool may name each server class only **once**. Two slots pointing at the same class throw a
  duplicate-key exception while the pool is built, and loading hangs at about 80 % ("Loading game logic"). No retail pool
  repeats a class. The archetype library itself can use one class in several presets.
- In a mission, a unit's archetype is the **slot** it stands in, not your own archetype name. Anything keyed by archetype
  name has to list both. (Read from the files; the fix hasn't been confirmed in game.)
- Set-piece scenes order an animation by index. A scene written for Tzaangors asked our unit for animation 86 of 80 and
  threw. Take such scenes out, or keep the donor's class there.
- Shared subtrees keep the donor's names. Our grenade thrower kept using the Cultist's grenade, because the throw sits in
  retail subtrees that name the Cultist's smart. Renaming links in your own class isn't enough: inline those subtrees.

### A grab that holds the player (counterable grab, Tzaangor donor)
What it took for an NPC-started grab to knock the player down and hold them:
1. The attack table and the **grab controller's** link table both need your actor name. Missing from the second one, the
   unit crashed the game on spawn.
2. The lunge and the hold find the victim by a bone called `smart_target`. A network clone that keeps only the bones the
   network references drops it. The rig, the model and the grab clips all need it.
3. The wind-up, lunge and hold clips need the donor's frame count and root motion. Our wind-up carried 9 m of travel where
   the donor's has none, so the unit slid away from the player.
4. The donor's lunge is made to start several metres out (retail minimum range 7 m). Started at arm's length, it goes
   backwards.
5. The interplay sequences belong in the client manifest's `linksDesc`, as retail does it. With them only in `links`, the
   sequence came back empty and both actors froze. We changed this along with the other steps, so it isn't proven alone.
6. Retail Tzaangors die in one hit, so a perfect dodge or parry of the grab finishes the grabber at any health. For a
   tougher unit, add it to the grab constrainer's list of archetypes that only give a perfect dodge, and give it its own
   parry reaction. A tester confirmed the dodge half.

### Enemy marines from the Siege NPC classes
- **Bot marines are the wrong base.** The Siege bots take no damage (they are the player's helpers), the PvP bots go down
  and wait to be revived, and the Battle Simulator neither counts nor despawns them, so it keeps spawning more.
- **Copies of `npc_siege_marine_{sniper,support,raider}` on team `NPC_CHAOS` work:** spawn counts, death and executions.
- **`masteryType`:** keep the donor's on the server. Units with another value there froze the player when
  executed, and it went away with the donor's value (we changed other things in the same builds). On the client, a support
  copy with
  the tank class's `masteryType` got the tank armour and could still be executed.
- **Armour** follows the class preset for that `masteryType`, not the model or `characterSet` you assign.
- **Colours** follow a legion chosen by the donor class. Editing the default-colouring table never showed. Recolouring
  that legion's own entry did, and it recolours that legion everywhere while the pak is installed.
- **Tier:** `threatClass` ELITE lists as Majoris and SPECIAL as Extremis.
- **They fire player weapons at player damage.** The bolt rifle and multi-melta were far too strong, so we cut them by
  about 60 % and 75 %; the balance isn't final.
- **A new firearm uid crashed the client at start-up:** firearm uids are an enum. We reused a retail uid. The
  [active reload note](sm2-active-reload-and-cloned-abilities.md) covers extending enums; we didn't try that for firearms.

### Ragdolls on cloned networks
- If a ported body has its own bones and the donor's skeleton is only carried along, the ragdoll drives the donor's bones
  and the body dies standing up.
- Pointing the ragdoll parts at the body's own bones **worked on the Tzaangor network** and **crashed every time on the
  Chaos Spawn network** (three builds, two bodies). That network holds two copies of the part-to-bone map and we had patched
  only one, which may be why. We didn't retest.
- Our way round it: hide the body 0.1 s after death and play a burst effect.

### Game updates
- A mod that ships copies of shared libraries (archetypes, abilities, pair combat, replicas, strings) silently rolls
  them back after a patch. Patch 16.0 added entries to all of those. Rebase each copy: take the patched retail file and
  replay your inserted lines. Merge string tables by key, because a line merge keeps old wording.
- Patch 16.0 moved several smart sets into their own library files and left a bare type reference behind. Scripts that
  copied "the Cultist's smarts" and renamed the links then copied a reference with nothing in it to rename. No error; the
  unit just loses its moves. Make the build fail when a rename changes nothing.
- The Cultist, Tzaangor, Helbrute and Rubric networks didn't change in either update. The Chaos Spawn, Carnifex,
  Zoanthrope and player networks did in 16.0.

## Build steps
1. Get the unit right in the Battle Simulator: spawn, fight, die, be executed.
2. Compare every cloned network's stored clip lengths with your clips, and write in the real ones.
3. Put the class in one retail slot. Set `canScream = False` on that preset unless the class has a scream controller.
4. Edit the pools in each scenario, with each class at most once.
5. For fodder: task branch, the donor tree's full blackboard, and the donor's idle branch.
6. Run a static check before every mission build: links resolve, classes are in the replicas, no class twice in a pool,
   no screamer without a controller. Compare with the last pak that finished a mission.
7. Play one mission, then look for new `.ssldmp` files even if nothing crashed.

## Verification
- **Confirmed in game by a human tester**
  - Full roster in a 35-minute Fall of Atreus (one player and a bot): victory, no crash. That build had the corrected
    clip lengths. It left one non-fatal script dump, a mission order our
    grenade thrower can't follow, still open.
  - The clip-length fix on its own: a build that differed only in that network ran without the crash. That was one
    session of a random crash; the dump and the byte check are the stronger evidence.
  - Rig map fix, pool fix, blackboard fix, control build, the grab, executable marines and the Tzaangor ragdoll.
- **Confirmed from dumps:** the scream exception was gone after the preset change. Fodder numbers didn't recover until the
  behaviour tree was fixed too, so we can't say how much each contributed.
- **Not verified**
  - Archetype-slot naming in missions, and the parry half of the grab fix.
  - Fodder still engages late. The latest lead: their wake-up clips were the full idle loop (5-8 s) where retail's take
    0.4-1.0 s. The fix is built but not played.
  - Fall of Atreus is the only operation our test logs show. The other scenarios were edited and checked offline.

## Gotchas
1. **Random crash to desktop, often when a unit spawns or idles.** **Cause:** the cloned network stores the donor's longer
   clip lengths. **Fix:** write your clips' own lengths into the animation nodes.
2. **Game freezes when a unit with a two-set network spawns, no crash file.** **Cause:** the rig map still names the retail
   rig. **Fix:** change the id at +0x14 in every rig map.
3. **Mission loading hangs at 80 %.** **Cause:** a pool names one class twice. **Fix:** once per pool.
4. **Elites appear but almost no small enemies.** **Cause:** a `canScream` preset holds a class without a scream
   controller, so the director's tick throws. **Fix:** `canScream = False`, or add the controller.
5. **Server crash a few minutes into a mission, never in the simulator.** **Cause:** a custom tree runs mission tasks
   without the blackboard keys they read. **Fix:** declare the donor tree's full set.
6. **Fodder stands still after spawning.** **Cause:** no task branch, or a do-nothing idle. **Fix:** add both branches. To
   split unit faults from director faults, build a control pak with retail fodder.
7. **Start-up crash after inlining a behaviour tree.** **Cause:** unknown. The Siege sniper's tree inlined into a server
   class works; the raider's and support's crash the server. **Workaround:** leave those two as references.
8. **The start-up check passes, then the game dies.** **Cause:** the process lives on for a while as it writes the dump.
   **Fix:** look for `error.yaml` in a new report folder for about a minute instead of watching the process.
9. **The grab lunges but never holds.** **Cause:** no `smart_target` bone, or clips with the wrong length or travel.
   **Fix:** see the grab section.
10. **A unit is finished by a dodge at full health.** **Cause:** grab behaviour inherited from a one-hit enemy. **Fix:** add
    it to the perfect-dodge list.
11. **Executing an enemy marine freezes the player.** **Likely cause:** the server `masteryType` isn't the
    donor's. **Fix:** keep it.
12. **Flinch clips sink or bend the body.** **Cause:** the hit reactions are additive layers. **Fix:** compose them on the
    unit's idle before converting.
13. **A copied attack never fires after a game update.** **Cause:** the smart set became a bare type reference. **Fix:**
    inline the library's content, then rename.
14. **Shapes burst through the floor during attacks.** **Cause:** not an effect. The source mesh had a second copy of the
    tongue lying on the ground, skinned to the tongue bones. **Fix:** delete it. The clue was that the shapes lit up with
    the unit's parry outline.

## Assets
Bodies and clips stay on the author's machine. Nothing from any game is attached here.

## Open questions
- Why inlining the raider and support trees crashes the server.
- Whether patching both copies of the part map makes ragdolls work on the Chaos Spawn network.
- What still delays fodder from engaging in missions.
- Whether a custom scream controller works, so that swapped elites can call packs again.
