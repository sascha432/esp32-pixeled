# PixeLED

An LED controller for WS2812-type strips and matrices on the ESP32-S3, ESP32, ESP32-C3 and
ESP32-C6, written in C++ on native ESP-IDF 6.1. Controlled over MQTT (Home Assistant auto
discovery) and a web UI; the target is 8192 LEDs at 30 fps on 8 parallel outputs.

The design is in [docs/architecture.md](docs/architecture.md) (infrastructure) and
[docs/leds.md](docs/leds.md) (the LED engine and its plan); open work in
[docs/TODO.md](docs/TODO.md).

## Features

Built:

* Wi-Fi with up to 5 networks, entered order or strongest signal, roaming on a weak signal, a
  new attempt when the router gives no address within 30 s; modem sleep 5 minutes after the LEDs
  went off and the web UI went idle.
* Hotspot with a captive portal for the first setup (open while setting up), mDNS
  `<device>.local`.
* Headless recovery: the hotspot opens after 5 minutes without Wi-Fi, or open when the board's
  hotspot button is held at boot.
* Web UI: status, Wi-Fi, hotspot, MQTT, time, log, system (firmware version and build time,
  update, backup, restart, files), login; the pages update live over one WebSocket per tab, a
  download does not hold the other pages (the files' `.zip` one at a time).
* Clock over SNTP: time zone (an IANA name or a custom POSIX TZ rule) and two servers on the web
  UI's Time page (pool.ntp.org and time.cloudflare.com as built), in the backup.
* Firmware and file system updates by upload or URL, rollback, a recovery app in the factory
  partition.
* Backup of the settings in one YAML file (settings and presets parts).
* Settings in NVS by one write policy: live changes 10 s after the last one (at most 60 s), saves
  and secrets at once.
* LED output: parallel by DMA on the ESP32 (I2S) and the ESP32-S3 (LCD_CAM), up to 16 lanes,
  encoded into a small ring while sending (8 x 1024 LEDs at 32 fps); RMT on the C3 and C6 or by
  choice.
* Layout from three answers per panel (size, first LED, rows or columns with zigzag), the web
  page draws the data path; test pattern "edges".
* Render task: animations solid, rainbow, plasma, breathe, fire, gradient, color fade, twinkle,
  meteor, ripple, matrix rain, noise, spectrum; crossfade between animations; brightness with
  fade, gamma, power limit with an adjustable model, the LED supply switched with a settle time;
  stored and restored.
* Animations after WLED's 2D ones: colored bursts, blobs, distortion waves, waverly and the
  particle ones PS vortex, fuzzy noise, waterfall, GEQ 2D, GEQ nova, ghost rider, blobs, galaxy.
* A second set after WLED's: DNA spiral, drift, drift rose, Fire 2012, firenoise, fireworks,
  fireworks 1D, ghost rider, hiphotic, octopus, Julia, Lissajous, polar lights, scrolling text
  (the overlay's text or the time and date), sindots, soap, sun radiation.
* Each animation turns by 0, 90, 180 or 270 degrees; all but solid react to sound with their own
  switch, strength, attack and release.
* Palettes for the animations with colors of their own (rainbow, party, ocean, forest, lava,
  heat, cloud, sunset, pastel, shades of the color), kept per animation.
* Presets: up to 16 named lights (animation, color, speed, brightness, style, a script's
  sliders) on LittleFS, in the backup's presets part.
* Text and clock overlay over every animation (5 x 7 font with umlauts, scrolling).
* Scripts: animations in Glow ([docs/glow.md](docs/glow.md)), written on the web UI's Scripts page,
  compiled on the device, run 32 pixels at once; up to 16 kept on LittleFS, only the one shown in
  RAM; listed like the animations (presets, buttons, Home Assistant), with their own sliders and in
  the backup; twelve examples, seven of them built-in animations as scripts.
  An option (`CONFIG_PX_SCRIPTS`): off, the firmware has none of it.
* Animations left out of the lists (LED settings): not in Control's list, Home Assistant's effects
  or the buttons' steps.
* At power on: as before, off or on.
* Web, the LED pages: Control (live preview, the light, its state, presets, overlay; its controls
  follow changes made elsewhere), Sound (the bands live, UDP inputs, microphone), LED settings
  (power and timing, motion), Layout, Buttons.
* Web menu: an icon rail from 800 px, a tab bar with More on a phone; a page the board lacks is
  hidden.
* MQTT with Home Assistant discovery: light with the animations as effects and HA's transition,
  speed, rotation, palette, preset, reacts to sound, sound strength, attack and release, the
  shown script's sliders, overlay and its text, transition and crossfade times, dithering, power
  on, power, motion, motion auto off, restart.
* Buttons (up to 4) and a rotary encoder: click, double click and hold each with an action (on /
  off, animation, preset, brightness, restart, hotspot); the encoder dims with acceleration.
* Motion auto off: LEDs off N minutes after the sensor clears, back on with the next motion (also
  after a restart).
* I2S microphone (INMP441) on the ESP32: 32 bands (no two on the same FFT bin), loudness and beat
  with an automatic gain;
  settings for gain, automatic gain, silence level, range and beat threshold with a live view
  of the bands; animation "Spectrum" (a rainbow bar per band, only listed with a sound source);
  console `audio`.
* UDP sound inputs: WARLS spectrum packets and WLED audio sync (multicast); `tools/audio_send.py`
  sends a demo or the PC's sound.
* The LED supply goes off in the panic handler.
* Optional hardware started from the board's pins: LED power switch (relay or MOSFET, off at
  boot), motion sensor, light sensor (BH1750 or LDR), microphone.
* Serial console for development, only in a development build (`tools/build.py <board> --dev`).

Planned ([docs/leds.md](docs/leds.md)):

* Parallel LED output on the C6 (PARLIO).
* Custom shapes compiled in.
* Playlists.
* Realtime input: DDP, E1.31, Art-Net.
* Temperature protection.

## Supported hardware

| Board | Chip | LED lanes |
| --- | --- | --- |
| `esp32s3_devkit` | ESP32-S3-DevKitC-1 N16R8 | 8 (16 planned) |
| `esp32_devkit` | ESP32-DevKitC (WROOM-32, 4 MB) | 8 |
| `esp32c3_devkit` | ESP32-C3-DevKitM-1 | 2 |
| `esp32c6_devkit` | ESP32-C6-DevKitC-1 | 4 |

The default pins are in `components/board/boards/<board>.cpp`; a unit with other wiring is a
variant ([docs/adding-a-board.md](docs/adding-a-board.md)). The WLED controller PCB (ESP32) is
in git as the variants `esp32_devkit.wled_controller_rev1_1` and `esp32_devkit.wled_controller_rev1_3`.
Every board and variant with its GPIOs, including the clones AI-S3, AI-C3 and C6 SuperMini
(example variants `esp32s3_devkit.ai_s3_test`, `esp32c3_devkit.ai_c3_test`,
`esp32c6_devkit.supermini`), is in [docs/boards.md](docs/boards.md).

## Build

Open a PowerShell prepared with the ESP-IDF activation script of EIM, then use the build script.
It keeps one build directory per board and application (`build/<board>/<app>`). In a plain shell
every tool fails with "IDF_PATH is not set"; the activation line goes first in every PowerShell
call (also for `tools/build_fs.py` and `tools/update.py`). A PowerShell started from Git Bash
works too: `build.py` drops the MSYSTEM it inherits, with which idf.py builds nothing.

```powershell
. C:\Espressif\tools\Microsoft.v6.1.PowerShell_profile.ps1

python tools/build.py esp32s3_devkit                      # build the main firmware
python tools/build.py esp32s3_devkit --app recovery       # build the recovery app
python tools/build.py esp32s3_devkit menuconfig           # configure one board and app
python tools/build.py esp32s3_devkit.kitchen              # the variant "kitchen" of the board
```

## Tests on the PC

```powershell
python tools/host_test.py              # build and run every test (MSVC of Visual Studio 2022)
python tools/host_test.py backup_      # only the tests whose name contains "backup_"
```

## Flash

The recovery app goes to the factory partition and brings the bootloader and the partition table
with it, so it is flashed first. The main firmware goes to the OTA partition; the build script
does that instead of a plain `idf.py flash`, which would overwrite the recovery app.

```powershell
python tools/build.py esp32s3_devkit --app recovery -p COM9 flash
python tools/build.py esp32s3_devkit -p COM9 flash monitor
python tools/build_fs.py esp32s3_devkit -p COM9          # the web UI
```

Flashing the recovery app also resets the boot selection: the device starts the recovery app
until a main firmware is flashed or uploaded. Firmware and web UI go together: a firmware with a
change to the API is flashed with the web image built from the same commit.

`--dev` builds the development firmware instead: the serial console and the test hooks only it
uses, for tests only (docs/architecture.md section 2). A normal build has none of it.

All three run at 921600 baud unless `-b` or `ESPBAUD` says otherwise, and try a failed serial
step up to 3 times. Every write is checked by the board's MD5, so it is safe on a noisy link;
reads are what such a link damages, so `build_fs.py` reads the board's files (to keep its presets)
with `tools/flash_read.py`, 16 KB at a time, each piece checked and read again when damaged. It
also makes backups: `python tools/flash_read.py -p COM9 0 0x400000 backup.bin` (the whole 4 MB) or
`python tools/flash_read.py -p COM9 storage storage.bin` (a partition).

## First setup

A new device opens an open hotspot named `pixeled-xxxx`. Join it with a phone; the setup page
opens by itself (captive portal), else go to `http://192.168.4.1/`. Choose the Wi-Fi network,
enter its password and create the web UI login. The hotspot stays on for 15 minutes after the
first connection, then turns off; later it takes the password shown on the web UI's Hotspot page.

## Web UI

The web pages are in `web/` (plain HTML, CSS and JavaScript, Bootstrap 5.3 CSS in
`web/vendor/`), the readable sources. Every main firmware build also builds the file system image
`build/<board>/fs/storage.bin` from them: `tools/build_web.py` leaves out the pages of options the
firmware lacks (`// #if CONFIG_*` blocks in the JS, none yet), keeps only the Bootstrap rules the
pages use and minifies JS and CSS into `build/<board>/fs/web/`; `tools/build_fs.py` gzips that into
`/www`, sized for the board's "storage" partition. Upload it on the System page, over the network
with `python tools/build_fs.py <board> --device 192.168.0.206`, or over serial with
`python tools/build_fs.py <board> -p COM9`; both keep the device's presets. Without the image the
device serves its built-in page; `/recovery` always serves that page.

## Update over the network

Once a device runs, firmware and file system images go over the network: the System part of the
web page (file or URL), or the script, which logs in, goes through the recovery app on 4 MB
boards and waits for the new firmware:

```powershell
python tools/update.py 192.168.0.206 firmware build/esp32s3_devkit/main/pixeled.bin
python tools/update.py 192.168.0.206 filesystem build/esp32s3_devkit/fs/storage.bin --fresh
```

A file system image replaces every file, the presets too, so `update.py` takes one only with
`--fresh`; `tools/build_fs.py <board> --device <address>` keeps them. The password is asked for, or
taken from `PX_PASSWORD`. `python tools/test_web.py 192.168.0.206` checks the web server of a
running device (login, refusals, load, a stalled client, idle sessions, the live socket, a download
next to the API); `python tools/test_web_ui.py 192.168.0.206` the web app in headless Edge (every
page, a page left while it loads). Both change nothing on the device.
