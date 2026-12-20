import QtQuick
import Quickshell
import Quickshell.Io
import qs.Commons
import qs.Ui

// Shows what Star Citizen is doing, from the status file `stararchy` writes.
// Takes no room in the bar while the game is off.
BarWidget {
  id: root
  moduleName: "jezzegfunk.stararchy"
  implicitWidth: shown ? button.implicitWidth : 0
  implicitHeight: shown ? button.implicitHeight : 0

  readonly property var known: ["launcher", "starting", "loading", "menu", "joining", "playing", "disconnected", "quitting"]
  readonly property string command: Quickshell.env("HOME") + "/.local/bin/stararchy"
  property string phase: "off"
  property string shard: ""
  readonly property bool shown: known.indexOf(phase) !== -1

  function read(text) {
    var data = {}
    try { data = JSON.parse(text) || {} } catch (error) { }
    phase = known.indexOf(data.state) !== -1 ? data.state : "off"
    shard = /^\w{1,64}$/.test(data.shard || "") ? data.shard : ""
  }

  Translations { id: strings; directory: Qt.resolvedUrl("i18n") }

  FileView {
    path: Quickshell.env("HOME") + "/.local/state/stararchy/status.json"
    watchChanges: true
    printErrors: false
    onFileChanged: reload()
    onLoaded: root.read(text())
  }

  // A power cut mid-game leaves game mode's settings behind; undo them at login.
  Process {
    running: true
    command: [root.command, "restore", "--if-stale"]
  }

  WidgetButton {
    id: button
    anchors.fill: parent
    bar: root.bar
    visible: root.shown
    active: root.phase === "disconnected"
    text: !root.shown ? "" : root.vertical ? "󱓞" : "󱓞  " + strings.t("state." + root.phase)
    tooltipText: root.shard ? strings.t("tooltip.shard").arg(root.shard) : strings.t("tooltip")
    onPressed: Quickshell.execDetached([root.command, "focus"])
  }
}
