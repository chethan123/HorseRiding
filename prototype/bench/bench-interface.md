# The bench interface

What the runner, `hrbench.py`, needs from the bench page, `race-feel.html`. It's for whoever builds or changes the bench ([Turn the prototype into a Pi benchmark](https://github.com/chethan123/HorseRiding/issues/14)).

- [`test/fake-bench.html`](test/fake-bench.html) is a working example.
- `test/dry-run.sh` checks the runner against either page without a Pi.

## URL settings

- **`bench=1`** rides the fixed, seeded autopilot Race. In bench mode the page:
  - ignores game keys
  - starts its sound without a key press (the runner starts Chromium with `--autoplay-policy=no-user-gesture-required`)
  - asks for a screen wake lock
- **`races=N`** rides N Races back to back through the Retry path. It reads the JS heap after each Race, calling `gc()` first when it exists. The runner provides `gc()` for the soak.
- **`loop=1`** repeats the Race without ending, for warm-ups.
- **`keys=1`** opens the key test.
- **Feature toggles**, such as `windows=1`, override `lite=1`.
- **With neither `bench` nor `keys`**, the game opens on the Title screen for a human to play. Adding `autostart=1` starts the Race without pressing Enter, for dry runs.

## `window.__bench`

The page keeps this object up to date:

- **`readyAt`:** epoch milliseconds when the first frame was drawn (`performance.timeOrigin + performance.now()`).
- **`startedAt`, `endedAt`:** epoch milliseconds when the measured Races started and ended.
- **`progress`:** `{t, phase, race, races}`. That's the seconds into the Race; the phase (`start`, `mid` or `chase`); and which Race of how many.
- **`done`:** true once `result` is ready.
- **`error`:** a message, if the bench failed.
- **`result`:** the JSON the end screen shows. The runner reads these fields:
  - frames: `frames.shareOver35`, `frames.over100After5s`, `frames.p50Ms`, `frames.p95Ms`, `frames.p99Ms` and `frames.maxMs`
  - by phase: `phases.<phase>`, with the same frame fields
  - script time: `scriptMs.p50` and `scriptMs.p95`
  - JS heap: `heap.startBytes`, `heap.endBytes` and `heap.looksBucketed`
  - sound: `audio.state`
  - each Race: `races[]`, with `heapBytes` and `endedAt`

  Everything else is saved unread.
- **In play mode,** the page fills in the same `result`, with `mode: "play"`, when the human's Race ends.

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
