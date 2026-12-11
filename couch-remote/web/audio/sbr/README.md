# Steel Ball Run sound clips

Drop your own clips here (`.mp3`, `.ogg`, `.wav`, `.m4a` or `.opus`). The launcher loads them when it starts,
so restart it (or press PS to bring it back after a reload) after adding files. Any slot without a file keeps
its built-in synthesized sound, so a missing or broken file never breaks anything.

| File | Plays when | Ideal length | Loudness |
|---|---|---|---|
| `nav-move.mp3` | D-pad / left stick moves | 0.1 to 0.3 s | quiet: it plays on every move |
| `tab-switch.mp3` | L1 / R1 changes category | 0.2 to 0.5 s | quiet |
| `launch-1.mp3`, `launch-2.mp3`, ... (or `confirm-launch.mp3`) | ✕ starts a game; one variant at random | 1 to 2 s | medium |
| `back.mp3` | ○ closes something | 0.2 to 0.4 s | quiet |
| `control-center.mp3` | Options opens the menu | 1 to 2 s | medium |
| `nav-select.mp3` | Confirm a menu choice | 0.15 to 0.35 s | quiet |
| `screenshot.mp3` | Save a screenshot with Create | 0.15 to 0.35 s | medium |
| `resume.mp3` | Return to an open game or app | 0.25 to 0.5 s | medium |
| `bgm-loop.mp3` | menu music, looping, low; fades out when a game starts | 1 to 3 min, loops cleanly | the launcher plays it at 35% by default |

These easter egg slots have built-in sound effects you can hear in **Menu → Sound → Test sounds**.
Add a clip with the matching name to replace the built-in sound.

| File | Action that can trigger it |
|---|---|
| `egg-tusk.mp3` | Press left or right at the end of a row |
| `egg-d4c.mp3` | Skip ahead or back with L2 or R2 |
| `egg-hey-ya.mp3` | Pick Surprise me in the Games row |
| `egg-joseph.mp3` | A controller's battery crosses into low |
| `egg-johnny.mp3` | Start a game |
| `egg-stone-free.mp3` | Save a screenshot with Create |
| `egg-mandom.mp3` | Close a dialog with Circle |
| `egg-ball-breaker.mp3` | Switch rows with L1 or R1 |

**Voice lines:** put `-voice` in the name (`launch-voice-1.mp3`, `control-center-voice.mp3`). Menu > Sound > Voice lines
turns those off and keeps the rest.

Aim for clips normalized to about -14 LUFS (or simply: peaks around -3 dB) so they sit level with each other.
Effects and music volume are set in Menu > Sound, and Menu > Sound > Test sounds plays each slot.

Use clips you have the rights to use, for example from your own copies.

Where they play: the TV and the DualSense's own speaker when the controller is on Bluetooth (the server sends
it the sound, see `padspeaker.py`). On a USB cable they play only on the controller.

## ElevenLabs sound design

Generate one isolated effect per request. Keep the small sounds dry and clear in mono for the DualSense
speaker. Use these as original Foley prompts. Trim silence around the cue before adding the clip.

| Slot | Prompt |
|---|---|
| `nav-move` | One featherlight horse hoof set down on packed dirt, a small rounded wooden tick with a fine dust tail. Very close and dry, one clean transient, no bells or background sound. |
| `nav-select` | A small brass race token snapped neatly into a felt-lined slot, one soft mechanical click and a short warm metal overtone. Compact and precise, close mono Foley. |
| `tab-switch` | A palm-sized steel ball rolls quickly along a shallow brass rail, rising in pitch and stopping with a single rounded tick. A short clean sweep with a decisive end. |
| `screenshot` | A tiny mechanical camera shutter snaps twice, separated by a fraction of a beat. A dry close click with a brief thin spring ring. No motor, room ambience, or music. |
| `resume` | Two very light hoof taps on packed dirt, then one small brass buckle click. The rhythm steps forward naturally and ends cleanly. Dry, close and compact. |
| `launch-1` | Three accelerating horse hooves on packed dirt, a hand-sized steel ball whirs upward, then a short brass starting bell. A clean three-beat race start in under two seconds. No crowd, voice, or music. |
