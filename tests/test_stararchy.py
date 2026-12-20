import importlib.machinery
import importlib.util
import os
import sys
import tempfile
import time
import unittest
import unittest.mock
from pathlib import Path

SCRIPT = str(Path(__file__).parent.parent / "bin/stararchy")
loader = importlib.machinery.SourceFileLoader("stararchy", SCRIPT)
sa = importlib.util.module_from_spec(importlib.util.spec_from_loader("stararchy", loader))
sys.dont_write_bytecode = True
loader.exec_module(sa)

T = "<2026-12-20T16:27:47.273Z> "
BOOT = T + '[CSessionManager::RequestFrontEnd] Started - RequestFrontEndReason="ProcessBootRequest"!'
MENU = T + "Loading screen for Frontend_Main : SC_Frontend closed after 1.49 seconds"
JOIN = T + "[+] [CIG] {Join PU} [0] id[00eafd18] status[1] port[64352]"
SHARD = T + "[Notice] <Join PU> address[192.0.2.1] port[64352] shard[pub_use1b_13459838_040] locationId[5] [Team]"
LIGHT = T + '[Notice] <Channel Disconnected> cause=30076 reason="DisconnectLight" frame=18659 isRemote=0'
MODE = T + "Loading GameModeRecord='SC_Default' with EGameModeId='SC_Default'"
SPAWN = T + "Loading screen for pu : SC_Frontend closed after 74.67 seconds"
LEAVE = T + '[Notice] <Channel Disconnected> cause=30016 reason="Remote Disconnect - Player requested disconnect" frame=1'
DROP = T + '[Notice] <Channel Disconnected> cause=30000 reason="Connection timed out" frame=1'
QUIT = T + "[Notice] <SystemQuit> CSystem::Quit invoked with - cause=30016"


class Log(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.path = Path(self.dir.name) / "Game.log"
        self.addCleanup(self.dir.cleanup)

    def states(self, *lines):
        log = sa.GameLog(self.path, 0)
        out = []
        for line in lines:
            log.feed(line)
            out.append(log.state)
        return out, log

    def test_whole_session(self):
        out, _ = self.states(BOOT, MENU, JOIN, SHARD, LIGHT, MODE, SPAWN, LEAVE, BOOT, MENU, QUIT)
        self.assertEqual(out, ["loading", "menu", "joining", "joining", "joining", "joining", "playing",
                               "playing", "loading", "menu", "quitting"])

    def test_shard_follows_the_session(self):
        _, log = self.states(BOOT, MENU, JOIN, SHARD, SPAWN)
        self.assertEqual(log.shard, "pub_use1b_13459838_040")
        log.feed(BOOT)
        self.assertEqual(log.shard, "")

    def test_drop_stays_until_menu(self):
        out, _ = self.states(BOOT, MENU, JOIN, SPAWN, DROP, BOOT, MENU)
        self.assertEqual(out[-3:], ["disconnected", "disconnected", "menu"])

    def test_old_log_is_ignored(self):
        self.path.write_text(QUIT + "\n")
        os.utime(self.path, (1, 1))
        log = sa.GameLog(self.path, time.time() - 5)
        log.poll()
        self.assertEqual(log.state, "starting")

    def test_partial_lines_and_replaced_log(self):
        self.path.write_text(BOOT + "\n" + MENU[:40])
        log = sa.GameLog(self.path, 0)
        log.poll()
        self.assertEqual(log.state, "loading")
        with open(self.path, "a") as file:
            file.write(MENU[40:] + "\n")
        log.poll()
        self.assertEqual(log.state, "menu")
        self.path.unlink()
        self.path.write_text(BOOT + "\n")
        log.poll()
        self.assertEqual(log.state, "loading")
        log.file.close()


class Processes(unittest.TestCase):
    def test_programs(self):
        root = rb"C:\Program Files\Roberts Space Industries"
        self.assertEqual(sa.program(root + rb"\RSI Launcher\RSI Launcher.exe" + b"\0"), "launcher")
        self.assertEqual(sa.program(b"/opt/wine\0" + root + rb"\RSI Launcher\RSI Launcher.exe" + b"\0--type=gpu\0"), "launcher")
        self.assertEqual(sa.program(root + rb"\StarCitizen\LIVE\Bin64\StarCitizen.exe" + b"\0-x\0"), "game")
        self.assertEqual(sa.program(rb"StarCitizen_Launcher.exe"), "game")
        self.assertIsNone(sa.program(rb"C:\windows\system32\explorer.exe" + b"\0/desktop\0"))
        self.assertIsNone(sa.program(b"bash\0/home/x/star-citizen/sc-launch.sh\0"))

    def test_gap_between_programs_is_not_an_exit(self):
        presence = sa.Presence()
        self.assertEqual(presence.update(set(), 0), set())
        self.assertEqual(presence.update({"launcher"}, 1), {"launcher"})
        self.assertEqual(presence.update(set(), 3), {"launcher"})
        self.assertEqual(presence.update(set(), 1 + sa.GONE_AFTER), set())


class WineSettings(unittest.TestCase):
    def test_reads_only_the_given_key(self):
        reg = ('[Control Panel\\\\Colors] 1797716265\n#time=1dd\n"ActiveBorder"="180 180 180"\n"Window"="255 255 255"\n\n'
               '[Control Panel\\\\Desktop] 1\n"ActiveBorder"="1 2 3"\n')
        self.assertEqual(sa.read_values(reg, r"Control Panel\Colors"), {"ActiveBorder": "180 180 180", "Window": "255 255 255"})
        self.assertEqual(sa.read_values("[Software] 1\n", r"Control Panel\Colors"), {})
        app = '[Software\\\\Wine\\\\AppDefaults\\\\starcitizen.exe\\\\X11 Driver] 1\n"UseTakeFocus"="N"\n'
        self.assertEqual(sa.read_values(app, sa.WINE_SETTINGS[1][0]), sa.MOUSE)


    def test_upgrade_keeps_the_first_originals(self):
        with tempfile.TemporaryDirectory() as folder, \
                unittest.mock.patch.object(sa, "STATE", Path(folder)), \
                unittest.mock.patch.object(sa, "write_values") as write:
            prefix = Path(folder)
            (prefix / "user.reg").write_text(
                '[Software\\\\Wine\\\\AppDefaults\\\\starcitizen.exe\\\\X11 Driver] 1\n"UseTakeFocus"="Y"\n')
            sa.write_json(prefix / "wine-focus.json", {"UseTakeFocus": None})
            sa.apply_wine_settings({"prefix": prefix, "smooth_motion": False})
            self.assertEqual(sa.read_json(prefix / "wine-focus.json"), {"UseTakeFocus": None})
            self.assertEqual(write.call_args[0][1][sa.WINE_SETTINGS[1][0]], sa.MOUSE)


    def test_smooth_motion_is_opt_in(self):
        name = "NVPRESENT_ENABLE_SMOOTH_MOTION"
        with unittest.mock.patch.dict(os.environ):
            os.environ.pop(name, None)
            self.assertNotIn(name, sa.launch_env({"smooth_motion": False}))
            self.assertEqual(sa.launch_env({"smooth_motion": True})[name], "1")

    def test_wayland_drops_the_x_display(self):
        with unittest.mock.patch.dict(os.environ, {"DISPLAY": ":0"}):
            self.assertEqual(sa.launch_env({"smooth_motion": False, "wayland": False})["DISPLAY"], ":0")
            self.assertNotIn("DISPLAY", sa.launch_env({"smooth_motion": False, "wayland": True}))

    def test_game_asks_for_fullscreen_itself_under_wayland(self):
        self.assertIn("fullscreen = true", sa.game_rule(False))
        self.assertNotIn("fullscreen", sa.game_rule(True))
        self.assertIn("float = true", sa.game_rule(True))

    def test_wayland_is_the_default(self):
        with unittest.mock.patch.object(sa, "CONFIG", Path("/nonexistent/config.toml")):
            self.assertIs(sa.load_config()["wayland"], True)

    def test_launcher_avoids_dxvk_only_with_smooth_motion(self):
        with tempfile.TemporaryDirectory() as folder, \
                unittest.mock.patch.object(sa, "STATE", Path(folder)), \
                unittest.mock.patch.object(sa, "write_values") as write:
            prefix, launcher = Path(folder), sa.WINE_SETTINGS[2][0]
            others = "".join("[" + key.replace("\\", "\\\\") + "] 1\n" + "".join(f'"{n}"="{v}"\n' for n, v in values.items()) + "\n"
                             for key, values, _ in sa.WINE_SETTINGS[:2])
            header = "[" + launcher.replace("\\", "\\\\") + "] 1\n"
            for present, wanted, change in ((False, False, None), (False, True, "builtin"), (True, True, None), (True, False, "gone")):
                write.reset_mock()
                (prefix / "user.reg").write_text(others + header + ('"d3d11"="builtin"\n"dxgi"="builtin"\n' if present else ""))
                sa.apply_wine_settings({"prefix": prefix, "smooth_motion": wanted})
                if change:
                    write.assert_called_once_with(prefix, {
                        launcher: dict.fromkeys(("d3d11", "dxgi"), None if change == "gone" else change)})
                else:
                    write.assert_not_called()


class Config(unittest.TestCase):
    def test_prefix_comes_from_lug_helper_unless_set(self):
        with tempfile.TemporaryDirectory() as folder, \
                unittest.mock.patch.object(sa, "CONFIG", Path(folder) / "config.toml"), \
                unittest.mock.patch.object(sa, "LUG_PREFIX", Path(folder) / "winedir.conf"):
            self.assertEqual(sa.load_config()["prefix"], Path.home() / "Games/star-citizen")
            sa.LUG_PREFIX.write_text("/games/sc\n")
            self.assertEqual(sa.load_config()["prefix"], Path("/games/sc"))
            sa.CONFIG.write_text('prefix = "~/elsewhere"\n')
            self.assertEqual(sa.load_config()["prefix"], Path.home() / "elsewhere")


class Doctor(unittest.TestCase):
    MONITORS = [{"name": f"DP-{n}", "model": "", "width": 3840, "height": 2160, "refreshRate": rate,
                 "x": x, "y": 0, "scale": 1.6, "transform": 0} for n, rate, x in ((1, 239.991, 2400), (2, 59.997, 0))]

    def diagnose(self, prefix, rules=""):
        (prefix / "monitors.lua").write_text(rules)
        answers = {"monitors": self.MONITORS, "workspacerules": []}
        with unittest.mock.patch.object(sa, "hypr_json", answers.get), \
                unittest.mock.patch.object(sa, "MONITOR_RULES", prefix / "monitors.lua"), \
                unittest.mock.patch.object(sa, "PANEL_RULES", prefix / "none"):
            return list(sa.diagnose({"prefix": prefix, "channel": "LIVE", "workspace": ""}))

    def test_reports(self):
        with tempfile.TemporaryDirectory() as folder:
            prefix = Path(folder)
            self.assertEqual([level for level, _ in self.diagnose(prefix)], ["problem"])
            wine = prefix / "runner/bin/wine"
            wine.parent.mkdir(parents=True)
            wine.touch(0o755)
            script = prefix / "sc-launch.sh"
            script.write_text(f'export wine_path="{wine.parent}"\n')
            script.chmod(0o755)
            notes = [text for level, text in self.diagnose(prefix) if level == "note"]
            self.assertIn('hl.monitor({ output = "DP-2", mode = "3840x2160@60.00", position = "0x0", scale = 1.6 })', notes[-1])
            log = sa.game_folder({"prefix": prefix, "channel": "LIVE"}) / "Game.log"
            log.parent.mkdir(parents=True)
            log.write_text("DLSS initialized successfully\n")
            rules = "".join(sa.monitor_line(m) + "\n" for m in self.MONITORS)
            self.assertEqual({level for level, _ in self.diagnose(prefix, rules)}, {"ok"})


class Desktop(unittest.TestCase):
    def test_workspace_is_last_on_fastest_monitor(self):
        monitors = [{"name": "A", "refreshRate": 60}, {"name": "B", "refreshRate": 240}]
        rules = [{"workspaceString": "1", "monitor": "A"}, {"workspaceString": "2", "monitor": "B"},
                 {"workspaceString": "6", "monitor": "B"}, {"workspaceString": "special:x"}]
        self.assertEqual(sa.pick_workspace(monitors, rules), "6")
        self.assertEqual(sa.pick_workspace([], None), "6")

    def test_launcher_steps_aside_for_the_game(self):
        hidden = "special:" + sa.TRAY_WORKSPACE
        def client(address, cls, workspace):
            return {"address": address, "class": cls, "workspace": {"name": workspace}}
        launcher = client("0xa", "rsi launcher.exe", "6")
        game = client("0xb", "starcitizen.exe", "6")
        tucked = set()
        self.assertEqual(sa.tuck_moves([launcher], "6", tucked), [])
        self.assertEqual(sa.tuck_moves([launcher, game], "6", tucked), [("0xa", hidden)])
        self.assertEqual(sa.tuck_moves([client("0xa", "rsi launcher.exe", hidden), game], "6", tucked), [])
        self.assertEqual(sa.tuck_moves([launcher, game], "6", tucked), [], "brought back by hand, so it stays")
        self.assertEqual(sa.tuck_moves([client("0xa", "rsi launcher.exe", hidden)], "6", tucked), [("0xa", "6")])
        self.assertEqual(tucked, set())

    def test_closing_the_launcher_ends_the_session(self):
        window, game = [{"class": "rsi launcher.exe"}], [{"class": "starcitizen.exe"}]
        both = {"launcher", "game"}
        w = sa.LauncherWindow()
        self.assertFalse(w.closed([], {"launcher"}, 0), "still starting, no window yet")
        self.assertFalse(w.closed([], {"launcher"}, 60))
        self.assertFalse(w.closed(window, {"launcher"}, 61))
        self.assertFalse(w.closed(game, both, 100), "the game keeps it going")
        self.assertFalse(w.closed(None, {"launcher"}, 200), "no answer from Hyprland")
        self.assertFalse(w.closed([], {"launcher"}, 105), "the game just ended")
        self.assertTrue(w.closed([], {"launcher"}, 110))
        self.assertFalse(w.closed([], {"launcher"}, 130), "only once")

    def test_only_monitors_with_their_own_rule_move(self):
        with tempfile.TemporaryDirectory() as folder, \
                unittest.mock.patch.object(sa, "MONITOR_RULES", Path(folder) / "monitors.lua"), \
                unittest.mock.patch.object(sa, "PANEL_RULES", Path(folder) / "settings"):
            monitors = [{"name": n, "model": m} for n, m in (("DP-1", "A1"), ("DP-2", "B2"), ("DP-3", "C3"), ("DP-4", ""))]
            self.assertEqual(sa.movable_monitors(monitors), [])
            sa.MONITOR_RULES.write_text('hl.monitor({\n  output = "DP-1",\n})\n-- hl.monitor({ output = "DP-2" })\n'
                                        'hl.monitor({ output = "" })\n')
            sa.PANEL_RULES.write_text("\t0x0\t\t\tMaker C3 123\n")
            self.assertEqual(sa.movable_monitors(monitors), ["DP-1", "DP-3"])


if __name__ == "__main__":
    unittest.main()
