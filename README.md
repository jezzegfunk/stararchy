# Stararchy

Star Citizen, as if it were made for [Omarchy](https://omarchy.org).

One key launches the game, the desktop gets out of the way, the bar shows what the
game is doing, and everything is back as it was when you quit.

![The RSI Launcher on its own workspace, with "Launcher" in the bar](docs/launcher.jpg)

Stararchy doesn't install Star Citizen. The
[Star Citizen Linux Users Group](https://github.com/starcitizen-lug) has that
solved, and this project builds on their work.

> **Early days.** Built and tested on one machine: Omarchy 4.6, an NVIDIA RTX 5080
> and two 4K monitors. AMD, Intel and other monitor setups are untested.
> Reports are very welcome, including "it just worked".

## What it does

- **Opens on its own workspace**, launcher included, with the game fullscreen.
  The launcher steps out of sight while the game runs and comes back when it quits.
- **Gives the launcher a single title bar**, its own. Move it with Super + drag.
- **Keeps the mouse in the game** on multi-monitor setups, with the camera still
  working after you switch workspaces and back.
- **Sets up the desktop for playing:** variable refresh rate, do-not-disturb and
  stay-awake on, night light off.
- **Shows live status in the bar:** loading, main menu, joining, in the 'verse,
  disconnected. Click it to jump to the game.
- **Runs on Wayland natively**, through Wine's own Wayland driver instead of XWayland.
- **Tidies Wine's rough edges:** no stray white tray window, no white launcher frame.
- **Puts the desktop back** when the game exits, even after a crash.

It stays outside the game: no injection, no memory reading, no changed game files.
It manages windows and settings, and reads the log the game writes.

## Install

You need:

- Omarchy 4
- Star Citizen installed with [LUG Helper](https://github.com/starcitizen-lug/lug-helper)

```bash
git clone https://github.com/jezzegfunk/stararchy.git
cd stararchy
./install.sh
```

The installer ends with a check of your setup and tells you what to fix, if
anything. Then press **Super + Alt + C**. If that key is already taken, Stararchy
leaves it alone; use the app launcher or `stararchy play`.

To update, run `git pull` and `./install.sh` again. To remove it, run
`./install.sh --uninstall`.

## Commands

| Command | |
|---|---|
| `stararchy play` | Launch, or focus the game if it is already running |
| `stararchy doctor` | Check your setup and suggest fixes |
| `stararchy status [--json]` | What the game is doing |
| `stararchy restore` | Put the desktop back now, leaving the game running |

## Settings

All optional, in `~/.config/stararchy/config.toml`:

```toml
prefix = "~/Games/star-citizen"  # default: where LUG Helper installed the game
channel = "LIVE"                 # or "PTU"
workspace = "6"                  # default: the last workspace bound to your fastest monitor, or 6
vrr = true                       # set to false if your display flickers
smooth_motion = false            # experimental, see below
wayland = true                   # set to false to run through XWayland instead
```

`wayland` runs the game and launcher with Wine's Wayland driver, so they talk to
Hyprland directly. Through XWayland, the inventory could show a dragged item twice
after you switched workspaces and back. Set it to false if the game opens on the
wrong monitor or won't start.

`smooth_motion` asks the NVIDIA driver to generate extra frames (RTX 40 and newer).
Star Citizen has no frame generation of its own. The game may block it, Stararchy
won't work around that, and how its anti-cheat treats it is unknown.

## If something is wrong

Start with `stararchy doctor`.

- **The mouse reaches another monitor.** That monitor needs its own rule in
  `~/.config/hypr/monitors.lua`, which Omarchy doesn't add by default.
  `stararchy doctor` prints the exact line to add.
- **The launcher is gone but still running** (it went to the tray). Press the key
  or click the dock icon again to bring it back.
- **The desktop is stuck in game mode, or the mouse acts up.** Run
  `stararchy restore`.
- **The game did not start.** Look in `sc-launch.log` in your Star Citizen folder.
  If the game doesn't start without Stararchy either, the
  [LUG wiki](https://wiki.starcitizen-lug.org) is the place to look.
- **DLSS is missing in the game's settings.** It needs DXVK-NVAPI in the Wine
  prefix, which LUG Helper can install.

Still stuck? [Open an issue](https://github.com/jezzegfunk/stararchy/issues) with
the output of `stararchy doctor`. Don't post your whole `Game.log`: it can contain
your account details.

## What it changes on your system

The installer adds:

- `~/.local/bin/stararchy` and an app launcher entry
- a bar widget in `~/.config/omarchy/plugins/jezzegfunk.stararchy`, placed in
  `~/.config/omarchy/shell.json`
- a marked key binding in `~/.config/hypr/bindings.lua`

It backs up the two config files before changing them.

On the first launch it also changes settings in the game's Wine prefix: dark colors
for window frames, and `UseTakeFocus=N` for the game, the usual advice for input
lost after switching windows. With `smooth_motion` on and `wayland` off, the launcher
(not the game) also draws with Wine's own Direct3D instead of DXVK, because it
otherwise crashes when it quits. These stay until you uninstall, which restores the originals.

While you play, window rules and monitor positions change in Hyprland's memory only.

### How the mouse hold works

While the fullscreen game has the focus, your other monitors are moved far away in
Hyprland's layout, so the pointer has nowhere to go. Their picture doesn't change,
and they are back as soon as you switch to anything else, with a key such as
Super + 1. Hyprland's own `confine_pointer` rule isn't used because it can swallow the
movement that turns the game's camera.

## Roadmap

- [x] Game mode and live bar status
- [x] Mouse hold on multi-monitor setups
- [x] Wine's Wayland driver by default, fixing input after switching workspaces
- [x] Launcher with a single title bar that steps aside during play and comes back from the tray
- [x] NVIDIA Smooth Motion (experimental)
- [x] `stararchy doctor` setup checks
- [ ] Runner comparison: XWayland, Wine Wayland and GE-Proton, with frame times
- [ ] HDR
- [ ] Update guard: snapshot the prefix, roll back with one key
- [ ] Keyboard-driven Stararchy panel
- [ ] Second-monitor companion

## Contributing

Reports from other hardware help most right now. For code, the rules are short:
feel native to Omarchy, undo every desktop change, stay outside the game, and test
what you claim.

```bash
python3 -m unittest discover tests
shellcheck install.sh
```

Everything is in [`bin/stararchy`](bin/stararchy), plain Python with no
dependencies, and [`plugin/`](plugin), the bar widget. Widget translations go in
`plugin/i18n/`, one file per language.

## License

[MIT](LICENSE)

---

Stararchy is an unofficial fan project. It is not affiliated with or endorsed by
Cloud Imperium Games, Roberts Space Industries, Omarchy or the Star Citizen Linux
Users Group. Star Citizen is a trademark of its respective owner.
