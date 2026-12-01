# Chase camera in plain Canvas 2D, rendered on the Pi, no engine

The game must run in Chromium on a Raspberry Pi 3 (1 GB). The view is a drone camera close behind the Player's Bike, looking down the road (Road Rash style), not an overhead map. We draw it with plain Canvas 2D: the world is flat ground plus vertical building faces, projected with a yawing camera and a fixed horizon (no pitch), so everything is filled polygons and scaled pre-rendered sprites. Internal resolution is low (480×270 default) and scaled up; TypeScript, no game engine, steady 30 fps target. The whole game runs client-side; any server only hosts static files.

## Considered Options

- **Flat overhead view rotating with the Bike**: built first in the prototype, rejected by the user: it doesn't read as riding a bike.
- **WebGL 3D**: rejected. Pi 3 Chromium WebGL is weak and sometimes blocklisted, and a flat-ground world doesn't need it.
- **Server-side simulation, Pi only draws**: rejected. Drawing is the Pi's main cost, so this adds input latency for almost no saving.
- **Server-side rendering streamed as video**: rejected. Pi 3 Chromium decodes WebRTC largely in software, and round-trip lag hurts a combat racer.
- **Game engine (Phaser etc.)**: rejected for size and runtime overhead on a 1 GB device.

## Consequences

- Game simulation stays 2D (positions on the ground, Route distance and lateral offset); only rendering is perspective. A renderer swap does not touch race rules.
- Cost is dominated by the number of canvas draw calls, not pixel count: lowering resolution barely helps, so road bands are drawn as one polygon each and sprites are pre-rendered once.
- Per-pixel textures (pattern fills) are too expensive and are not used.
