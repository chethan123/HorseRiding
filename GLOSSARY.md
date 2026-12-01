# Bike Combat Racing

A browser game where motorbike riders race through a city, viewed from above, fighting each other and the police along the way.

## Language

**Bike**:
A motorbike ridden by any rider in a race.
_Avoid_: Horse, motorcycle, vehicle

**Route**:
The single fixed path through city streets that a race follows, from Start to Finish.
_Avoid_: Track, course, level, map

**Traffic**:
Civilian cars and vans driving along the Route in either direction. Not part of the race.
_Avoid_: NPC cars, civilians

**Obstacle**:
A stationary hazard on the Route, such as a parked car, barrier or oil patch.
_Avoid_: Hazard, prop

### Riders

**Player**:
The one human-controlled rider. The game is single-player.
_Avoid_: User, hero

**Rival**:
A computer-controlled rider competing in the race against the Player.
_Avoid_: Opponent, other player, bot, AI

**Cop**:
A police rider who chases the Player and is not competing in the race.
_Avoid_: Police, officer

### Combat

**Attack**:
A Punch or Kick thrown at the nearest rider alongside.
_Avoid_: Hit (a Hit is an Attack that connects), strike

**Punch**:
A quick, short-reach Attack that does little damage.

**Kick**:
A slower, longer-reach Attack that does more damage and shoves the target sideways.

**Health**:
How much punishment a rider can take before they Crash.
_Avoid_: HP, life, stamina

**Crash**:
A rider coming off their Bike, from running out of Health or hitting something too hard. The Player and Rivals lose time, then remount; a Cop who Crashes is out of the Chase.
_Avoid_: Fall, wipeout, knockdown

### Law

**Heat**:
How much police attention the Player has drawn by attacking other riders. Enough Heat brings Cops.
_Avoid_: Wanted level, aggression, notoriety

**Chase**:
The state of one or more Cops pursuing the Player.
_Avoid_: Pursuit, wanted

**Busted**:
The Player Crashing during a Chase. The race ends immediately as a loss.
_Avoid_: Arrested, caught, game over
