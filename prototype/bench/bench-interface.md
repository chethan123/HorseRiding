# The bench interface

What the runner, `hrbench.py`, needs from the bench page, `race-feel.html`, and what the page reports. It's for whoever changes either one. [Turn the prototype into a Pi benchmark](https://github.com/chethan123/HorseRiding/issues/14) built it.

- [`test/fake-bench.html`](test/fake-bench.html) is a stand-in that implements the same interface.
- `test/dry-run.sh` checks the runner against either page without a Pi.

## URL settings

- **`bench=1`** rides the bench script. The autopilot rides a fixed, seeded 180-second Race in three phases:
  1. the start pack, for the first 60 seconds
  2. a mid-race stretch
  3. from 144 seconds, a Chase with 4 Cops alongside

  The simulation runs in fixed steps on simulated time, so every machine sees the same scene. In bench mode the page:
  - ignores game keys
  - starts its sound without a key press (the runner starts Chromium with `--autoplay-policy=no-user-gesture-required`)
  - asks for a screen wake lock
  - doesn't let the Player crash, so every run rides the whole script
  - ends on a screen showing the result as one block of JSON
- **`races=N`** rides N Races back to back through the Retry path. Every Race rides the same scene. The page reads the JS heap after each Race, calling `gc()` first when it exists. The runner provides `gc()` for the soak.
- **`loop=1`** repeats the Race without ending, for warm-ups.
- **`keys=1`** opens the key test.
- **Toggles:**
  - `windows`, `trees`, `lamps`, `skyline`, `banding`, `hud` and `shadows`, each `=1` or `=0`. These override `lite=1`.
  - `far=<units>`, the draw distance
  - `w=<width>`, the canvas width
  - `fps=30`, which draws on every second display refresh
  - `step=fixed`, which simulates in fixed steps, 60 a second
  - `latency=interactive` or `latency=playback`, the AudioContext's latency hint

  `bench=1` implies `fps=30&step=fixed` unless the URL says otherwise.
- **With neither `bench` nor `keys`**, the game opens on the Title screen for a human to play. Adding `autostart=1` starts the Race without pressing Enter, and the autopilot rides it, so a dry run ends by itself.
- **`dur=<seconds>`** shortens the bench script, for tests only: results from a shortened script aren't comparable.

## `window.__bench`

The page keeps this object up to date:

- **`readyAt`:** epoch milliseconds when the first frame was drawn (`performance.timeOrigin + performance.now()`).
- **`startedAt`, `endedAt`:** epoch milliseconds when the measured Races started and ended.
- **`progress`:** `{t, phase, race, races}`. That's the seconds into the Race; the phase (`start`, `mid` or `chase`, then `done`); and which Race of how many.
- **`done`:** true once `result` is ready.
- **`error`:** a message, if the bench failed.
- **`result`:** the JSON the end screen shows. The runner reads these fields:
  - frames: `frames.shareOver35`, `frames.over100After5s`, `frames.p50Ms`, `frames.p95Ms`, `frames.p99Ms` and `frames.maxMs`
  - by phase: `phases.<phase>`, with the same frame fields
  - script time: `scriptMs.p50` and `scriptMs.p95`
  - JS heap: `heap.startBytes`, `heap.endBytes` and `heap.looksBucketed`
  - sound: `audio.state`
  - each Race: `races[]`, with `heapBytes` and `endedAt`

  Everything else is saved unread. The rest is for [Visual and audio budget for the Pi](https://github.com/chethan123/HorseRiding/issues/7):
  - **`drawCalls`:** per frame, the mean, 95th percentile and maximum of:
    - `fill`, `stroke`, `drawImage`, `fillText` and `fillRect` calls
    - `pathVertices`: `moveTo` and `lineTo` points, plus 4 for each `rect`
    - `arcs`: arcs and ellipses
    - `objects`: the buildings, street dressing, vehicles and riders drawn

    `phases.<phase>.drawCalls` has the mean for each phase.
  - **`scriptMs`:** also the mean and maximum. Script time is the update and the canvas calls, not the drawing Chromium does afterwards.
  - **`heap.allocBytesPerFrame`:** bytes allocated per frame. It's the heap's growth between samples two frames apart, leaving out spans with a garbage collection.
  - **`audio`:** `latencyHint`, `baseLatency` and `outputLatency`, plus:
    - `playoutStats`: Chromium's glitch counts, when the browser has them
    - `sfxStarted` and `maxSimultaneousSfx`: how many sound effects started, and the most at once
  - **`env`:**
    - the user agent
    - the canvas, window and screen sizes, and `dpr`
    - `navToFirstFrameMs`
    - `rafHz`: the median rate `requestAnimationFrame` ran at, which is the display's refresh rate if the page kept up
    - `wakeLock`: whether the screen wake lock was held
  - **`settings`, `startedAt` and `wallClockS`:** the settings that applied, and when the run started and how long it took.
  - **`sim`:**
    - `hz` and `steps`
    - `droppedS`: simulated time dropped when frames were too slow to catch up
  - **`races[]`:** also has, for each Race:
    - `simulatedS`
    - `distance`
    - that Race's frame figures
    - `checksum`: where everyone was at the end. With the same settings and Chromium version it's the same on every machine, which shows the Pi rode the same scene. A different Chromium version may differ in the last digits of `Math.sin`, which changes it.

### How frames are measured

- A frame interval is the time between two drawn frames, from their `requestAnimationFrame` timestamps.
- The first frame of each Race has no interval, so the reset between Races isn't measured.
- `over100After5s` and `maxAfter5sMs` count from the start of the bench. In `races[]` they count from the start of that Race.
- `maxMs` includes the first frames after the page loads, which are usually the slowest.

### In play mode

When the human's Race ends, the page fills in the same `result` with:

- `mode: "play"`
- `race: {busted, place, timeS}`
- no draw counts, phases or `races[]` entries

## `window.__keys`

On the key test:

- **`held`:** the key codes held now.
- **`seen`:** every combination of two or more keys held at once, with its codes sorted and joined with `+`.

## How the runner starts Chromium

- **Where:** on the Pi's desktop, Wayland or X11, full screen with `--kiosk`, in its own profile at `~/hr-bench/profile`.
- **Flags:**
  - `--remote-debugging-pipe`: DevTools over a pipe, so nothing listens on the network
  - `--enable-precise-memory-info`, so heap figures are exact
  - `--autoplay-policy=no-user-gesture-required`
  - flags that skip first-run screens and keyring prompts
- **For the soak:** `--js-flags=--expose-gc`, so the page can call `gc()` before reading the heap.
