# Web app

The setup, login, Control, Sound, LED settings, Layout, Buttons, Status, Wi-Fi, Hotspot, MQTT, Time,
Logs and System pages in `web/`; the LED pages are in `web/leds.js`, loaded on their first visit ([leds.md](../../leds.md)). The look, the page frame and how a page is built:
[web-design.md](web-design.md). The built-in recovery page and the recovery app:
[web-recovery.md](web-recovery.md).

## 1. Site map

```
Setup                     only while the device is not set up, no login
  Wi-Fi  ->  Web UI login  ->  Done
Login
Main pages                after login (the first one: Control), in the menu's groups
                          (web-design.md section 3: a rail from 800 px, a tab bar on a phone)
 Light
  Control                 live preview; on, brightness, animation, palette, color, speed,
                          rotation, sound, the state (with the motion's); presets; overlay
  Sound                   the bands live, where the sound comes from, the UDP inputs, the
                          microphone's settings (with the audio input)
  Scripts                 animations in Glow: the editor with Run and Save, the preview, the
                          sliders of the one shown, the saved ones (CONFIG_PX_SCRIPTS)
 Hardware
  LED settings            power and timing; motion auto off (with a sensor)
  Layout                  canvas size, panels (lane, place, size, first LED, runs, zigzag),
                          preview of the data path, "Show the edges"; lanes
  Buttons                 the actions of each button and the encoder's push (with any)
 Network
  Wi-Fi                   saved networks (up to 5), add, forget, reconnect
  Hotspot                 on or off, name, password (none during the setup), new password, when it
                          opens by itself
  MQTT                    broker, login, discovery prefix, topics; the connection's state
 Device
  Status                  device (firmware, build time), Wi-Fi, hotspot, memory, uptime
  Time                    the clock, time zone, two SNTP servers
  Logs                    view and filter, debug mode
  System                  backup (export and import), firmware and file system update,
                          restart, factory reset
Recovery                  compiled into the firmware: login, update, format
```

There is no file manager. Settings and presets are exported and imported on the System page as
YAML, without secrets; an import may carry passwords added by hand.

## 2. Setup pages

The captive portal opens the first page. Three steps, shown as `1 / 3` in the header.

```
+--------------------------------------------+
| Set up pixeled-1a2b                 1 / 3 |
+--------------------------------------------+
| Choose your Wi-Fi                 [rescan] |
| +--------------------------------------+   |
| | Home-Net             [lock]  ||||    |   |
| | Neighbor             [lock]  |||     |   |
| | Guest                        ||      |   |
| | Other network ...                    |   |
| +--------------------------------------+   |
| Password                                   |
| [************************]          [show] |
|                              [  Connect  ] |
+--------------------------------------------+
```

The web UI login page follows. The last page shows where the device is now reachable:

```
+--------------------------------------------+
| Set up pixeled-1a2b                 3 / 3 |
+--------------------------------------------+
| Connected to Home-Net                      |
|                                            |
| Join Home-Net with this phone and open     |
|   http://pixeled-1a2b.local               |
|   http://192.168.1.57                      |
|                                            |
| [ ] Keep the hotspot on                    |
|                                 [  Done  ] |
+--------------------------------------------+
```

When the device joins the home network, the phone may lose the hotspot for a moment
(accepted). The page follows the state on the live socket (section 4.1), which comes back by
itself, and shows the result as soon as the phone is back. The hotspot
stays on, open, for 15 minutes after the first connection, so there is no hurry
([architecture.md](../../architecture.md) section 9.1).

## 3. Login

```
+--------------------------------------------+
| pixeled-1a2b                              |
+--------------------------------------------+
|                                            |
|   Username  [admin                  ]      |
|   Password  [************           ]      |
|   [x] Remember me                          |
|                             [  Log in  ]   |
+--------------------------------------------+
```

* **Remember me** stores a persistent cookie that lasts 90 days. Without it the
  cookie ends with the browser session.
* The cookie is a signed token holding the username and the expiry, so no session table is
  needed.
* **Anything that changes ends all tokens**: the username, the password, or a counter
  stored in NVS. The counter is increased by "Log out everywhere" on the System page (card "Password").
* **Change the password**: System, card "Password": the current password, the new one
  twice (8 to 64 characters). `POST /api/password` (`current`, `password`, the login of the
  session): a wrong current password waits 1 s and answers 400 (not 401, which would send the web
  UI to its login page). Every other session ends; the browser that changed it gets a new session
  cookie, not remembered. Below it in the card "Log out everywhere" (asks first). The username stays (a new one: the console's `login-reset` or a `webui:` file).
* **From a file**: a `webui:` section with `user` and `password` in the backup file
  replaces the login (same rules as the setup page; every
  session ends, the browser that imported signs in again). Import only: the device stores a
  hash, the export writes a commented hint where the section goes.
* How: the signing key is derived from the stored login record and the counter,
  `key = HMAC(stored password hash, counter)`. The stored hash is `hash(salt, username,
  password)` with PBKDF2. A new password or username gives a new hash, a new counter gives a new
  key, and either way every old token fails the check. The counter is kept out of the password
  hash itself, because the device stores only the hash: increasing a counter inside it would
  need the plain password. So "log out everywhere" works without asking for the password.
* Failed logins are slowed down (1 s). Log out is at the bottom of the menu.
* PBKDF2-HMAC-SHA256 with 1000 iterations: 10000 took 5.3 s on the ESP32 (PSA crypto) and
  blocked the web server for every login; 1000 take about 0.4 s.

## 4. Main pages

The LED pages are four plus Layout: what is changed every day on Control, the settings set once
on Sound, LED settings and Buttons. The menu shows Sound only with the audio input and Buttons
only with buttons or an encoder (`features` of `/api/status`, [web-design.md](web-design.md)
section 3).

**Control.** At the top the card "Live": the canvas as drawn (before the brightness), a cell per
LED, about 10 pictures a second over a WebSocket while the page is open (closed within 3 s after
leaving it or hiding the tab, opened again when the tab shows it; at most 4 viewers). The card
"Light": the live controls send on change (a slider while it moves, at most every 150 ms): the
switch, brightness 1 to 255, the animation (one that needs sound, Spectrum, PS GEQ 2D and PS GEQ
nova, only with an audio source), the palette (only for an animation that takes one: "Its own colors", rainbow,
party, ocean, forest, lava, heat, cloud, sunset, pastel, "Shades of the color"), the color (only
for an animation that uses one, or with the palette made from it) and the speed, then the
rotation (0, 90, 180, 270 degrees) and "Reacts to sound" (only with an audio source and for an
animation that can react) with the sliders "Strength" (0 to 255, 128 as built), "Attack" (0 to
2000 ms, 20 as built) and "Release" (0 to 5000 ms, 250 as built) below it while it is on (always
for one that needs sound); the palette, the rotation and the sound settings belong to the current animation,
each one keeps its own (a hint says so). Below them the state (on with the frames per second, or
off, or why nothing is shown), "Sound" (hears sound or silence, with an audio source), the
estimated power with "limited" when the limit dims the frames, the LEDs and lanes, and with a
motion sensor "Motion" (motion with the time it still holds, or clear) and "Auto off" ("off in 3
min without motion", "switched off by motion, on with the next motion"). Followed live (section
4.1, checked every 2 s), the controls too (2026-12-03): a change from Home Assistant, the
console, the buttons or another tab moves them. A control the page sent in the last 3 s (a slider
being dragged) stays as the user set it until then, as a push may have left before the change;
an animation the list does not have (left out of the lists, a script saved in another tab) is
added to it when it is shown. The card "Presets": the saved presets (a swatch of the color, the
name, "shown" on the one the light matches) with Show and Delete (asks first), and a name with
"Save the light" (the light as it is now, a script's sliders too; a name that is there is
replaced; up to 16). Showing one sets the light card's controls. The card "Overlay": show
nothing, text or the clock, the color, the text (63 bytes, scrolling when wider than the matrix)
with its scroll speed, or 24 hours for the clock; Save. It follows the device (Home Assistant's
overlay and its text) while nothing in it is changed and not saved. The animation
Scrolling text runs the overlay's text while Show is Text (the overlay then steps back for it),
else the time and the date ([leds.md](../../leds.md) section 6.3).

With the scripts (`CONFIG_PX_SCRIPTS`) the animation list has the saved scripts after the
animations, and a script's sliders (its `param` lines: the label and the value, from `shown`)
sit under the speed; they send like the others (`p0` to `p7`, 0 to 255) and are kept for each
script. The list leaves out the animations not ticked on LED settings (the one shown stays).

**Scripts** (only with `CONFIG_PX_SCRIPTS`; `web/scripts.js`, loaded by its page; the language:
[glow.md](../../glow.md)). The card "Live" as on Control. The card "Editor": the file name (a-z,
0-9 and -, up to 23), "Start from" an empty script or one of the examples (`web/glow`, fetched as
`/glow/<name>.glow`), the text with line numbers (Tab indents two spaces, Ctrl+Enter runs, Ctrl+S
saves), the error of the last Run or Save ("line 3, column 3: unknown function 'hsb'", the line
selected and its number red), and Delete (asks first), Revert, Run (compiles on the device and
shows it without saving: the animation "run") and Save (writes the file, compiles it and shows it;
a script that does not compile is saved, and the program before runs on, a toast says so). The
card "Shown: <name>" (while the light shows a script): its sliders, and why it draws nothing (it
stopped at a line, needs more memory). The card "Saved (n of 16)": each script's name, file, size
and program size, "error" and "shown" badges; a click opens it in the editor (asks before it
drops changed text). The card "The language": a short reference. The page parses nothing: the
device compiles. Followed live: `/api/scripts` and `/api/leds`.

API (`components/leds_api/src/api_scripts.cpp`):

| Request | Answer |
| --- | --- |
| `GET /api/scripts` | `{"slots", "stack", "scripts": [...], "run": ... or null}`; a script: `slot`, `slug`, `name`, `ok`, `error` (`{line, column, text}` or null), `size`, `program`, `reactive`, `color`, `palette`, `params` (`name`, `label`, `min`, `max`, `step`, `slider`, `value`; for the script shown, empty for the others: their programs are not read for a list) |
| `GET /api/scripts/source?slug=<slug>` | the source, text/plain; 404 |
| `POST /api/scripts/save?slug=<slug>` | the source as the body (text/plain): `{"ok", "error"}`; 400 a bad slug, 507 no free slot |
| `POST /api/scripts/run` | the source as the body: `{"ok", "error"}`, shown as the animation `run` |
| `POST /api/scripts/delete?slug=<slug>` | `{"ok": true}`; 404 |

`/api/leds` lists the scripts in `effects` (`"script": true`), has the shown one's sliders in
`shown` (`params` with `label`, `slider`, `value`), takes `effect=<slug>` of one and `p0..p7` for
the shown one, and has `script_error`.

**Sound.** The card "Sound input": 32 bars of the bands (bass on the left, grey in silence),
where the sound comes from (microphone, WARLS, WLED audio sync, nothing), the input (sound with a
"beat" badge, or silence), the loudest band and the reference (microphone) or the packets (UDP)
and the loudness; the bars, the input and the loudness come 20 times a second over the preview's
socket in its sound-only form (`/api/leds/live?audio`, no pixels), the rest live (section 4.1,
checked every 2 s; also the bars when the page gets no socket). A form with Save for the UDP
inputs: WARLS (a switch and its port) and WLED audio sync (a switch); with a microphone a second
form: gain (dB), automatic gain, silence below (dB), range (dB), beat threshold (times the bass),
with a hint how they work together.

**LED settings.** The card "Animations in the lists": a box per animation and script, ticked
for the ones in the lists; one not ticked is left out of Control's list, Home Assistant's effects
and the buttons' steps (`hide`, `show`, saved on change). The card "Power and timing" is a form with Save: the power limit in W (0:
none), frames per second, fade time, supply settle time, the crossfade between animations (ms,
0: none), what the LEDs do at power on (as before, off, on), the power model (one color of one LED
at full, one LED while dark, in mW), with the hint that the estimate can be compared with a meter
at the supply, the output (RMT or parallel; disabled on a chip without the parallel output) and
dithering. With a motion sensor the card "Motion": "Off when nobody moves" (a switch) and the
minutes without motion (1 to 240, the sensor's hold: every motion starts them again; the hint
says that only an auto off is undone by motion and that Control shows the sensor's state), each
saved on change. The status also has the times of the last frame (`render_us`, `compose_us`,
`send_us` in the API).

**Buttons.** The card "Buttons": a row per button (its number and GPIO) and for the encoder's
push, each with a click, a double click and a hold action (nothing, on / off, next or previous
animation, next preset, brighter, darker, restart (held 3 s; only as a hold), open the hotspot,
"Knob: animations"); a change is saved at once. A hint says how holds, repeats and double clicks
behave and which button, held at boot, opens the hotspot (`hotspot` in the API); with an encoder
a line on what turning it does. A board without any says so.

Code: `components/leds`, `components/leds_api`, `components/presets`, `components/input`,
`web/leds.js`. API: `GET /api/leds` (state,
status, `shown` (the animation shown: `slug`, `name`, `script`, a script's `params`), the list of
animations with `slug`, `name`, `color`, `palette`, `reactive`, `hidden` (only GET: the answers
and the live pushes leave it out, the pages keep theirs), the list of `palettes` with `slug` and
`name`, and `config`),
`POST /api/leds` (any of `on`, `brightness`, `effect` (a slug), `color` (`#rrggbb`), `speed`,
`auto_off` (`1`, `0`), `auto_off_minutes`, `hide` and `show` (a slug: out of the lists, back in),
`rotation` (`0`, `90`, `180`, `270`) and `reactive`
(`1`, `0`), `strength` (0 to 255), `attack` (0 to 2000 ms), `release` (0 to 5000 ms) and
`palette` (a slug) for the
animation given in the same request, else the current one; answers like GET; GET has `rotation`,
`reactive`, `strength`, `attack`, `release`, `palette`, `audio` with `source` (an audio source is set up)
and `hears`, `motion` with `sensor`, `detected`, `auto_off`, `minutes`, `off_in_s`,
`off_by_motion`, and `overlay` with `mode`, `text`, `color`, `speed`, `clock_24h`),
`POST /api/leds/config` (`power_limit_mw`, `channel_mw`, `idle_mw`, `fps`, `fade_ms`,
`settle_ms`, `crossfade_ms`, `power_on` (`restore`, `off`, `on`), `driver` (`rmt`, `parallel`),
`dither` (`1`, `0`)), `POST /api/leds/overlay` (any of `mode` (`off`, `text`, `clock`), `text`,
`color`, `speed`, `clock_24h`; answers like `GET /api/leds`), `GET /api/leds/live` (a WebSocket,
login checked before the handshake: binary messages of 4 bytes width and height, 16 bits little
endian each, then RGB row by row; 10 a second, 5 for a canvas over 4096 pixels, nothing else;
`GET /api/leds/live?audio`, the sound instead, for the Sound page: binary messages of 34 bytes,
flags (1 active, 2 beat), loudness, the 32 bands, 20 a second, nothing without an audio input;
the 4 viewers are shared).
`GET /api/audio` (`running` and `microphone`, `source` (`""`, `microphone`, `warls`, `wled`),
`packets`, the analysis, `settings`, `inputs` with `warls`, `warls_port`, `wled_sync`),
`POST /api/audio` (the settings, `warls`, `warls_port`, `wled_sync`).
`GET /api/presets` (`presets` with `name`, `effect`, `color`, `speed`, `brightness`, `palette`;
`current`, the index the light matches or -1; `max`), `POST /api/presets/save` (`name`),
`POST /api/presets/apply` and `POST /api/presets/delete` (`index`, from 0); each answers like GET.
`GET /api/input` (`running`, `buttons` with `button`, `gpio`, `pressed`, `hotspot`, `click`, `double`,
`hold`; `encoder` with its pins `a`, `b`, `button`, `position`, `knob` (`brightness`,
`animations`), `pressed` and the three actions, or null; `actions` with `slug` and `name`),
`POST /api/input` (`button`: `1` to `4` or `encoder`, and any of `click`, `double`, `hold`).
The recovery app has none of them (404): its menu leaves the LED pages out, Control forwards to
Status, and the others opened by their address say so.

**MQTT.** The card "Connection" (state, the problem in words, connected for, the topics in use;
live, checked every 2 s) and the form "Broker": Connect (a switch), the address (`mqtt://host:1883`
or `mqtts://`), username, password (write-only: "stored" when there is one, an empty field keeps
it, "Forget the password" removes it), the discovery prefix (`homeassistant`) and the base topic
(empty: `pixeled/<device name>`); Save and connect. Code: `components/hass` (`api.cpp`). API:
`GET /api/mqtt`, `POST /api/mqtt` (`enabled`, `uri`, `username`, `password`, `forget_password`,
`prefix`, `base`). Backup section `mqtt` without the password (a comment says where it may go).
Not in the recovery app (404): its menu leaves MQTT out.

**Time.** The card "Clock" (the local time or "not set", the time zone with the POSIX rule it
stands for, how long ago a server last answered; live, checked every second) and the form "Settings":
the time zone (the IANA names of the firmware grouped by region, "UTC (none set)" first, "Custom
rule (POSIX TZ)" last, and "This browser's" when the browser's zone is in the list) and time
server 1 and 2 (a host name or an address of up to 63 characters,
the defaults `pool.ntp.org` and `time.cloudflare.com` as placeholders: both empty uses them, one
empty is not asked); Save. The custom rule is for a zone the table has wrong or not at all (the
table is built from the IANA data, `tools/build_timezones.py`, and ages with the firmware): it
shows a text field of up to 63 characters, filled with the rule in use, such as
`CET-1CEST,M3.5.0,M10.5.0/3`; it is checked by `platform::parse_tz_rule` and used as `TZ` as it
is. A stored zone that is not in the list opens with "Custom rule" chosen. New servers restart SNTP, which asks at once when the Wi-Fi is up; the
clock keeps its time until one answers. Both are written at once and kept in NVS (`time/zone`, a
name or a rule,
`time/server1`, `time/server2`). Code: `components/platform` (`time_sync.cpp`),
`components/webserver/src/api_time.cpp`, registered by main. API: `GET /api/time` (`synced`,
`now`, `local`, `zone`, `rule` (the POSIX rule in use, `UTC0` for none), `last_sync`, `servers`,
`defaults`), `POST /api/time` (any of `zone`, an IANA name or a rule, empty for UTC, `server1`,
`server2`; a zone that is neither a known name nor a rule, or a bad server name, is a 400 and
nothing changes), `GET /api/time/zones` (the names, sorted). Backup section `time` (`zone`, a name
or a rule, `server_1`, `server_2`). Not in the recovery app (404): its menu leaves Time out, the page opened by its address says so.

**Layout.** Two columns on a wide screen: the form and the preview. The form has the canvas width
and height and one box per panel: lane (the board's lanes), X, Y, width, height, the first LED (a
corner), whether the LEDs run along rows or columns, zigzag. Add panel (next lane, to the right of
the last), Remove, Save (`POST /api/leds/layout`, a problem such as "panel 2 overlaps another one
at 16,0" comes back as a toast), and "Show the edges", which switches the LEDs on with the edges
animation to compare the real wiring with the preview. The preview draws the canvas, every panel
in the color of its lane and the data path through its LEDs from a dot on the first one; it
follows every change of the form before it is saved. The page uses the whole width (`app-wide`).
Above the preview the card "Lanes": one row per lane of the board with the color order, the level
(255: as the others), red, green and blue (the color balance) and dithering; every change is saved
at once (`GET /api/leds/lanes`, `POST /api/leds/lanes` with `lane` and any of `order`, `level`,
`red`, `green`, `blue`, `dither`).
API: `GET /api/leds/layout` (`width`, `height`, `available_lanes` (the board's lane pins, at most
what the chip sends: 2 on the C3 and C6), `max_panels`, `panels` with
`lane`, `x`, `y`, `width`, `height`, `first` (`tl`, `tr`, `bl`, `br`), `runs` (`rows`, `columns`),
`zigzag`), `POST /api/leds/layout` (`width`, `height`, `panels`: one panel per `;`, its fields in
that order separated by `,`, `zigzag` or `straight` last).

**Logs.** Viewable over the web with a filter and a debug mode. No live view: the page shows the
log as of loading, `Refresh` loads it again.

Code: `components/logbuf`, `api_log.cpp`. The last 16 KB of esp_log messages in
PSRAM, the oldest lines go first, empty after a restart. Errors and warnings are always kept,
Debug (stored) keeps info messages as well (ESP-IDF has no "notice"). The console's `log` level
only changes the serial output. Filter: Errors, Warnings and errors, Everything (the default).
Times are the device's clock once it is set, else `+h:mm:ss` since the start. Download saves the
whole log as text. The bar right of the box drags the page wider than its 800 px,
kept in the browser, a double-click goes back to the default. API: `GET /api/log` `{"debug", "capacity"}`, `POST /api/log` `debug=1|0`,
`GET /api/log.txt` one line per message, `<unix time or 0> <esp_log line>`.

```
+--------------------------------------------+
| pixeled-1a2b            [Wi-Fi]  [=] |
+--------------------------------------------+
| Logs                         [Errors   v]  |
| +--------------------------------------+   |
| | 12:41:07 E wifi  wrong password      |   |
| | 12:41:12 I wifi  retry in 10 s       |   |
| | 12:41:22 I wifi  connected           |   |
| +--------------------------------------+   |
| [ Refresh ]  [ Download ]   Debug  [  o]   |
+--------------------------------------------+
```

**System.** The Device card shows the firmware version and its build time (`device.built` of
`/api/status`, "2026-11-02 22:08", the building machine's local time), uptime and free memory.
Firmware and file system updates are uploaded here, see section 5. The
backup card sits above the update card, so the backup is seen before an update.

Backup: one YAML file in two parts, the settings (the sections `network`, `leds` (state, power
and timing, canvas and panels, the animations' styles), `audio`, `mqtt`, `time`, `input` (the
buttons' actions, with buttons) and `webui`, import only, section 3) and the presets (section
`presets`: the whole list in its order, an import replaces it; with `CONFIG_PX_SCRIPTS` also the
section `scripts`: each one's source, style and sliders, an import compiles them all first and
replaces them); Export all, Settings only, Presets only ("Presets and scripts" with the scripts)
(`GET /api/backup.yaml[?parts=settings|presets]`). A section of
something the device does not have is not written, and in a file from another device it is
ignored ("... (not on this device)"). No password is written; a Wi-Fi `password:` added to the
file by hand is used. Import and Check upload the file (`POST /api/backup/import[?check=1]`): the
whole file is checked first, one problem and nothing changes; the answer lists the sections, the
problems, what to know ("Office needs its password") and what was ignored (503 "no memory for
the file" when the device has no room for it). A network without a password is saved as
"password needed" and not tried until it gets one. Only the main firmware:
the recovery app has no backup (404), and its System page shows no Backup card.

```
+--------------------------------------------+
| pixeled-1a2b                 [Wi-Fi]  [=] |
+--------------------------------------------+
| System                                     |
|  Firmware  0.1.0   Built  2026-11-02 22:08 |
|  Uptime  3 d 4 h                           |
|  Free memory  internal 84 KB, PSRAM 7 MB   |
| +--------------------------------------+   |
| | Backup (no passwords)                |   |
| | [ Export all ] [Settings] [Presets]  |   |
| | [ file ...  ]    [ Check ] [Import]  |   |
| +--------------------------------------+   |
| | Update                               |   |
| | [ Firmware ]       [ File system ]   |   |
| +--------------------------------------+   |
| | Device                               |   |
| | [ Restart ]     [ Factory reset ]    |   |
| +--------------------------------------+   |
+--------------------------------------------+
```

### 4.1 Live updates and sessions

A page that shows a state which changes (Status, the setup's last step, Wi-Fi, Hotspot, MQTT,
Time, LEDs) loads it once with its GET and then follows it on **one WebSocket per tab**,
`GET /api/live` (`components/webserver/src/live.cpp`, `live()` in `web/app.js`). No page asks every
few seconds any more.

* The browser sends a text frame with the paths of the GETs it shows, up to 3 separated by a
  space (Control: `/api/leds /api/presets`), an empty frame for none: on a page
  change and while the tab is hidden. The device answers with `{"path": "/api/leds", "state":
  <the GET's answer>}` for each at once, then again whenever an answer changes. It looks every
  second for Wi-Fi, Hotspot and Time, every 2 s for MQTT and the LED pages' paths, every 3 s
  for Status. The page drops a frame whose path it does not follow (one still on its way after a
  page change).
* Every route is a page of its own with a handle (`newPage()` in `web/app.js`); its view draws
  with `page.render` and follows with `page.live`, both nothing once the next route started, and
  asks `page.current()` after a wait. A page left while it still waited (the session, `leds.js`,
  `/api/update`, its data) drew over the next one and its paths crowded out the next page's (the
  device takes the first 3) until 2026-12-07: Control over Wi-Fi right after opening the web UI on
  the WLED controller (an ESP32 without PSRAM). `tools/test_web_ui.py` holds such waits in headless
  Edge and checks that the left page draws and follows nothing (25 checks).
* The login is checked before the handshake (401 without it) and on every check afterwards: a
  logout closes the socket of its browser, "Log out everywhere", a new password or an expired
  session close every socket of that login.
* The device sends `{}` after 10 s without a frame (also to a hidden tab). The browser sends nothing
  while it follows a page, so a socket that died without a close (the device restarted, the laptop
  slept) is found that way: after 25 s without a frame the app opens a new one. A socket that
  closes is opened again after 1, 2, 4 ... 10 s and asks for its paths again. At most 8 live
  sockets. The preview of Control and the bars of Sound (`/api/leds/live`, section 4) are a socket of
  their own.
* While a tab follows a page the Wi-Fi does not sleep ([architecture.md](../../architecture.md)
  section 9.2); a hidden tab lets it.
* The recovery app has no WebSocket support: `/api/status` says `"live": false` there, and `live()`
  asks with the GETs every 3 s instead (not while the tab is hidden, not while the last one waits).

The device's sessions (`components/webserver/src/idle.cpp`): a connection the browser keeps open
after a request is closed by the device after **30 s without a byte** either way, so browsers that
went away without closing theirs (a laptop that sleeps, a phone that leaves the network) do not
pile up. Not the WebSockets (silent while nothing changes; TCP keep-alive finds a dead one: 30 s,
then 3 probes 5 s apart) and not a long response. 12 sessions; with all taken the least recently
used one is closed for a new client. That needs a free lwIP socket: the sessions, the server's own
3, the captive DNS (only while the hotspot is on) and the device's own clients stay within the 24
sockets (a `static_assert` in `webserver.cpp`; console `sockets` lists them).

Long responses run on a task of its own (`px/webserver/async.hpp`), so they do not hold the other
requests: `files.zip`. At most 3 at once; a fourth runs as before, on the server's task. Firmware
and file system uploads stay on the server's task (a flash write stops the cache anyway).
`files.zip` goes out one at a time (2026-12-03): a second one asked for while it is sent gets 503
"the files are being downloaded". Two at once ran short of memory on an ESP32 without PSRAM with
the web UI open and MQTT connected, and left files out of both archives (2026-11-05).

## 5. Firmware update

* **Update form**: the System page and the recovery page take a firmware image and a
  file system image, either as a file upload or as a URL the device downloads from.
* **OTA over the network**: the same authenticated endpoints take the raw
  image as the request body (`POST /api/update/firmware`, `/api/update/filesystem`), so `curl
  --data-binary` or `tools/update.py` push a build without a browser (a file system image only with
  `--fresh`: it replaces every file, the presets too; `tools/build_fs.py <board> --device
  <address>` puts the device's own files from `/api/fs/files.zip` into the image and uploads it).
  `POST /api/update/url`
  makes the device download the image (http or https, common CA bundle, redirects followed);
  `GET /api/update` reports the app, what it can write and the progress. On a 4 MB board the
  main firmware answers 409 with `"recovery": true`; the page and the script restart the device
  into the recovery app (`POST /api/restart` with `to=recovery`) and send the image there.
* **Checks before writing**: a firmware image must be an app image for this chip whose project
  is `pixeled` (the recovery app and other firmware are refused); a file system image must carry
  the LittleFS magic. Only then is anything erased. A firmware image must also be built for this
  board: every image carries the board name right after `esp_app_desc_t` (ESP-IDF's custom app
  description, `px::board::ImageTag`), so an ESP32-DevKitC image on another ESP32 board is refused
  with "the firmware is for the ESP32-DevKitC, this is the ...".
* The firmware image goes to the inactive OTA partition and is booted after a check. If the new
  firmware does not confirm itself after boot, the bootloader rolls back (ESP-IDF app rollback).
* **Flash budget**: two OTA partitions on the 4 MB boards would leave about 1.9 MB per firmware
  image and little room for LittleFS, so they carry one OTA partition and the recovery app, see
  [architecture.md](../../architecture.md) section 9.5.

## 6. HTTPS

* There is no HTTPS web server. The web UI is plain HTTP only.
* TLS stays in use as a client: the update download by URL, later MQTT over TLS. On the S3 mbedTLS
  allocates from PSRAM (`CONFIG_MBEDTLS_EXTERNAL_MEM_ALLOC` in `sdkconfig.main.esp32s3`); the boards
  without PSRAM and the recovery app keep it in internal RAM.

## 7. Open points

* The calibration of the power model, playlists ([leds.md](../../leds.md)).
