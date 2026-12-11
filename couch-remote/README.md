# Couch Remote

A full-screen launcher for the TV that you drive with a controller, plus a remote you open in your phone's browser.

## Start it
It starts by itself when you sign in to Windows (a **Couch Launcher** task in Task Scheduler, which skips the delay Windows adds to Startup-folder apps), and opens the launcher full screen. Double-click **Couch Launcher** on the desktop to bring it back at any time.

To stop it starting at sign-in:
```powershell
Unregister-ScheduledTask -TaskName 'Couch Launcher' -Confirm:$false
```

Needs Python 3 with `pygame` for the controller (already installed). After a fresh Python install, run:
```powershell
python -m pip install pygame
```

## Launcher (TV)
- **Low controller battery in a game or app** (about 15% on a DualSense): a small silent note sits in the top right corner for 4 seconds, at most once in 10 minutes. Exclusive-fullscreen games hide it (use borderless).
- **PS + △ (in any game or app):** on-screen keyboard; nothing else opens it. ✕ types, □ deletes (hold to keep deleting), △ space, L1 shift (twice: caps lock), L2 symbols, right stick moves the text cursor, R3 moves the keyboard to the top or bottom, R1 next box, R2 enter (and close), ○ closes. A game still sees the controller while it’s open, and exclusive-fullscreen games hide it (use borderless).
- **D-pad / left stick:** move · **✕:** select · **○:** back · **△:** phone QR code · **□ on a game:** Details (Play, Pin to front, Hide) · **△:** Search (on-screen keyboard, or type on the phone) · **L1/R1:** previous/next row · **Options:** Menu (audio output, sound settings, phone remote, power)
- The server reads the controller itself, so it works with or without Steam running. Steam only starts when you pick Big Picture or a Steam game.
- **PS button:** brings the launcher back when Steam isn't running (Steam keeps it for itself when it is).
- **Hold L1 and R1 together** for about a second to get back to Couch even when Steam takes the PS button. Couch selects Resume if it has a running game or app.
- Arrow keys / Enter / Esc and the mouse work too.
- Rows: **Now playing** (Resume / Close, while something you started is open), **Apps** (game stores), **Games** (GTA V Enhanced + installed Steam games, pinned first, then most recently played), **PC** (phone remote, audio output, menu sounds, hidden games, sleep, restart, shut down, desktop). Store tiles show each app's real icon, taken from its program on this PC; Steam games show hours played. **Add app → Game on this PC** puts any Start-menu program (including Store apps) on the Games row; its Details (□) has Remove.
- When you start something, a Starting screen (the game's art and the spinning steel ball) stays up until its window appears (no black flash); ○ hides it. Then that window gets focus so the controller works there right away. Quit it and you're back on the launcher.
- **Audio output** (PC row, or the phone's Remote tab): pick where all sound plays. The server makes it Windows' default for games, videos and calls, and switches back within 3 s if Windows moves it (the TV turning on late, a headset connecting). It leaves Steam Remote Play's device alone, and backs off for 10 minutes if another app keeps taking over. `python audio.py` lists the outputs; `python audio.py samsung` sets one from a terminal.
- **Sounds:** drop your own Steel Ball Run clips in `web/audio/sbr/` (slot names in the README there: `nav-move`, `tab-switch`, `launch-1`..., `back`, `control-center`, `bgm-loop`). Missing slots use the built-in sounds. Menu > Sound has effects/music volume, menu music, voice lines and a soundboard. One song in `web/audio/` plays at startup and when a game starts.
- **Controller speaker and grips:** over Bluetooth, launcher sounds play on the TV and on the DualSense's own speaker, at its loudest, and you feel the menu sounds in the grips (their low end; music isn't felt). Windows has no sound device for it over Bluetooth, so `padspeaker.py` sends it Opus audio in HID reports, the way a PS5 does. Test it alone with `python padspeaker.py`, which plays a chime. On a USB cable Windows does offer the speaker, and the sounds play there instead of on the TV. Music started with a game plays only on the controller. The controller also gives haptic cues: a double pulse when a game starts, three pulses when the battery gets low.
- **Light bar:** Steel Ball Run gold while you're in the menu. When something starts, it turns the game's own colour (the most vivid part of its cover) or a store app's brand colour. The server sets it through SDL, over USB or Bluetooth. Steam Input may put its own colour back during Steam games.
- **Updates:** a Steam game that's updating stays on the shelf. Its tile reads "Updating 45%" (or waiting or paused) with an "Open Steam" pill, and the % refreshes every 20 s.
- After 10 minutes without input the screen goes dark with a small wandering clock (kind to the TV); the next press only wakes it.
- Sounds: hoofbeats, spur jingles and a steel-ball whir. Turn them off in **PC → Menu sounds**.

## Phone remote
On the launcher, press △ (or open **Phone remote**) and scan the QR code. The phone has to be on the same Wi-Fi.
- **Remote:** D-pad, OK/Back, volume, audio output, play/pause
- **Keyboard:** open a text field in the game or app, then type and tap Send. The phone QR code opens this tab directly. Use your phone browser’s **Add to Home Screen** or **Create shortcut** on the Keyboard tab to save a one-tap shortcut.
- **Touchpad:** drag to move the mouse, tap to click, two-finger tap to right-click, and two-finger drag to scroll.
- **Apps:** start Couch tiles or games, or search **All Windows apps** to open a program from the PC’s Start menu. Claude, OpenCode, and ChatGPT appear as shortcuts when installed.
- **Power:** show the launcher, close the app in front, sleep, restart, shut down

## Settings
- `apps.json`: the app tiles (`apps`) and non-Steam games (`games`, with cover/hero image links). Edits show the next time the launcher comes to the front.
- `choices.json`: what you set on the launcher: hidden and pinned games, and the audio output to keep (made the first time). Delete it to undo all of it; the audio output then stays as it is but isn't held.
- `cache\`: app icons taken from the store programs (made again if deleted).
- `web/img/`: pictures that would otherwise need the internet (GTA V's cover and backdrop).
- `config.json`: the port (8765) and the Edge path.
- `web/poster.webp`: the launcher's background picture. `make_icon.py` redraws `icon.ico` / `web/icon.png`.
- `server.log`: errors and launches (capped at about 1 MB).
- `profiles\`: the launcher's Edge profile, plus one per website tile if you add any (with its sign-ins). Don't share this folder.

## Restart / stop the server
```powershell
Get-NetTCPConnection -LocalPort 8765 -State Listen | ForEach-Object { Stop-Process -Id $_.OwningProcess }
```
Then double-click **Couch Launcher** to start it again.

## Tests
```powershell
python -m unittest discover tests
```
They check the network rules (home network only, other websites blocked) and the Steam library file reader.

## Security
- No PIN, by choice: anyone on your home Wi-Fi who opens the remote page can control the PC.
- Only devices on your home network (192.168.x.x etc.) are accepted. Radmin VPN and internet addresses are refused.
- It can only start the things listed in `apps.json` and your installed Steam games. It never runs arbitrary commands.
- Websites open on the PC can't call it, because every request needs a custom header that browsers block across sites.

## Limits
- A phone can't wake the PC from sleep (the server is asleep too). Press the PC's power button.
- GTA V Enhanced's pictures come from the internet; without a connection its tile shows just the name.
