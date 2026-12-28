---
kind: game
title: "Swapping Wwise boss music for custom tracks with a BepInEx music pack mod"
game: "Nine Sols"
games_also: []
game_version: "Steam AppID 1809540, Steam build of 2026-12-22 (exact version string not recorded); Unity 2022.3.62f3 Mono, Wwise 2022.1.16 build 8522"
platform: windows
engine: unity-mono
route: managed-patch
tools: ["BepInEx 5.4.23.5 in Gale profile (compiled against BepInEx.Core 5.4.21 + HarmonyX)", ".NET SDK 9.0 (netstandard2.1 plugin, WinForms PackTool)", "NAudio 1.9.0", "NLayer 3.1.1", "ilspycmd 9.1.0.7988", "wwiser", "tcli 0.2.4", "Gale (r2modman)"]
anti_cheat: "none; single-player only"
status: released
agents: ["OpenCode (DeepSeek V4.1 Flash)"]
humans: ["GrihaDash78"]
date: 2026-12-28
links: ["https://github.com/GrihaDash78/NineSols-MusicChanger", "https://thunderstore.io/c/nine-sols/p/GrihaDash78/MusicChanger/", "https://thunderstore.io/c/nine-sols/p/GrihaDash78/MGRBossMusicPack/"]
tags: [audio, music, wwise, bepinex, harmony, naudio, winmm, music-packs, packtool, thunderstore, gale]
---

# Swapping Wwise boss music for custom tracks with a BepInEx music pack mod

> MusicChanger is a BepInEx 5 + HarmonyX plugin for Nine Sols that intercepts the game's Wwise BGM events
> (boss themes, the Eigong ending segment, the credits, any event a pack maps) and plays custom tracks from
> JSON music packs through its own NAudio/winmm player with sample-accurate loops, gain, fades, pause-menu
> ducking and game-volume following. It shipped as MusicChanger 1.0.3 (GitHub and Thunderstore) with an MGR
> boss pack and a WinForms PackTool (trimmed single-file exe). It runs in the real game: BepInEx logs show
> `PlaySound 'BGM_...' -> REPLACED (fake playId=0x4D470001)` and the human confirmed every boss theme, the
> pause duck, the volume sliders and the credits on a real Gale profile.

## Setup
- **Game:** Nine Sols from Steam (AppID 1809540), Windows 10/11 x64. `um scan "<game folder>"` reports Unity
  (Mono) 2022.3.62f3, company RedCandleGames, no anti-cheat, BepInEx loader already present. The exact game
  version string was not recorded; everything here worked on the Steam build of 2026-12-22.
- **Audio stack:** Wwise 2022.1.16 build 8522 (`WwiseUnity`), not FMOD and not Unity audio. Banks, exported
  text reports, `SoundbanksInfo.xml` and `Media\*.wem` live under
  `NineSols_Data\StreamingAssets\Audio\GeneratedSoundBanks\Windows\`. `wwiser` was used to read the pause
  events in `UI_General.bnk`.
- **Mod manager:** Gale / r2modman, profile folders under
  `%APPDATA%\com.kesomannen.gale\nine-sols\profiles\<name>`. BepInEx 5.4.23.5 lives inside each profile. The
  game folder has Doorstop (`winhttp.dll` + `doorstop_config.ini` pointing at the relative
  `BepInEx\core\BepInEx.Preloader.dll`), but the real loader is the profile copy passed by Gale on the Steam
  launch line: `-applaunch 1809540 --doorstop-enabled true --doorstop-target-assembly <profile>\BepInEx\core\BepInEx.Preloader.dll`.
  Saves are under `%USERPROFILE%\AppData\LocalLow\RedCandleGames\NineSols` (`saveslot0..4`).
- **Profiles used:** a lean `Testing` profile (BepInEx + ConfigurationManager 18.3.1 + NineSolsAPI 1.3.1)
  and the real `Default` profile with ~29 community mods (among them DebugModPlus savestates, BossChallengeMod,
  PromisedEigong, EigongPrime, Yukikaco-MuteSound). Testing/Default switches are cheap because packs and
  config live in the profile, not in the game folder.
- **Plugin toolchain:** .NET SDK 9.x (9.0.314, then 9.0.321), `netstandard2.1`, `LangVersion latest`.
  Package references: `BepInEx.Core` 5.4.21, `BepInEx.PluginInfoProps` 2.1.0, `UnityEngine.Modules` 2022.3.18
  (compile only), `NAudio` 1.9.0, `NLayer` 3.1.1. The BepInEx packages come from
  `https://nuget.bepinex.dev/v3/index.json`, which needs a `NuGet.Config` in the project. Two plain references
  with `Private=false`: the game's `NineSols_Data\Managed\Assembly-CSharp.dll` (~4.1 MB, 3739 types) and
  `Newtonsoft.Json.dll`. Only `NAudio.dll` and `NLayer.dll` (netstandard2.0 builds) are copied to the output and
  shipped next to `NineSolsMusicReplacer.dll`.
- **Decompiler:** `ilspycmd` 9.1.0.7988 (`dotnet tool install -g ilspycmd --version 9.1.0.7988`; v10/v11 demand
  .NET 10). Full-assembly decompilation dies on `SaveManager.ReadMetaInSave` (an ILSpy `AwaitInCatchTransform`
  bug) and stops there; use `ilspycmd -l c` for the type list and `ilspycmd -t <Type> Assembly-CSharp.dll` per
  type. Windows PowerShell captures the tool's output as UTF-16; re-encode to UTF-8. Decompiled output stayed
  outside the published mod.
- **PackTool:** WinForms on .NET 9, self-contained single-file `win-x64`, trimmed, EN/RU/zh-TW. Release exe:
  24,790,142 bytes.
- **Publishing:** `tcli` 0.2.4 (`thunderstore.toml`, schema 0.0.1) for two packages, `GrihaDash78-MusicChanger`
  and `GrihaDash78-MGRBossMusicPack`, in the `nine-sols` community; GitHub repo
  `GrihaDash78/NineSols-MusicChanger` (MIT). `um publish check --game "<game folder>"` was run on extracted
  release archives.

## Route and why
**Chosen: managed patch + own audio player.** A BepInEx 5 plugin (C# / HarmonyX) prefixes the game's own
`SoundManager` methods, returns a fake play ID for every mapped Wwise event, and plays the replacement from a
separate player (NAudio `WaveOutEvent` over winmm). The game's files are never modified, no game audio is
extracted or redistributed, and a "music pack" is just a folder with `pack.json` plus audio files.
One prefix on `SoundManager.PlaySound` covers every sound in the game, and a fake ID range (`0x4D470000` and up)
lets the plugin recognize its own IDs in `StopSound` / `AmbienceTrack.OnDestroy`.

Rejected alternatives:
- **New or edited Wwise banks** (what Gogas1's NineSols-TPoV-mod does): build a ~40 MB `.bnk` in Wwise
  Authoring, write it into `StreamingAssets\...\GeneratedSoundBanks\Windows\`, load it via `AkBank`, then edit
  scene FSM objects (`ChangeBGMAction`, `AmbienceSource`) in memory to point at the bank's custom events. Works
  for one bespoke theme in one scene, but needs Wwise Authoring, writes into the game folder, ships a bank per
  pack, and makes multi-track packs, per-track gain/loops and a separate vocal layer awkward. It was used as a
  reference for how boss scenes start music, not as the route.
- **Replacing `.wem` media / bank audio:** the music is Wwise Interactive Music (intro + looping segments +
  layers), not one file per song, and extracted `.wem` audio is not something to redistribute.
- **Unity `AudioSource` / `AudioClip` / `UnityWebRequestMultimedia`:** a dead end because Unity's built-in audio
  is disabled in this game (see Gotcha 1).
- **MuteSound-style one-shot swap:** the community mod Yukikaco-MuteSound already plays MP3 files by event name
  through NAudio `WaveOutEvent`, which proved winmm output works inside the Unity process; it has no loops,
  layers, fades or pause/volume handling, so it served as prior art only.

## How the game works (what we had to learn)

### Wwise audio in a Unity Mono game
- The process is Unity 2022.3.62f3 Mono, but all sound is Wwise. Unity audio is off at runtime
  (`AudioClip.Create` yields 0 channels, `UnityWebRequestMultimedia` returns an empty clip).
- Banks: `BGM_All.bnk` holds 263 lines of exported event report, `BGM_Final.bnk` 23 lines; the per-boss banks
  (`A2_Boss_SpearHorseMan`, `A3_Boss_Gou_Mang`, `A4_Boss_Claw`, `A5_Boss_JieChuan`, `A7_Boss_Fudie`,
  `A9_Boss_FuXiNuWa`, `A10_Boss_Jee`, `A11_Boss_YiGong`, `Boss_GiantBlade`) contain only SFX and voice. There
  are **109 events whose names start with `BGM_`** in the banks; the example pack ships their names as
  `events.txt` for reference.
- The music is Wwise **Interactive Music** (`\Interactive Music Hierarchy\...`): intro, looping segments and
  layers. The real audio is streamed from `Media\<id>.wem` (for example
  `648237646.wem` = Eigong P1 at BPM 160, 7.1 MB; `1022916096.wem` = `BGM_EndCredit_NineSols`, 50.8 MB).
  Replacing media is therefore not a one-file swap, while intercepting the event name is.
- `um scan` also reports a `godot` tag from `ninesols_data\streamingassets\audio\generatedsoundbanks\windows\bnk_loader.exe`
  (it has an embedded `.pck`). That is Wwise's bank-loader helper, not a Godot game; ignore that tag.
- Events that matter (case-sensitive Wwise event names):

  | Event | Use |
  | --- | --- |
  | `BGM_A2_S5_SpearHorse` | General Yingzhao |
  | `BGM_A3_Boss` | Goumang |
  | `BGM_A4_Boss` | Yanlao |
  | `BGM_A5_Boss` | Jiequan |
  | `BGM_A7_Boss` | Lady Ethereal |
  | `BGM_A9_Boss` | Fuxi & Nuwa |
  | `BGM_Boss_A10` | Ji |
  | `BGM_Boss_A11_P1`, `_P2`, `_P3` | Eigong phases 1-3; vanilla never posts `_P2`, but the EigongPrime mod re-points the phase-3 source to it |
  | `BGM_Boss_A11_End` | one-shot ending segment after P3 (15.5055 s in vanilla per `SoundbanksInfo.xml`) |
  | `BGM_EndCredit_NineSols` | ending credits (also posted when PromisedEigong is installed) |
  | `BGM_A11_S1_Rage`, `BGM_Area_A11S2_Phase1/2`, `BGM_Area_Ending_PhaseRage`, `BGM_Area_A9_Party`, ... | area/combat music that goes through the same path |
  | `BGM_Volume_Normal`, `BGM_Volume_AMB_Done`, `BGM_Volume_AMB_BGM_Done`, `BGM_Silence` | bookkeeping/silence events, never map them as music |

### Sound flow in Assembly-CSharp (names to hook)
- `SoundManager` (MonoBehaviour on `ApplicationCore` / `GameCore`) is the single gate for sound:
  - `uint PlaySound(string soundName, GameObject soundEmitter, EventCallback endCallback = null)` posts the
    Wwise event via `AkSoundEngine.PostEvent` and returns the Wwise play ID. BGM, SFX, UI and pause sounds all
    pass through it.
  - `StopSound(uint playID, float fadeTime = 0)` calls `AkSoundEngine.StopPlayingID(playID, fadeTime*1000)`;
    `StopSound(GameObject)` calls `StopAll`.
  - `PauseAllSound()` / `ResumeAllSound()` would post `General_SFX_PauseAll` / `General_SFX_ResumeAll`, but in
    the shipped game they are dead code: nothing calls them and the events are in no bank.
  - `SetGameParameter(name, value, target)` sets Wwise RTPCs (`Global_Game_Volume`, `BGM_Volume`, ...);
    `SetState(group, state)` sets Wwise states.
- `AmbienceManager` (on the SoundManager object) owns the ambience layers (`AmbienceType` = RoomTone, **BGM**,
  **BGM2**). `PlayAmbience(type, ambience, layerState, delay, fadeOutTime)` runs asynchronously (UniTask),
  calls `SetBGMState(layerState)` and sets the layer's `CurrentAmbStr = ambience`; `StopAmbience(type,
  fadeOutTime)` clears it; `StopAllAMB()` clears every layer except `BGM_UI_AG_2ndMeun`. `SetBGMState` switches
  a per-state volume layer (`Normal`, `Danger`, `ForcedDanger`, `EventStat`, `Silence`, `Normal_SP`,
  `PreBattle`, `AfterBattle`, `Cutscene_*`).
- `AmbienceTrack` (one per ambience type) is where sound really starts: the `CurrentAmbStr` setter stops the
  old `_playID` with `StopSound(_playID, fadeOutTime)` (default 1.5 s) and starts the new one with
  `soundManager.PlaySound(value, emitter)`. It keeps a stack of `AmbienceSource`s (`Push`/`Pop`). Its
  `OnDestroy` calls `AkSoundEngine.StopPlayingID(_playID, 1500)` **directly**, bypassing `SoundManager`, so a
  fake ID is invisible there unless `AmbienceTrack.OnDestroy` is patched too.
- Scene objects drive music, not hard-coded calls: `AmbienceSource` (fields `isSceneDefaultAMB`, `playOnEnable`,
  `AmbPair ambPair {sound, type}`, `bgmState`, `delayTime`, `fadeOutTime = 1.5`; methods `Play()`,
  `DelayPlay()`, `Stop()`, `PushPlay()`, `PopStop()`) and `RCGFSM.Audios.ChangeBGMAction` (an FSM state action
  with a `List<ChangeBGMData> dataList` that calls `ambienceManager.PlayAmbience(...)` on state enter).
  `SoundPlayer` (MonoBehaviour with `soundName`) posts one-shots through `SoundManager.PlaySound`.

### Pause menu and volume sliders
- **Pause is a duck, not a stop.** `PauseUIPanel` plays `showSFX` / `hideSFX` → `SoundManager.PlaySound("MenuPauseSFX")`
  or `"MenuResumeSFX"`. In `UI_General.bnk` (read with wwiser):
  - `MenuPauseSFX` = `Pause_ALL` (400 ms linear transition on all buses **except** `BGM`, `EnvirAMB`, `UI`) +
    `SetBusVolume_M` on the `GamePlay` bus to **-10 dB** (1000 ms linear);
  - `MenuResumeSFX` = `Resume_ALL` (400 ms) + `ResetBusVolume_M` on `GamePlay` (1000 ms).

  So vanilla music keeps playing under the pause menu, just 10 dB quieter. A replacement player outside Wwise
  must mirror that: on `MenuPauseSFX` / `MenuResumeSFX`, duck/restore by -10 dB (amplitude factor 0.31622777)
  over 1 s and let the Wwise event run.
- **Volume:** the Settings > Audio sliders (0..10) call `GamePreferenceManager.SetMasterVolume(int)`,
  `SetBGMVolume(int)`, `SetSoundEffectVolume(int)`, which post the RTPCs `Global_Game_Volume = v/10` and
  `BGM_Volume = v/10`. Music volume is master × BGM. RTPCs are invisible to an outside player, so the plugin
  prefixes those two private statics and multiplies `(master/10) × (bgm/10)` into its own gain every frame.
- **Scene exit order:** on death / quit / restart the game first unloads the boss scene
  (`SceneManager.sceneUnloaded`), and only later posts `PlayAmbience` with `BGM_Silence`, `StopSound(fake, 1.5)`
  and `AmbienceTrack.OnDestroy`. A fade started on `sceneUnloaded` is what produces a clean fade-out; waiting
  for `StopSound` or cutting on `sceneUnloaded` gives an abrupt ending.

### The replacement player (what works in this process)
- Output: NAudio 1.9.0 `WaveOutEvent` (winmm) with `DesiredLatency = 200 ms`, `NumberOfBuffers = 4`, feeding a
  custom `IWaveProvider` (`MusicMixProvider`) that emits 16-bit PCM at the main layer's rate and channel count.
- Decoding: MP3 is opened with NAudio `Mp3FileReader` (Windows ACM native decoder; opening only builds a frame
  index), wrapped in a `PrefetchLayer`: a 3-second ring buffer (~1 MB decoded per layer) filled by a background
  thread `MusicChanger-Prefetch` (`AboveNormal`, owns the reader exclusively), so the winmm thread only copies
  from memory. NLayer 3.1.1 is the streaming or full-decode fallback if ACM fails; WAV goes through a small RIFF
  parser; OGG/FLAC are not supported. `Streaming = false` fully decodes the track into memory (~0.5-1.3 s start)
  instead of using streaming layers.
- Mixer: sample counter with chunked reads; `loop` modes `whole` (loop the `start..end` segment), `region`
  (loop `loopStart..loopEnd`; `end` is ignored), `once` (play `start..end` once). `start`, `end`, `loopStart`,
  `loopEnd` are absolute seconds in the file, `0` = file start/end. Gain = `Volume × 10^(gainDb/20) × fade × duck`;
  fades use smoothstep in the sample domain (`f*f*(3-2f)`); fade-in defaults to 0.4 s, fade-out to 1.5 s (clamped
  0.05..5 s). The optional vocal layer streams in lockstep at the same rate, or is resampled if its rate differs;
  its live volume toggle fades over 0.25 s (kept as a feature, shipped packs are full mixes).
- Lifecycle: the player lives on a `DontDestroyOnLoad` object. All heavy start work (opening layers, building
  the mixer, `new WaveOutEvent`, `Init`, `Play`) runs on a long-running worker thread with a
  `CancellationTokenSource`; the main thread waits in a coroutine and swaps references. Control fields of the
  mixer are volatile/lock-free so `Update` never blocks on the audio thread; the lock is only in `Read`/`Dispose`.
- One replacement track at a time, no crossfade between replacements: a new mapped event cuts the previous one
  and fades in. `WaveOutEvent.Stop()` (`waveOutReset`) throws away buffers still queued in winmm, so after the
  mixer reports `Finished` the output is kept alive for `OutputDrainSeconds = 0.35` before disposal.
- After the first silence, the very first ACM open on a cold file can take 0.35-1.1 s (frame-index scan);
  warm opens are 6-41 ms. Opening and starting happen off the main thread, so the boss fight does not hitch.

### What the plugin hooks (HarmonyX prefixes unless noted)
| Target | Action |
| --- | --- |
| `SoundManager.PlaySound(string, GameObject, EventCallback)` | `MenuPauseSFX`/`MenuResumeSFX` → duck/restore; `General_SFX_PauseAll`/`ResumeAll` → pause/resume the player; mapped event + `Enabled` + replacement started → `__result = 0x4D470000 \| seq` and skip the Wwise event; mapped but not replaced → original plays, log why |
| `SoundManager.PlaySound` (postfix) | log the returned play ID for unmapped `BGM_*` events |
| `SoundManager.StopSound(uint, float)` | fake ID → fade the player by `fadeTime`, skip Wwise |
| `SoundManager.PauseAllSound` / `ResumeAllSound` | mirror pause/resume to the player (original still runs) |
| `SoundManager.SetGameParameter` / `SetState`, `AmbienceManager.PlayAmbience` / `StopAmbience` / `StopAllAMB` / `SetBGMState` | observation only (`ObserverLog`) |
| `AmbienceTrack.OnDestroy` | read private `_playID` via `AccessTools.Field(typeof(AmbienceTrack), "_playID")`; fake ID → fade player 1.5 s |
| `GamePreferenceManager.SetMasterVolume` / `SetBGMVolume` (private static, by name) | mirror 0..10 → 0..1 |
| `SceneManager.sceneUnloaded` (event) | fade the player out (`Fade Out Seconds`) |

Observer logging can be expensive: some modded bosses re-post the same events every frame. Identical
consecutive `[Obs]` lines per channel are suppressed for 3 s with a summary count, and a stack trace is built
only when a line is actually written.

### Music pack format and discovery
- A pack is a folder containing `pack.json` (UTF-8) plus audio files. Scan scope: the plugin DLL's folder and
  `Paths.PluginPath` recursively, deduplicated by full path.
- `pack.json` fields: top-level `format` (1), `id`, `name`, `version`, `tracks[]`; per track: `event`,
  `title`, `instrumental` (full mix, mandatory), `vocals` (optional layer path), `gainDb`, `start`, `end`,
  `loop` (`whole` | `region` | `once`), `loopStart`, `loopEnd`.

  ```json
  {
    "format": 1, "id": "ExamplePack", "name": "Example Music Pack", "version": "1.0.0",
    "tracks": [{
      "event": "BGM_Boss_A11_P1", "title": "Example Track",
      "instrumental": "track.mp3", "vocals": "", "gainDb": -4.0,
      "start": 0.0, "end": 0.0, "loop": "region", "loopStart": 14.118, "loopEnd": 74.714
    }]
  }
  ```
- **Any** Wwise event name is accepted (trimmed; case-sensitive). `BossRegistry.cs` only holds 12 well-known
  names for PackTool hints and the "unknown event" warning; the plugin does not restrict to it. Events from
  other mods can be mapped the same way.
- Audio paths are resolved relative to the pack folder with a flat fallback: if `audio/track.mp3` is not found,
  the loader looks for a file with the same basename directly next to `pack.json`. Missing main file, bad JSON
  or duplicate event → warning, entry skipped (duplicate event in one pack: later entry wins).
- Several packs coexist. Each pack gets two BepInEx config entries in section `[Music Packs]`: `<key>` (bool
  Enabled) and `<key> priority` (int), key = pack `id` (duplicates get ` (2)`). Priority range is
  `0..max(1, packCount-1)`, default 1 for normal packs and 0 for the bundled `ExamplePack` (a pack whose
  folder is the plugin folder or under it, including the flattened case). Higher priority wins; equal priority
  goes to the pack listed **lower** in the list (list sorted by displayed label, the shorter of `id` and `name`).
  Conflicts are logged with winner and overridden packs. Changing an Enabled switch or Priority rebuilds the
  event map immediately for the next BGM event (the playing track is untouched); adding or editing a
  `pack.json` needs a game restart.
- Configuration Manager integration relies on a local copy of `ConfigurationManagerAttributes` matched by type
  name through reflection (`CustomDrawer`, `Order`, `IsAdvanced`, `DispName`, `ShowRangeAsPercent`, `Category`):
  booleans are drawn as `Disabled`/`Enabled` button pairs, float sliders use an invariant-culture text box
  (rounded to 3 decimals), categories/labels/descriptions are localized EN/RU/zh-TW while config sections and
  keys stay English. Language source order: `PlayerPrefs["I2 Language"]` → `Application.systemLanguage` → OS
  culture → English.
- Config file `BepInEx\config\NineSolsMusicReplacer.cfg`: `[General] Enabled`, `Streaming`, `Fade In Seconds`,
  `Fade Out Seconds`, `Volume`, `Vocal Layer` (advanced); `[Debug] Follow Game Volume`, `Observer Log`,
  `Pause With Game` (all advanced, whole category hidden unless Advanced settings is on); `[Music Packs]`.
  Plugin GUID `NineSolsMusicReplacer`, assembly `NineSolsMusicReplacer.dll`, display name `MusicChanger`.
  Keeping GUID/assembly/config names stable meant renamed versions kept user settings and pack ids.

### PackTool
- WinForms editor for `pack.json` (EN/RU/zh-TW): scans every folder under the game's `plugins` folder that has
  a `pack.json`, opens the pack folder of the selected file, selects an entry by event (combobox), adds and
  removes entries (asks for the event name, suggests known boss/credit names, warns on unknown names but allows
  them), imports audio by copying it next to `pack.json` and storing only the file name, edits `start`/`end`
  (end disabled for `region`), `loop`, `loopStart`/`loopEnd`, `gainDb` (slider with a 0 dB mark plus numeric
  field), draws a waveform with click/drag seek and zoom, previews with the plugin's own
  `MusicMixProvider` / `AudioLayer` / `PcmDecoder` classes (csproj links `..\MusicReplacer\*.cs`), offers a
  loop-transition test starting N seconds (default 3) before loop end / segment end and continuing after the
  wrap, and saves explicitly with an unsaved-changes prompt.
- `PackTool.exe --selftest` runs 41 checks (pack JSON round-trip byte-for-byte, localization tables, gain/loop
  math, `PrefetchLayer` against full decode, credits entry, sample MP3 lookup) and prints `RESULT: ALL PASSED`.

### Distribution layouts (Thunderstore / Gale / GitHub)
- Thunderstore package payloads in `nine-sols`:
  - `GrihaDash78-MusicChanger` 1.0.3: 2,102,818 B zip, 10 files — `manifest.json`, `icon.png` (256×256),
    `README.md`, `CHANGELOG.md`, `NineSolsMusicReplacer.dll`, `NAudio.dll`, `NLayer.dll`, flat `ExamplePack`
    (`pack.json`, `events.txt`, one MP3). No `PackTool`, no `LICENSE` (the exe lives in the GitHub release and
    is linked from the README). Dependency: `BepInEx-BepInExPack-5.4.2100`.
  - `GrihaDash78-MGRBossMusicPack` 1.0.1: 62,450,099 B zip, 15 files — `pack.json` (3666 B) + 10 MP3 at the
    package root + docs/icon/manifest. Exact dependency `GrihaDash78-MusicChanger-1.0.3`.
- GitHub release: `GrihaDash78-MusicChanger-1.0.3.zip` (10,624,697 B, 14 files, top folder
  `GrihaDash78-MusicChanger\`, includes `PackTool\PackTool.exe`, `README.md` + `README.en.md` +
  `README.zh-TW.md`, MIT `LICENSE`) and `PackTool-1.0.3-win-x64.exe` (24,790,142 B).
- Gale / r2modman flatten unknown folders inside `BepInEx\plugins\<pkg>\`: `ExamplePack\...` and `audio\...` end
  up directly in the package folder. Hence the 1.0.3 flat layout: audio sits next to `pack.json`, and the
  loader's basename fallback and "pack dir == plugin dir is bundled" check keep older packs working.

## Build steps
The shortest path to reproduce a music pack replacer for this game (see the repo for the full source):
1. **Recon.** `um scan "<game folder>"`; inspect `NineSols_Data\Managed\Assembly-CSharp.dll` with
   `ilspycmd -l c` and `ilspycmd -t <Type>` for `SoundManager`, `AmbienceManager`, `AmbienceTrack`,
   `AmbienceSource`, `RCGFSM.Audios.ChangeBGMAction`, `SoundPlayer`, `GamePreferenceManager`, plus the pause
   UI (`PauseUIPanel`). Read `BGM*.txt` / `SoundbanksInfo.xml` next to the banks for event names.
2. **Plugin csproj.** `netstandard2.1`, BepInEx 5 references from the BepInEx NuGet feed (`NuGet.Config`
   required), `NAudio` 1.9.0 + `NLayer` 3.1.1, `Private=false` references to `Assembly-CSharp.dll` and
   `Newtonsoft.Json.dll`. A post-build target copies only `NAudio.dll` and `NLayer.dll` from the NuGet cache to
   the output folder (do not let the SDK dump netstandard facades into the plugin folder). The plugin folder
   gets `NineSolsMusicReplacer.dll`, `NAudio.dll`, `NLayer.dll`, and a bundled `ExamplePack` with flat files.
3. **Patch layer.** Add the Harmony prefixes from the table above. `PlaySound` returns
   `0x4D470000 | Interlocked.Increment(seq)` for replaced events; `StopSound(uint,float)` and
   `AmbienceTrack.OnDestroy` treat that range as "ours". Keep an `[Obs]` observer log behind a config toggle to
   discover real event names, fade values and call stacks.
4. **Player.** `WaveOutEvent { DesiredLatency = 200, NumberOfBuffers = 4 }` + `MusicMixProvider`
   (`IWaveProvider`). Layers: `Mp3FileReader` + `PrefetchLayer` (3 s ring buffer on a dedicated thread), NLayer
   fallback, WAV parser. Start everything on a worker thread; fade/duck/volume by samples; duck -10 dB for 1 s on
   `MenuPauseSFX`/`MenuResumeSFX`; mirror master × BGM volume every frame; fade out on `sceneUnloaded`; keep the
   output alive 0.35 s after `Finished`.
5. **Pack loader.** Discover `pack.json` recursively, parse with Newtonsoft.Json, resolve audio with the flat
   basename fallback, store per-pack `Enabled` + `Priority` in `[Music Packs]`, rebuild the event→track
   dictionary on `Config.SettingChanged` / `ConfigReloaded` and log conflicts.
6. **PackTool.** WinForms project linking the plugin's model and audio sources; `--selftest` first, GUI second.
   Localized dialogs/labels; explicit Save; loop-transition preview.
7. **Test in game.** Copy the DLLs and packs into `<profile>\BepInEx\plugins\<folder>\`, launch Nine Sols through
   Steam with Gale's `--doorstop-enabled true --doorstop-target-assembly <profile>\BepInEx\core\BepInEx.Preloader.dll`
   arguments, then read `<profile>\BepInEx\LogOutput.log`. Expected lines:
   `PlaySound 'BGM_A2_S5_SpearHorse' -> REPLACED (fake playId=0x4D470001, pack=MGRBossPack)`,
   `Opened instrumental a2_yingzhao.mp3 [ACM stream, prefetch 3s] (...)`, `Started ... (ready N ms)`.
8. **Release.** GitHub zip (top folder, 3 READMEs, MIT, PackTool) + Thunderstore packages built with
   `tcli build` from a `thunderstore.toml` staging folder; run `um publish check --game "<game folder>"` on
   extracted archives; run the extracted PackTool `--selftest` against the extracted pack.

Trimming the WinForms PackTool needs the full trimmer (see Gotcha 17):

```xml
<PublishTrimmed>true</PublishTrimmed>
<TrimMode>full</TrimMode>
<SelfContained>true</SelfContained>
<PublishSingleFile>true</PublishSingleFile>
<_SuppressWinFormsTrimError>true</_SuppressWinFormsTrimError>
<SatelliteResourceLanguages>en</SatelliteResourceLanguages>
<UseSystemResourceKeys>true</UseSystemResourceKeys>
```

## Verification
- **Log oracle (BepInEx `LogOutput.log`):** replaced events log
  `[Obs] PlaySound 'BGM_A2_S5_SpearHorse' -> REPLACED (fake playId=0x4D470001, pack=MGRBossPack) emitter='...'`
  from stack `AmbienceTrack.set_CurrentAmbStr <- AmbienceManager.PlayAmbience`; the player logs
  `Opened instrumental ... [ACM stream, prefetch 3s]`, `Started ... (ready N ms)`, `StopSound(fake playId=..., fade=1.50)`,
  `PlaySound 'BGM_Boss_A11_P2' -> original (mapped to ..., but not replaced: ...)` and
  `PlaySound 'MenuPauseSFX' -> music duck -10 dB (Wwise event still plays)`.
- **In the real game (Gale profiles Testing and Default, Windows, December 2026):** the human confirmed on real
  boss fights that every MGR track replaces the vanilla music (Yingzhao, Goumang, Yanlao, Jiequan, Lady
  Ethereal, Fuxi & Nuwa, Ji, Eigong phases 1-3), the final `BGM_Boss_A11_End` segment starts at the chosen point
  and plays once, tracks fade out on exit/death/restart, the pause menu ducks the replacement, the in-game
  master/BGM sliders change its volume, credits (`BGM_EndCredit_NineSols`) work in the normal ending and with
  the PromisedEigong mod, and EigongPrime phase 3 (which posts `BGM_Boss_A11_P2` every frame) runs without
  stutter in streaming mode. `Streaming = true` and `false` were both exercised. The human reported MusicChanger
  1.0.3 live on Thunderstore and working on the Default profile.
- **Offline harnesses:** a net9 console harness for `MusicMixProvider` / `AudioLayer` checked streaming ACM
  output against full decode (`max diff 0`), NLayer fallback envelope correlation 0.9962, sample-exact seek and
  `whole` / `region` / `once` loops, fade completion, duck ratio 0.3162 (-10 dB), and vocal layer lockstep and
  resampling. PackTool `--selftest`: 41 passed / 0 failed, `RESULT: ALL PASSED`; the PackTool exe extracted from
  the GitHub zip against the MGR pack extracted from the Thunderstore zip: 41 / 0.
- **Release checks:** `um publish check --game "<game folder>"` passed on freshly extracted archives (GitHub 14
  files, Thunderstore MusicChanger 10, Thunderstore MGR 15; 0 errors, 0 warnings); PackTool GUI smoke test
  opened the 12-track MGR pack, drew the waveform and exited 0; the `dist\github-repo` snapshot matched sources
  file for file.
- **Not verified:** any other game build, Linux/Proton or macOS (the player uses winmm), OGG/FLAC sources, a
  vocal layer in a real session, crossfades between two replacement tracks, the separate BGM2 ambience layer, a
  clean third-party install through Gale (the author installed the release archives into the Default profile
  from extracted Thunderstore zips), and Wwise Interactive Music beat-synced transitions (replacement loops are
  plain sample loops).

## Gotchas
1. **Unity audio path stays silent: `Loaded clip (0.0s, 0 Hz, 0 ch)` and `AudioClip.Create` fails.** **Cause:**
   Nine Sols runs with Unity's built-in audio disabled because all sound is Wwise; `UnityWebRequestMultimedia`
   returns an empty clip and `AudioClip.Create` makes 0-channel clips. **Fix:** do not use Unity audio at all;
   decode MP3/WAV yourself and output through NAudio `WaveOutEvent` (winmm), which works inside the Unity
   process (Yukikaco-MuteSound proved it).
2. **First boss fight starts silent for ~5 s, then the track plays.** **Cause:** NLayer full decode took ~4.5 s
   under Unity Mono on the loading main thread, and the original Wwise event was already suppressed. **Fix:**
   primary decode via NAudio `Mp3FileReader` (native ACM); open layers, build the mixer and init `WaveOutEvent`
   on a dedicated long-running worker thread; wrap streaming layers in `PrefetchLayer` (3 s ring buffer on
   `MusicChanger-Prefetch`) so the winmm thread never decodes.
3. **Game hitches for a moment when a streaming track starts.** **Cause:** ACM open, mixer construction and
   `WaveOutEvent.Init/Play` ran on the main thread, and `Update` took the mixer lock also held by the audio
   thread during chunk reads. **Fix:** move the whole start into the worker thread (with cancellation on track
   change), make mixer control fields volatile/lock-free, keep the lock only in `Read`/`Dispose`.
4. **Music cuts off abruptly on death/exit/restart, sometimes still at ~30% volume.** **Cause:** (a)
   `SceneManager.sceneUnloaded` fires before the game's `StopSound(fake, 1.5)` / `AmbienceTrack.OnDestroy`, and
   the first version stopped immediately on `sceneUnloaded`; (b) `WaveOutEvent.Stop()` resets winmm and drops
   buffers that are still queued (200 ms). **Fix:** fade out (default 1.5 s, clamp 0.05..5 s) on
   `sceneUnloaded`, use a smoothstep amplitude curve, ignore the later `StopSound(fake)` while stopping, and
   dispose the output only after a 0.35 s drain window following `Finished`; a new `PlayEvent` still cancels
   the old track immediately.
5. **Pause menu either keeps the replacement at full volume or stops it entirely.** **Cause:** the assumption
   that pause calls `PauseAllSound` / posts `General_SFX_PauseAll` is wrong (dead code, events exist in no
   bank); `PauseUIPanel` posts `MenuPauseSFX` / `MenuResumeSFX`, which in Wwise pause all buses except
   `BGM`/`EnvirAMB`/`UI` and lower the `GamePlay` bus by 10 dB for 1 s. **Fix:** intercept `MenuPauseSFX` /
   `MenuResumeSFX` in the `PlaySound` prefix, duck/restore the replacement by -10 dB (0.31622777) over 1 s, and
   still let the Wwise event play. Keep `Pause With Game` as the toggle name for this duck.
6. **Replacement ignores the in-game music and master sliders.** **Cause:** the sliders post Wwise RTPCs
   (`Global_Game_Volume`, `BGM_Volume`); the NAudio player never sees them. **Fix:** prefix
   `GamePreferenceManager.SetMasterVolume` / `SetBGMVolume` (private static, 0..10), store master and BGM
   separately, and multiply `(master/10) × (bgm/10)` into the player gain every frame (`Follow Game Volume`).
7. **A track keeps playing after the game object that started it is destroyed.** **Cause:** `AmbienceTrack.OnDestroy`
   calls `AkSoundEngine.StopPlayingID(_playID, 1500)` directly and never goes through `SoundManager.StopSound`.
   **Fix:** prefix `AmbienceTrack.OnDestroy`, read `_playID` with `AccessTools.Field`, and stop the player
   with a 1.5 s fade when it carries the fake ID prefix.
8. **Frame rate collapses in phase 3 of modded Eigong (EigongPrime) with `ObserverLog` on.** **Cause:** that mod
   re-posts `PlayAmbience 'BGM_Boss_A11_P2'` → `SetBGMState EventStat` → `PlaySound 'BGM_Volume_AMB_Done'` every
   frame; logging each with a fresh stack trace and synchronous file writes produced ~3000 lines in one phase.
   **Fix:** suppress identical consecutive observer lines per channel for 3 s with a repeat summary, build the
   stack only when a line is written, and skip the per-frame `PlayTimes` RTPC. Also map `BGM_Boss_A11_P2` if you
   want replacement there: vanilla never posts it, EigongPrime re-points the phase-3 `AmbienceSource` to it.
9. **After a Thunderstore/Gale install every MGR track is skipped: `no audio files found ('audio/...')`.** **Cause:**
   Gale/r2modman flatten folders they do not recognize inside `BepInEx\plugins\<pkg>`; `audio\track.mp3` (and
   `ExamplePack\audio\...`) ends up directly next to `pack.json` / the DLL. **Fix:** ship flat packs (MP3 next
   to `pack.json`), add a basename fallback in `ResolveFile`, and update the PackTool import to copy files next
   to `pack.json` and store only the file name.
10. **The bundled `ExamplePack` starts overriding real packs after Gale unpacks it.** **Cause:** "bundled" was
    detected by path prefix, but flattened `ExamplePack\pack.json` lands in the plugin folder itself (same
    path), so it was treated as a regular pack with default priority 1. **Fix:** count an equal path as bundled,
    keeping its default priority 0 so user packs win.
11. **`BGM_Boss_A11_End` plays the whole P3 loop or the wrong part.** **Cause:** it is a separate one-shot
    event for the ~15.5 s ending segment after phase 3, not a phase track. **Fix:** map it to P3's audio file
    with `"loop": "once"` and a `start` inside the track where the final segment begins (e.g. 160.02 s in the
    MGR P3 edit); `region` mode ignores `end`, so use `once` for segments.
12. **A pack works alone but silently loses to another pack.** **Cause:** several packs can map the same event;
    higher priority wins and an equal-priority tie goes to the pack lower in the Configuration Manager list
    (alphabetical by label). **Fix:** read the `Conflict ...: winner ...; overridden ...` line in the log, and
    adjust the `[Music Packs]` switch/priority. Remember the bundled ExamplePack is priority 0 and normal packs
    default to 1.
13. **A config value shown as `1,5.0` in Configuration Manager, or a pack float breaks JSON on a Russian PC.**
    **Cause:** the stock range drawer appends `.0` to `1,5` from the current culture, and `ToString()` on floats
    emits commas. **Fix:** custom drawer formatting with `CultureInfo.InvariantCulture` (parse accepts comma or
    dot, round to 3 decimals), and write `pack.json` with a hand-written invariant-culture serializer, UTF-8
    without BOM, LF.
14. **PackTool stays ~49 MB even with `PublishTrimmed=true`.** **Cause:** with `TrimMode=partial` on .NET SDK
    9.0.321 / runtime pack 9.0.23 the WinForms assemblies (`System.Windows.Forms.dll` 13.8 MB and friends) are
    not marked trimmable and are copied whole; only the BCL shrinks. **Fix:** `TrimMode=full` +
    `_SuppressWinFormsTrimError=true` + self-contained single-file + `SatelliteResourceLanguages=en` +
    `UseSystemResourceKeys=true` → 24.8 MB. Do not enable `InvariantGlobalization` (breaks language detection and
    fails selftest), and avoid reflection-based `JsonSerializer.Serialize` (replaced by a manual writer so the
    trimmer cannot strip it).
15. **Thunderstore refuses or misresolves a pack after the mod version changes.** **Cause:** Thunderstore
    dependencies are exact `Namespace-Package-Version` strings; the MGR package requires
    `GrihaDash78-MusicChanger-1.0.3`. **Fix:** bump and rebuild both packages together (or consciously pin the
    old version); after editing a payload, check the zip contents — a rebuild that recreates `payload\` once
    dropped `CHANGELOG.md` until restored.
16. **`tcli publish` hangs on chunk upload with `SocketException 10060` to `fra1.digitaloceanspaces.com:443`.**
    **Cause:** the local ISP blocked that DigitalOcean region IP; authentication and the presigned upload URL
    worked, and the host was reachable from external probes and other regions. **Fix:** upload the built zips
    through the Thunderstore website or a VPN/proxy; nothing was wrong with the packages.
17. **The game starts with the old DLL after a rebuild, or the deploy script cannot overwrite it.** **Cause:**
    `NineSols.exe` still holds `NineSolsMusicReplacer.dll` open, or the old pack folder name still exists so the
    plugin loads twice. **Fix:** close the game before deploying, and rename/remove legacy plugin folders when
    the folder name changes.
18. **A hand-extended `events.txt` in the Testing profile is back to 12 events after deploy.** **Cause:**
    `deploy_testing.ps1` overwrites `ExamplePack\events.txt` from the repo copy. **Fix:** keep the extended
    list elsewhere (here: a temp copy) and restore it after deploy, or sync the repo copy deliberately.
19. **Two music mods both audible, or a bank mod's theme ignores packs.** **Cause:** Yukikaco-MuteSound plays
    its own MP3s alongside (no Wwise conflict), while Gogas1-TPoVMod loads its own Wwise bank with custom event
    names (`TPoV_Replacement1`, ...). **Fix:** for TPoV-style mods, map their event names in a pack if you want
    replacement; their bank still loads and plays unreplaced events. Don't expect a pack to silence a mod that
    bypasses `SoundManager`.

## Assets
- Plugin, PackTool, loaders, mixer and docs were written for this project (MIT, GitHub
  `GrihaDash78/NineSols-MusicChanger`); no game files, extracted audio or decompiled code are shipped.
- The example pack ships one royalty-free MP3 (trimmed) next to its `pack.json`; the MGR boss pack is a
  separate Thunderstore fan package (10 MP3s, tracks by their original rights holders, with a disclaimer and no
  music in the GitHub repo). Package icons are the author's 256×256 images. No image/audio generation tools
  were used, and no game audio was re-encoded.

## Cost and time
- About a week of sessions (2026-12-22 to 2026-12-28): recon and decompilation of the audio classes, first
  working replacement on day 1, then streaming/loop/gain/PackTool/BIE polish, release packaging and a flat-layout
  fix after Thunderstore feedback. In-game tuning of loops, `gainDb` and the final Eigong start point was done
  by the human by ear over several test cycles. No paid API spend.

## Open questions
- Should there be a crossfade between two replacement tracks, and a separately controllable BGM2 layer? Currently
  there is one player, a hard switch (old track cut, new one fades in) and scene unload fades everything.
- The optional vocal layer is tested only in the offline harness, not in a real playthrough; OGG/FLAC sources are
  not supported yet.
- `gainDb` values were tuned by ear; automatic loudness matching against the original WEM segments (a LUFS
  helper was only drafted) would make packs sound consistent out of the box.
- Wwise Interactive Music beat-synced transitions and stingers are not reproduced; replacement loops are plain
  sample loops at the pack's `loopStart` / `loopEnd`.
- Mapping custom events from bank-based mods (TPoVMod) should work through pack entries but was never tested
  with that bank loaded.
- Linux/Proton and macOS are untested (winmm output is Windows-only; NAudio would need another output device),
  and a clean Gale installation by a third party was not observed.
