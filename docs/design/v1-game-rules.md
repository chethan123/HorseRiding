# v1 game rules

The agreed rules for v1 of the bike combat racer, from the design session with the user on 2026-12-01, plus changes the user made while the prototype was built. Terms are defined in [GLOSSARY.md](../../GLOSSARY.md). Rendering and platform decisions are in [docs/adr/](../adr/).

How to use this file:

- Each rule has a stable ID. Backlog issues cite the IDs they implement and quote the rule text in their acceptance criteria.
- Rules say *what* happens. Numbers are in [Tuning values](#tuning-values); they're set by playtesting and will change.
- A rule changes only through a decision the user makes: on the [wayfinder map](https://github.com/chethan123/HorseRiding/issues/3), or on an issue the user resolves. Where the user chose against a recommendation, the rejected option is noted, so nobody "fixes" it back.
- [Open questions](#open-questions) lists what isn't decided yet and which ticket settles it. Until then the rule is undecided: don't infer it from the prototype.
- *(inferred)* marks a detail the planning agent inferred from the agreed rules or the prototype rather than one the user stated. The user confirms these by merging this file; a later decision can change them.

## Scope

- **SCOPE-1**: A single-player motorbike Race through a city. Every other Rider is computer-controlled. No local or online multiplayer.
- **SCOPE-2**: A session is one Race. No series, prize money or upgrades.
- **SCOPE-3**: One hand-built Route, described in a data format that makes adding more Routes easy. More Routes, generated Routes and shortcuts are later work.
- **SCOPE-4**: Played with a keyboard in Chromium on a Raspberry Pi 3 (1 GB).
- **SCOPE-5**: An original game in the Road Rash genre, gritty arcade look included, not a recreation of Road Rash itself: none of its names, characters, art, music or levels *(inferred)*.

## Race

- **RACE-1**: The Route is a fixed path through city streets from Start to Finish, with real corners and junctions; there are no laps. Barriers stop Riders leaving it, and side streets at junctions are closed *(inferred, from the prototype)*.
- **RACE-2**: A Race has 8 Riders at the Start: the Player and 7 Rivals.
- **RACE-3**: A Race takes about 3 minutes.
- **RACE-4**: The Race ends when the Player crosses the Finish. Rivals still racing are ordered by distance along the Route; Rivals that have finished are ordered by finishing order *(inferred)*.
- **RACE-5**: Rivals get gentle Catch-up: a Rival far behind the Player gets a small speed boost, and one far ahead eases off slightly. It stays small enough that riding well clearly wins.

## Riding

- **RIDE-1**: ↑ throttle, ↓ brake, ← and → steer. No reverse and no manual gear changes.

## Attacks

- **ATK-1**: The Player has two Attacks: Punch (Z) and Kick (X).
- **ATK-2**: A Punch is quick, with short reach and low damage, and makes the target wobble slightly.
- **ATK-3**: A Kick has a slower wind-up, longer reach and more damage, and shoves the target sideways, into Traffic or walls.
- **ATK-4**: An Attack aims automatically at the nearest Rider alongside, on the left or the right. There are no separate left and right Attack keys.
- **ATK-5**: Rivals attack whoever is alongside them: the Player or another Rival. Each Rival has a Temperament, from aggressive to just racing, that sets how often it picks fights *(inferred: how the Temperament acts)*.
- **ATK-6**: Cops chase only the Player and ignore fights between Rivals. They attack only the Player *(inferred)*.
- **ATK-7**: The Player can attack Cops.
- **ATK-8**: Nobody can attack Traffic *(inferred: Attacks aim at Riders)*.

## Health and Crashes

- **CRASH-1**: Every Rider has Health, and Hits reduce it.
- **CRASH-2**: A Rider Crashes when Health runs out from Hits, or when it hits Traffic, a wall or an Obstacle too hard at speed.
- **CRASH-3**: Hitting Traffic or an Obstacle affects Rivals and Cops the same way it affects the Player.
- **CRASH-4**: After a Crash, the Player or a Rival loses about 3 seconds (see Tuning values), then Remounts, back on the Route facing forward, with partial Health.
- **CRASH-5**: A Cop who Crashes doesn't Remount; it's out of the Chase.

## Heat, Chases and Busted

- **HEAT-1**: Only the Player has Heat. Every Hit the Player lands on a Rival raises it. A Kick raises it more than a Punch, and a Hit on a Cop raises it the most.
- **HEAT-2**: Heat cools over time while the Player isn't fighting.
- **HEAT-3**: When Heat passes a threshold, Cops arrive and chase the Player. More Heat brings more Cops.
- **HEAT-4**: A Chase brings 2 to 4 Cops. *Working assumption: stated in the design session when sizing the Race, which the user accepted; [Settle the open Chase, Crash and Health rules](https://github.com/chethan123/HorseRiding/issues/15) confirms or changes it.*
- **CHASE-1**: A Chase ends at the first of these:
  - (a) every chasing Cop has Crashed;
  - (b) the Player outruns the Cops: a Cop who loses sight of the Player for about 5 seconds (see Tuning values) gives up;
  - (c) Heat cools down while the Player isn't fighting;
  - (d) the Player crosses the Finish.
- **CHASE-2**: When every chasing Cop has Crashed, Heat resets to zero. *The user chose this over the recommended "reinforcements arrive after a delay while Heat stays high".*
- **CHASE-3**: Crossing the Finish during a Chase is a normal finish.
- **BUST-1**: If the Player Crashes while a Cop is chasing, the Player is Busted. The Race ends immediately as a loss, and the Player can retry.
- **BUST-2**: A Busted Player has no finishing Position *(inferred from FLOW-2)*.

## Road

- **ROAD-1**: Civilian Traffic (cars and vans) drives along the Route in both directions. It isn't part of the Race.
- **ROAD-2**: The Obstacles are parked cars, roadworks barriers and oil patches.
- **ROAD-3**: No pedestrians.

## Controls, screens and HUD

- **CTRL-1**: Z Punch, X Kick, Esc or P pause. The riding keys are in RIDE-1.
- **FLOW-1**: Title (press Enter) → Countdown (3-2-1) → Race → Results → Retry, or back to Title.
- **FLOW-2**: Results show the Player's finishing Position and race time, or BUSTED.
- **HUD-1**: During a Race the HUD shows:
  - Position (such as "3rd / 8") and race time
  - speed
  - a Health bar
  - a Heat meter that flashes when Cops are coming
  - arrows pointing to chasing Cops who are off-screen
  - a progress strip along the Route

  There's no minimap.

## Sound

- **SND-1**: The engine sound is generated live (Web Audio), not played from recordings. Its pitch follows the revs, with automatic gear changes. It growls under throttle and burbles while coasting.
- **SND-2**: Tyres screech under hard braking, or sharp steering at speed.
- **SND-3**: Thuds for Punches and Kicks, a crunch for a Crash, and a siren that gets louder as Cops close in.
- **SND-4**: Only the Player's engine is fully modelled. Rivals and Traffic get short pass-by sounds.

## Look

- **LOOK-1**: The view is a Drone camera close behind the Player's Bike (ADR 0001). *Changed during prototyping: an overhead view was built first, and the user rejected it.*
- **LOOK-2**: Riders look like real motorbike riders on real bikes, in the spirit of the genre (the user's words: "look like real bike", "look like bike rider"). The prototype's leather jackets and helmets are one take on that *(inferred)*. The art approach is decided in [Art for v1](https://github.com/chethan123/HorseRiding/issues/11).

## Tuning values

Filled in by [Playtest the race feel](https://github.com/chethan123/HorseRiding/issues/6). These are initial values; Pi checkpoints during the build may change them. Every value has a unit.

| Value | Unit | Value now | Set by |
|---|---|---|---|
| *(empty until the playtest closes)* | | | |

## Open questions

| Question | Settled by |
|---|---|
| When a Chase starts; which Cops make a Crash a Bust; whether Crashed Cops are replaced; how many Cops; Heat after outrunning; whether a Cop's own Crash counts for CHASE-2 | [Settle the open Chase, Crash and Health rules](https://github.com/chethan123/HorseRiding/issues/15) |
| Health regeneration; Remount Health and position; a moment of invulnerability; whether scrapes cost Health; what "too hard" means; oil; which side an Attack goes to; finishing edge cases; the Player's grid slot; whether retries are identical | [Settle the open Chase, Crash and Health rules](https://github.com/chethan123/HorseRiding/issues/15) |
| What ends an unfinished Race; pause options and focus loss; Route picker (the design session first said "pick the Route", before settling on one Route); settings or volume screen; the game's name; best time; HUD layout and messages; Rival pass-by sounds in v1; debug overlay | [Race flow, screens, HUD and presentation scope](https://github.com/chethan123/HorseRiding/issues/16) |
| Rider or Cop counts, if the Pi can't hold the frame rate (would change RACE-2 or HEAT-4); the Traffic count isn't a rule | [Visual and audio budget for the Pi](https://github.com/chethan123/HorseRiding/issues/7), with the user's explicit yes |
| Controls, if the Pi's keyboard drops a key combination | [Measure the prototype on the real Raspberry Pi 3](https://github.com/chethan123/HorseRiding/issues/4) |
