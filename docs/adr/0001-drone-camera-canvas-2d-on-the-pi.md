# Drone camera in plain Canvas 2D, rendered on the Pi, no engine

**Status:** the approach is accepted. The performance model is provisional until [Measure the prototype on the real Raspberry Pi 3](https://github.com/chethan123/HorseRiding/issues/4) closes, and [Visual and audio budget for the Pi](https://github.com/chethan123/HorseRiding/issues/7) records the measured budget. Revisit this ADR if no configuration passes that measurement's pass line.

The game must run in Chromium on a Raspberry Pi 3 (1 GB). The view is a Drone camera close behind the Player's Bike, looking down the Route (Road Rash style), not an overhead map. We draw it with plain Canvas 2D: the world is flat ground plus vertical building faces, projected with a camera that turns but doesn't tilt (fixed horizon), so every frame is filled polygons and scaled sprites drawn once at startup. The internal resolution is low and scaled up to the screen. TypeScript, no game engine, a steady 30 fps target. The whole game runs in the Pi's browser; a server, if any, only hosts files.

## Considered Options

- **Flat overhead view that turns with the Bike**: built first in the prototype, rejected by the user because it doesn't read as riding a bike.
- **WebGL** (version 1.0 on the Pi 3's VideoCore IV): not chosen, because a flat-ground world doesn't need 3D and Canvas 2D is simpler. Not measured. [Research](https://github.com/chethan123/HorseRiding/issues/5) found no blocklist entry for the Pi's GPU in Chromium 156. It is the fallback renderer if Canvas 2D can't hold the frame rate; the seam between simulation and rendering keeps that swap contained.
- **Server-side simulation, Pi only draws**: rejected. Drawing is the Pi's main cost, so this adds input lag for almost no saving.
- **Server-side rendering streamed as video**: rejected. Pi 3 Chromium decodes WebRTC video largely in software, and the round-trip lag hurts a combat racer.
- **Game engine (Phaser etc.)**: rejected for size and runtime overhead on a 1 GB device.

## Consequences

- The simulation stays 2D (positions on the ground, distance along the Route, sideways offset); only rendering is in perspective. Swapping the renderer doesn't touch the race rules.
- **Measured so far, only by proxy**: headless Chromium on a cloud server, software rendering, CPU throttled 12×. Not a Pi. Script time is about a third of a frame and doesn't change with resolution; the rest is native drawing work that grows with pixel count. Lowering the internal width from 480 to 320 raised the frame rate by about 17–22% at the same detail level. Both resolution and the number of draw calls are levers. How this transfers to the Pi's GPU path is unmeasured.
- Pattern fills (textures) were about 3× slower in software rendering and are left out for now. Re-test on the Pi before ruling them out for good.
- Raspberry Pi's own Chromium build keeps GPU acceleration on the Pi 3 by reverting an upstream removal. A future update could drop it, so plan for the software path as the floor.
