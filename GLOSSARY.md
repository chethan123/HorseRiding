# Bike Combat Racing

A browser game where motorbike riders race through a city, seen from a drone camera just behind the Player, fighting each other and the police along the way.

## Language

### Race

**Race**:
One run of the Route by every Rider, from the end of the Countdown until the Player finishes or is Busted. A session is one Race.
_Avoid_: Run, round, level, match

**Route**:
The single fixed path through city streets that a Race follows, from Start to Finish.
_Avoid_: Track, course, level, map

**Start**:
The grid at the beginning of the Route where Riders line up before the Countdown.
_Avoid_: Starting line, spawn

**Finish**:
The line at the end of the Route. The Player crossing it ends the Race.
_Avoid_: Goal, end

**Countdown**:
The 3-2-1 before a Race begins, while Riders wait at the Start.

**Position**:
The Player's or a Rival's place in the Race order, such as 3rd of 8: by finishing order once finished, otherwise by distance along the Route.
_Avoid_: Rank, place

**Results**:
The screen after a Race, showing the Player's Position and time, or Busted.
_Avoid_: Scoreboard, leaderboard

**Catch-up**:
The small speed adjustment that keeps Rivals near the Player: a boost when far behind, easing off when far ahead.
_Avoid_: Rubber-banding

**Traffic**:
Civilian cars and vans driving along the Route in either direction. Not part of the Race.
_Avoid_: NPC cars, civilians

**Obstacle**:
A stationary hazard on the Route, such as a parked car, barrier or oil patch.
_Avoid_: Hazard, prop

### Riders

**Rider**:
Anyone on a Bike in a Race: the Player, a Rival or a Cop.
_Avoid_: Racer (Cops aren't racing), driver

**Bike**:
A motorbike ridden by a Rider.
_Avoid_: Horse, motorcycle, vehicle

**Player**:
The one human-controlled Rider. The game is single-player.
_Avoid_: User, hero

**Rival**:
A computer-controlled Rider competing in the Race against the Player.
_Avoid_: Opponent, other player, bot, AI

**Temperament**:
A Rival's fixed disposition, from aggressive to just racing, which sets how often it picks fights.
_Avoid_: Aggression, personality, mood

**Cop**:
A police Rider who chases the Player and is not competing in the Race.
_Avoid_: Police, officer

### Combat

**Attack**:
A Punch or Kick thrown at the nearest Rider alongside.
_Avoid_: Strike

**Hit**:
An Attack that connects. A Hit does damage; a Hit by the Player raises Heat.
_Avoid_: Strike, blow

**Punch**:
A quick, short-reach Attack that does little damage.

**Kick**:
A slower, longer-reach Attack that does more damage and shoves the target sideways.

**Health**:
How much punishment a Rider can take before they Crash.
_Avoid_: HP, life, stamina

**Crash**:
A Rider coming off their Bike, from running out of Health or hitting something too hard. The Player and Rivals lose time, then Remount; a Cop who Crashes is out of the Chase.
_Avoid_: Fall, wipeout, knockdown, knocked off

**Remount**:
Getting back on the Bike after a Crash: back on the Route facing forward, with partial Health. Only the Player and Rivals Remount.
_Avoid_: Respawn, reset

### Law

**Heat**:
How much police attention the Player has drawn by landing Hits on other Riders. Enough Heat brings Cops.
_Avoid_: Wanted level, notoriety

**Chase**:
The state of one or more Cops pursuing the Player.
_Avoid_: Pursuit, wanted

**Busted**:
The Player Crashing during a Chase. The Race ends immediately as a loss.
_Avoid_: Arrested, caught, game over

### Presentation

**Drone camera**:
The view from just behind and above the Player's Bike, looking down the Route.
_Avoid_: Chase camera (a Chase is the police pursuit), follow camera, third-person view
