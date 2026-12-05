# Nintendo game engines and platform middleware

There is no evidence for one engine shared by every Nintendo game. Nintendo is a platform holder,
publisher and developer; games on its systems also come from partner studios and use studio-owned
engines or third-party middleware. Identify the engine per game and version rather than assigning
`Nintendo Proprietary Engine` based only on the platform or publisher.

## NintendoWare Bezel Engine

Nintendo describes Bezel as a game engine developed to make Nintendo-platform development easier
for external studios. Its official developer profile says it was ready for the Switch launch and
was adopted by multiple titles. Nintendo's 2018 Game Creators Conference session calls Bezel
middleware; the 2019 session documents its Lua scripting feature. These descriptions are compatible:
Bezel is a shared Nintendo engine/middleware package, not proof that every Nintendo-developed game
uses it.

The [Super Mario Wiki's Bezel Engine page](https://www.mariowiki.com/NintendoWare_Bezel_Engine)
attributes Bezel to titles including *Super Mario Bros. 35*, *WarioWare: Get It Together!* and
*WarioWare: Move It!*; for these entries it cites the games' Nintendo Switch software-information
IP notices. This is a community-maintained index, not a Nintendo compatibility list. Check the
specific edition's own notice before treating an individual title attribution as confirmed.

## Retro Studios' RUDE engine

Former Retro Studios engineers discussed the engine used on the *Metroid Prime* trilogy in a
2023 [Kiwi Talkz interview](https://www.youtube.com/watch?v=2llkSEnRnl4). A
[GoNintendo summary](https://gonintendo.com/contents/14724-former-retro-studios-devs-discuss-the-strengths-of-their-rude-game-engine)
calls it RUDE and expands that name as "Retro Universal Design Engine". This is useful
first-hand testimony relayed through a secondary source; no public Retro or Nintendo technical
document confirming the expansion was found. The interview supports the trilogy, but does not by
itself establish that later remasters or other Retro games use the same engine version.

## Partner engines and middleware

- Nintendo's [developer tools and middleware page](https://developer.nintendo.com/tools) lists
  Unity as one of several middleware options for Nintendo platforms. Platform support does not
  establish that a particular Nintendo game uses Unity.
- The community [Mercury Engine Data Structures project](https://github.com/randovania/mercury-engine-data-structures)
  documents formats for *Metroid: Samus Returns* and *Metroid Dread*. This is evidence for a
  partner-studio engine family, not a Nintendo-wide engine.
- Nintendo's platform SDK and graphics interfaces are not themselves a game engine. Do not treat
  SDK names, APIs, archive formats or middleware notices as interchangeable engine names.

## How to record a Nintendo title

1. Pin the exact title, platform, region and update. A port, remaster or sequel can change engines.
2. Prefer developer interviews, official technical sessions, title-specific software notices and
   reproducible file-format documentation. Record whether the source is first-hand, official or
   community-maintained.
3. Use a studio-qualified label such as `Retro Studios proprietary (RUDE)` only when supported.
   Otherwise record `custom (studio; name unknown)` or `unknown`, with the evidence gap in the notes.
4. Do not infer a 3D model format from an engine, archive or executable name. Record the model
   format separately and only when a specific model file type is documented.

## Sources and confidence

| Claim | Evidence | Confidence |
|---|---|---|
| Bezel is a Nintendo engine package for platform developers | [Nintendo developer profile](https://www.nintendo.co.jp/jobs/keyword/53.html) (Japanese, primary); [Game Creators Conference 2018 session](https://gc-conf.com/event_2018) (Nintendo presenters) | High |
| Bezel includes Lua scripting | [Game Creators Conference 2019 session](https://gc-conf.com/event_2019/index.html?session=show#19) (Nintendo presenters) | High |
| RUDE was used on the *Metroid Prime* trilogy | Former-developer interview linked above and its [GoNintendo summary](https://gonintendo.com/contents/14724-former-retro-studios-devs-discuss-the-strengths-of-their-rude-game-engine) | Medium |
| Unity is among the middleware options for Nintendo platforms | [Nintendo developer tools page](https://developer.nintendo.com/tools) (primary) | High |
| Mercury Engine formats occur in *Samus Returns* and *Dread* | [Mercury Engine Data Structures](https://github.com/randovania/mercury-engine-data-structures) (community technical reference) | Medium |
