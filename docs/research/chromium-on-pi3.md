# What does Chromium on a Raspberry Pi 3 support?

Research for [issue #5](https://github.com/chethan123/HorseRiding/issues/5) (map: [#3](https://github.com/chethan123/HorseRiding/issues/3)).
Researched 2026-12-01. Target: Raspberry Pi 3 Model B (1 GB), current Raspberry Pi OS, Chromium, Canvas 2D + Web Audio, keyboard only.

Legend: **Confirmed** = read directly in a primary source (Raspberry Pi release notes, docs, package sources; Chromium source; MDN browser-compat-data; specs). **Uncertain** = inferred, secondary, or needs a measurement on real hardware.

## TL;DR

| Topic | Answer | Status |
|---|---|---|
| OS | Raspberry Pi OS **Trixie** (Debian 13), image 2026-11-30. Pi 3 supported by both the 32-bit (armhf) and 64-bit (arm64) images. | Confirmed |
| Chromium version | **156.0.8078.114** in the Raspberry Pi apt repo (built 2026-11-28), for armhf and arm64. | Confirmed |
| Chromium installed by default? | **No**, as of the 2026-11-30 image. Must be installed (`sudo apt install chromium` or the first-boot browser picker). | Confirmed |
| Desktop session | Wayland via **labwc** on all models, Pi 3 included. X11 still selectable but "not recommended". | Confirmed |
| JS / Canvas APIs | ES2022+ modules, OffscreenCanvas (2D), createImageBitmap, Path2D, `roundRect`, AudioWorklet are all far below v156. | Confirmed |
| GPU on Pi 3 | Pi's Chromium build forces `--enable-gpu-rasterization` and `--use-angle=gles`, and patches Chromium so the GLES2-only VideoCore IV keeps hardware acceleration (upstream drops it to software since M146). | Confirmed (config); real-world speed **uncertain** |
| Low memory | Chromium classifies any desktop with ≤ 2 GB RAM as a "low-end device". Trixie uses zram swap (zram+file) by default. | Confirmed |
| Audio stack | PipeWire (PulseAudio removed from image). Default output is HDMI; 3.5 mm jack is PWM-driven. No Pi-specific primary source on Web Audio latency. | Stack confirmed; latency **uncertain** |
| `file://` | ES module scripts fail over `file://` (opaque origin + modules need CORS). Classic scripts work. | Confirmed (mechanism); exact error **uncertain** without running it |
| Audio autoplay | `AudioContext` starts `suspended` until a user activation; `keydown` counts. Flag `--autoplay-policy=no-user-gesture-required` bypasses. | Confirmed |
| Kiosk | Official recipe: add a `chromium ... --kiosk` line to `~/.config/labwc/autostart`; desktop auto-login is on by default. | Confirmed |

## 1. OS release, architecture, compositor

**Current OS.** Raspberry Pi Imager's OS list offers "Raspberry Pi OS (64-bit)" and "Raspberry Pi OS (32-bit)", both "A port of Debian Trixie with the Raspberry Pi Desktop", release date 2026-11-30. Both list Pi 3 (`pi3-64bit`, `pi3-32bit`) as supported. The 64-bit one is the "(Recommended)" entry. Legacy Bookworm images are also still published. **Confirmed.**
Source: <https://downloads.raspberrypi.com/os_list_imagingutility_v4.json>

Trixie became the base on 2025-10-01 ("Based on Debian Trixie release"). Raspberry Pi says in-place upgrades from Bookworm are not supported: "As with all major version upgrades, we do not recommend or support attempting to upgrade a running Bookworm image." Simon Long (Raspberry Pi) says in the comments that Trixie "was tested on older hardware, all the way back to Pi 1." **Confirmed.**
Sources: <https://downloads.raspberrypi.com/raspios_armhf/release_notes.txt>, <https://www.raspberrypi.com/news/trixie-the-new-version-of-raspberry-pi-os/>

**32-bit vs 64-bit.** The Pi docs say the 64-bit version is "designed for newer Raspberry Pi models that have 64-bit processors, like Raspberry Pi 3, 4, and 5", and that the 32-bit version "uses less memory". **Confirmed** (docs wording). How much less RAM Chromium uses on armhf than on arm64 on a Pi 3 is **uncertain**; measure it.
Source: <https://github.com/raspberrypi/documentation/blob/develop/documentation/asciidoc/computers/os/rpi-os-introduction.adoc>

**Compositor.** The 2024-10-22 release notes say "labwc compositor now used as the default on all models of Raspberry Pi". The current docs say: "From Raspberry Pi OS Bookworm onwards, all Raspberry Pi models run Wayland using `labwc` by default", and "We don't recommend switching from Wayland to X because we aren't actively developing X11". X11 (Openbox) is still selectable in `raspi-config` under `6 Advanced Options > A7 Wayland > W1 X11`. When labwc became the default, Raspberry Pi said "labwc desktops run just as fast as X on older Raspberry Pi models". **Confirmed.**
Sources: release notes (above); <https://github.com/raspberrypi/documentation/blob/develop/documentation/asciidoc/computers/configuration/localisation.adoc>; <https://www.raspberrypi.com/news/a-new-release-of-raspberry-pi-os/>

## 2. Chromium version and packaging

- The Raspberry Pi archive has `chromium_156.0.8078.114-1~deb13u1+rpt1_{armhf,arm64}.deb` (Trixie) and `...~deb12u1+rpt1...` (Bookworm), timestamped 2026-11-28. Raspberry Pi tracks Debian's security updates closely, so expect the major version to follow Chrome stable. **Confirmed.** Source: <https://archive.raspberrypi.com/debian/pool/main/c/chromium/>
- Recent shipped versions in the release notes: 130 (2024-10), 135/136 (2025-05), 140 (2025-10), 142 (2025-11). **Confirmed.**
- **2026-11-30 image: "Chromium and Firefox browsers no longer installed by default"**. A browser-choice app installs one on demand. A kiosk image therefore needs `sudo apt install chromium` as an explicit setup step. The package was renamed from `chromium-browser` to `chromium` in 2024-10, and the command is `chromium`. **Confirmed.** Source: release notes.
- The Pi kiosk tutorial says Chromium "requires a Raspberry Pi 3 or newer with at least 1 GB of RAM". **Confirmed.** Source: <https://www.raspberrypi.com/tutorials/how-to-use-a-raspberry-pi-in-kiosk-mode/>

### Default command-line flags on Raspberry Pi OS (from the package source)

From `chromium_156.0.8078.114-1~deb13u1+rpt1.debian.tar.xz` (Raspberry Pi's packaging) and `rpi-chromium-mods_20261111`:

- `/etc/chromium.d/default-flags`: `--enable-gpu-rasterization`, `--no-default-browser-check`, `--disable-pings`, `--media-router=0`, `--show-component-extension-options`.
- `/etc/chromium.d/dev-shm`: adds `--disable-dev-shm-usage` when `/dev/shm` has < 3.8 GB free. On a 1 GB Pi this is always the case, so shared memory goes to `/tmp`.
- `/usr/bin/chromium` launcher: adds `--use-angle=gles` unless you pass `--no-gl-override`. It shows a warning dialog only when RAM ≤ 512 MB (skip it with `--no-memcheck`). On ≤ 512 MB it also adds `--ipc-connection-timeout=120`. These checks do not trigger on a 1 GB Pi 3.
- `rpi-chromium-mods` (`/etc/chromium.d/00-rpi-vars`): `--force-renderer-accessibility --enable-remote-extensions`.

**Confirmed.** Sources: <https://archive.raspberrypi.com/debian/pool/main/c/chromium/> (`.debian.tar.xz`), <https://archive.raspberrypi.com/debian/pool/main/r/rpi-chromium-mods/>

## 3. JS / ES and Canvas 2D support at Chromium 156

Every API below shipped in Chrome long before 156. Source: MDN browser-compat-data 8.1.11 (`chrome.version_added`). <https://github.com/mdn/browser-compat-data>

| Feature | Chrome since |
|---|---|
| `<script type="module">` / static `import` | 61 |
| dynamic `import()` | 63 |
| import maps | 89 |
| top-level `await` | 89 |
| public / private class fields | 72 / 74 |
| optional chaining, `??` | 80 |
| `Array.prototype.at`, `findLast` | 92, 97 |
| `structuredClone` | 98 |
| `Object.groupBy` | 117 |
| Module workers (`new Worker(url, {type:'module'})`) | 80 |
| `OffscreenCanvas` + 2D context, `transferControlToOffscreen`, `transferToImageBitmap` | 69 |
| `createImageBitmap` / `ImageBitmap` | 50 |
| `Path2D` | 36 |
| `CanvasRenderingContext2D.filter` | 52 |
| `roundRect`, `reset()` | 99 |
| `imageSmoothingEnabled` (unprefixed) | 30 |
| `requestFullscreen` (unprefixed) | 71 |
| `Keyboard.lock()` | 68 |
| `navigator.userActivation` | 72 |
| Gamepad API | 21/35 |

**Confirmed.** In practice the JS target is "modern evergreen Chromium": ES2023 syntax runs natively, and no transpilation or polyfills are needed for Chromium 156. Note that `navigator.deviceMemory` reports only 2/4/8/16/32 from Chrome 147, so a 1 GB Pi reports 2 (BCD note). **Confirmed.**

## 4. GPU rasterisation / hardware acceleration on a Pi 3 (VideoCore IV, vc4)

**Upstream Chromium dropped GLES2-only GPUs; Raspberry Pi patches that back.** Raspberry Pi's patch `rpi/0019-gl-Disable-FallbackToSWIfGLES3NotSupported.patch` (in the 156 package) explains it in its header:

> Upstream deprecated GLES2 in M146 (crbug.com/444049511): when an OpenGL ES 3.0 context cannot be created, the GPU process no longer retries ES 2.0 but gives up on hardware acceleration entirely, dropping to software compositing with no WebGL ... On VideoCore IV devices (Pi 0-3), whose vc4 driver correctly reports OpenGL ES 2.0 only, this silently removes all hardware acceleration. ... M156 deleted the feature ... Set both back to true, restoring the pre-M146 ES 2.0 fallback.

So on **Raspberry Pi OS's own Chromium build**, a Pi 3 is meant to keep GPU compositing and GPU rasterisation through ANGLE-on-GLES2 (`--use-angle=gles`, `--enable-gpu-rasterization`). **Confirmed** (source and config). Consequences:

- **Use Raspberry Pi's `chromium` package, not a Flatpak/Snap/upstream build.** Those builds lack this patch and fall back to **software** compositing on a Pi 3 from M146 onward. **Confirmed** by the patch description. That those builds actually ship without the patch is inferred.
- Chromium's upstream GPU blocklist (`gpu/config/software_rendering_list.json` at 156.0.8078.114) has **no entry for Broadcom/VC4**. The only Broadcom entry in `gpu_driver_bug_list.json` is a workaround (id 296: "rely on implicit sync for swap buffers on Broadcom GPUs"). **Confirmed.** Source: <https://chromium.googlesource.com/chromium/src/+/refs/tags/156.0.8078.114/gpu/config/>
- vc4 needs the KMS overlay (`dtoverlay=vc4-kms-v3d`, the default). GPU buffers come from CMA, which is carved out of the 1 GB (params `cma-64` ... `cma-512`). The default CMA size on a Pi 3 was not confirmed. **Partly confirmed.** Source: <https://github.com/raspberrypi/firmware/blob/master/boot/overlays/README>

**Uncertain, measure on hardware:**
- Whether GPU raster is actually **faster** than software for our workload on VC4. Our headless test says cost is dominated by draw-call count. With GPU raster, each Canvas 2D call becomes Skia ops recorded and replayed on a weak GLES2 GPU through ANGLE. The CPU-side per-call overhead stays, so batching (fewer `fill()`/`drawImage` calls, sprite atlases, pre-composited layers) should help in both modes. To A/B it, launch once with defaults and once with `--disable-gpu-rasterization` (or `--disable-accelerated-2d-canvas`), then compare frame times. Check `chrome://gpu` to see which mode is active.
- Any canvas readback (`getImageData`) or `getContext('2d', {willReadFrequently:true})` moves a canvas to software. Avoid readback in the frame loop.
- No Raspberry Pi staff forum post on Pi 3 Canvas 2D performance at M146+ was found.

**Flags summary.** Known to help in principle: keep the Pi defaults (`--use-angle=gles`, `--enable-gpu-rasterization`). Known to hurt: running a non-Pi Chromium build. Hurting by deliberate choice: `--no-gl-override` (drops `--use-angle=gles`). `--disable-gpu-rasterization` is worth A/B testing, with uncertain effect.

## 5. Web Audio

- **API support:** `AudioContext` (35), `latencyHint` option (58), `outputLatency` (102), `OscillatorNode`, `BiquadFilterNode`, `AudioBuffer`, AudioWorklet (66). All present. **Confirmed** (BCD).
- **System audio stack:** PipeWire replaced PulseAudio as the audio subsystem in the 2023-10-10 (Bookworm) release. "Pulseaudio removed from image" (2025-11-24). "Pulseaudio no longer installed by default; raspi-config option to use it also removed" (2026-04-13). Chromium talks to PipeWire through its PulseAudio-compatible server. **Confirmed** (stack). The PulseAudio-compatible path is the standard Linux setup but was not verified on a Pi.
- **Output routing:** "By default, your Raspberry Pi outputs audio to the first HDMI device. If no HDMI device is detected, it automatically routes audio to the headphone jack or a connected USB device." Switch with `wpctl status` / `wpctl set-default <ID>`. **Confirmed.** Source: <https://github.com/raspberrypi/documentation/blob/develop/documentation/asciidoc/computers/configuration/audio-display.adoc>
- **3.5 mm jack** on the Pi 3 is driven by the SoC's PWM block ("PWM block (analogue audio output)" in the `vcgencmd` docs). It is lower fidelity than HDMI or USB audio; that part is common knowledge, not measured here. **Partly confirmed.**
- **Latency/glitches:** **Uncertain.** No primary Raspberry Pi or Chromium source documents Web Audio glitch rates on a Pi 3 under PipeWire. The only evidence is a Launchpad report of choppy YouTube audio on a Pi 3 B+ under the old PulseAudio setup (<https://bugs.launchpad.net/raspbian/+bug/1838900>) and generic PipeWire crackling threads. On a 4-core Cortex-A53, an audio graph of a few oscillators, biquads, and a noise buffer is light. The real risk is main-thread jank starving the audio thread, or PipeWire's quantum being too small. Mitigations to test: `new AudioContext({latencyHint: 'playback'})` (larger buffer) versus `'interactive'`. Keep parameter automation on the audio thread (`setTargetAtTime` etc.) rather than per-frame JS writes. Raise the PipeWire quantum if crackling appears.

## 6. Kiosk / full-screen on boot, and `file://` restrictions

**Kiosk on boot (official recipe).** Edit `~/.config/labwc/autostart` and add, for example:

```
chromium https://raspberrypi.com https://time.is/London --kiosk --noerrdialogs --disable-infobars --no-first-run --enable-features=OverlayScrollbar --start-maximized &
```

The tutorial also suggests the Overlay File System (raspi-config `Performance Options`) for a read-only SD card. **Confirmed.** Source: <https://www.raspberrypi.com/tutorials/how-to-use-a-raspberry-pi-in-kiosk-mode/>
Desktop auto-login is on by default ("By default, Raspberry Pi OS with desktop signs in to the desktop automatically"). It is toggled in `raspi-config` under `1 System Options > S6 Auto Login`. **Confirmed.** Source: <https://github.com/raspberrypi/documentation/blob/develop/documentation/asciidoc/computers/configuration/users.adoc>
Caveat: the Overlay File System "improves performance ... by using RAM instead of slower storage" (`performance.adoc`). On 1 GB, writes then consume RAM. **Confirmed** (docs), impact **uncertain**.

**Audio autoplay.** Chrome docs: "If an `AudioContext` is created before the document receives a user gesture, it will be created in the 'suspended' state", and you "will need to call `resume()`" after a gesture. The policy can be disabled with `--autoplay-policy=no-user-gesture-required`, and the `AutoplayAllowed` / `AutoplayAllowlist` enterprise policies exist "for use cases such as kiosks". **Confirmed.** Source: <https://developer.chrome.com/blog/autoplay>
In the HTML spec, `keydown` (other than Esc or UA-reserved shortcuts) is an activation-triggering input event, so the first key press can `resume()` the context. **Confirmed.** Source: <https://html.spec.whatwg.org/multipage/interaction.html#activation-triggering-input-event>
For a kiosk launch, adding `--autoplay-policy=no-user-gesture-required` gives sound from frame one. A "press any key" title screen works without any flag.

**`file://`.** Module scripts are always fetched in CORS mode (HTML spec, "fetch a single module script"). Chromium and Firefox "now treat all local files as having opaque origins", and "CORS requests may only use the HTTP or HTTPS URL scheme". So `<script type="module" src="./main.js">` from a `file://` page is blocked. **Confirmed** (mechanism). Sources: <https://html.spec.whatwg.org/multipage/webappapis.html#fetch-a-single-module-script>, <https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS/Errors/CORSRequestNotHttp>
Options:
1. **Bundle to a single classic (non-module) script.** For example, an IIFE build loaded with `<script src>` works over `file://`. Sprites as `<img>` or inline data URLs still `drawImage` fine. A `file://` image probably taints the canvas, so `getImageData` on it would throw (**uncertain**, but we should not read back anyway).
2. **Serve over `http://localhost`**, for example `python3 -m http.server` as a systemd unit. This allows ES modules, `fetch()` of assets, and a normal origin, at the cost of one extra service on a 1 GB box.
3. `--allow-file-access-from-files` is a developer override. Secondary reports say it fixes XHR and modules but not every `fetch()` path. **Uncertain**; do not rely on it.

## 7. Memory on 1 GB

- **Chromium treats the Pi 3 as a "low-end device".** In `base/system/sys_info.cc` and `base/features.cc` at 156.0.8078.114, the desktop `LOW_MEMORY_DEVICE_THRESHOLD_MB` is **2048** ("Updated Desktop default threshold to match the Android 2021 definition"). Any device with RAM ≤ 2 GB is low-end unless `--disable-low-end-device-mode` is passed. **Confirmed.** Which specific behaviours this changes on Linux desktop (cache sizes, raster settings, etc.) was **not** enumerated. Treat it as "Chromium will be conservative". Source: <https://chromium.googlesource.com/chromium/src/+/refs/tags/156.0.8078.114/base/system/sys_info.cc>, <https://chromium.googlesource.com/chromium/src/+/refs/tags/156.0.8078.114/base/features.cc>
- **Swap.** Trixie uses `rpi-swap`, which replaces `dphys-swapfile`. A Raspberry Pi staff comment says "zram-swap is enabled by default in the released image". In `rpi-swap` 1.2.4, the default `Mechanism=auto` "at present ... defaults to 'zram+file'" (compressed RAM swap, with idle pages occasionally written back to `/var/swap`). zram size is `RamMultiplier=1`, `MaxSizeMiB=2048`, which works out to roughly 1 GB of zram on a Pi 3 (derived from the defaults). Configure it via `/etc/rpi/swap.conf.d/*.conf`; changes need a reboot. **Confirmed.** Sources: <https://archive.raspberrypi.com/debian/pool/main/r/rpi-swap/> (`swap.conf`, `swap.conf(5)`, README), Trixie post comments.
- **Pi launcher thresholds:** the low-RAM warning and IPC timeout only apply at ≤ 512 MB, so 1 GB is a supported configuration for Raspberry Pi's Chromium. **Confirmed.**
- **Tab-crash behaviour:** no primary source found for "Aw, Snap" or OOM-kill rates on a Pi 3 at M156. **Uncertain.** Expected budget for a small canvas game: the canvas backing store at 480×270×4 B is about 0.5 MB, and decoded sprite atlases cost width×height×4 B each. The real cost is Chromium's baseline (browser, GPU, and renderer processes), with the desktop session and labwc on top. Practical rules: run a single tab, with no extensions in kiosk. Pi's Chromium preinstalls uBlock Origin Lite and h264ify, so consider `--disable-extensions` or a dedicated profile. Watch `free -m` and `chrome://memory-internals` on hardware.

## What each downstream decision needs

- **Visual budget / defaults:** GPU path exists on Pi's own Chromium build (confirmed), but whether it helps is uncertain. Design for few draw calls: atlas sprites, batch polygons into one `Path2D` per colour, pre-render static layers to offscreen canvases or `ImageBitmap`s. Make a "low" preset the default and benchmark GPU raster vs `--disable-gpu-rasterization` on a real Pi 3.
- **Code architecture:** Target modern ES (Chromium 156; ES2023, OffscreenCanvas, `createImageBitmap`, `Path2D`, AudioWorklet available). **Build output must be a single classic script if we launch from `file://`.** ES modules are fine only if served over `http://localhost`.
- **Launch on the Pi:** Use Raspberry Pi OS (Trixie) + `sudo apt install chromium` (not installed by default since 2026-11-30, and not Flatpak/Snap: Pi patch needed for GPU on VC4). Add `chromium --kiosk ... &` to `~/.config/labwc/autostart`; auto-login is already on by default. Add `--autoplay-policy=no-user-gesture-required` or start audio on the first keydown. 32-bit vs 64-bit: both supported; 32-bit uses less memory per Pi docs; measure.

## Sources

- Raspberry Pi OS release notes: <https://downloads.raspberrypi.com/raspios_armhf/release_notes.txt>
- Raspberry Pi Imager OS list: <https://downloads.raspberrypi.com/os_list_imagingutility_v4.json>
- Raspberry Pi apt archive (chromium, rpi-chromium-mods, rpi-swap): <https://archive.raspberrypi.com/debian/pool/main/>
- Raspberry Pi documentation source (commit fe7c672, 2026-11-23): <https://github.com/raspberrypi/documentation>
- Trixie announcement (Simon Long, 2025-10-02) and staff comments: <https://www.raspberrypi.com/news/trixie-the-new-version-of-raspberry-pi-os/>
- labwc-on-all-models announcement (Simon Long, 2024-10): <https://www.raspberrypi.com/news/a-new-release-of-raspberry-pi-os/>
- Kiosk tutorial: <https://www.raspberrypi.com/tutorials/how-to-use-a-raspberry-pi-in-kiosk-mode/>
- Device-tree overlays README: <https://github.com/raspberrypi/firmware/blob/master/boot/overlays/README>
- Chromium source at 156.0.8078.114 (GPU lists, sys_info, features): <https://chromium.googlesource.com/chromium/src/+/refs/tags/156.0.8078.114/>
- MDN browser-compat-data 8.1.11: <https://github.com/mdn/browser-compat-data>
- Chrome autoplay policy: <https://developer.chrome.com/blog/autoplay>
- MDN, CORS request not HTTP: <https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS/Errors/CORSRequestNotHttp>
- HTML spec (module fetch, user activation): <https://html.spec.whatwg.org/>
- Secondary, low trust: Launchpad Pi 3 B+ Chromium audio report: <https://bugs.launchpad.net/raspbian/+bug/1838900>
