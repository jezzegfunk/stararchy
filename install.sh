#!/bin/bash
# Installs Stararchy for the current user, or removes it with --uninstall.
set -euo pipefail

here=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
id=jezzegfunk.stararchy
bin=$HOME/.local/bin/stararchy
plugin=$HOME/.config/omarchy/plugins/$id
desktop=$HOME/.local/share/applications/stararchy.desktop
bindings=$HOME/.config/hypr/bindings.lua
state=$HOME/.local/state/stararchy
begin="-- >>> stararchy"
end="-- <<< stararchy"

remove_binding() {
  grep -qxF -- "$begin" "$bindings" || return 0
  sed -i "/^$begin\$/,/^$end\$/d" "$bindings"
}

check_hyprland() {
  hyprctl reload config-only >/dev/null
  local errors
  errors=$(hyprctl configerrors | sed '/^\s*$/d;/^no errors$/d')
  [[ -z $errors ]] || { echo "Hyprland reports config errors:" >&2; echo "$errors" >&2; return 1; }
}

if ((EUID == 0)); then
  echo "Run this as yourself, not as root." >&2
  exit 1
fi
for tool in omarchy omarchy-shell hyprctl uwsm-app systemd-run python3; do
  command -v "$tool" >/dev/null || { echo "Stararchy needs Omarchy 4; $tool was not found." >&2; exit 1; }
done
[[ -f $bindings ]] || { echo "Stararchy needs Omarchy 4; $bindings was not found." >&2; exit 1; }
python3 -c 'import tomllib' 2>/dev/null || { echo "Stararchy needs Python 3.11 or newer." >&2; exit 1; }

if systemctl --user is-active -q stararchy; then
  echo "Quit Star Citizen first." >&2
  exit 1
fi

if [[ ${1:-} == --uninstall ]]; then
  [[ ! -x $bin ]] || { "$bin" restore; "$bin" _undo_wine; }
  [[ ! -d $plugin ]] || { omarchy plugin disable "$id" || true; rm -r -- "$plugin"; }
  remove_binding
  rm -f -- "$bin" "$desktop" "$state/status.json" "$state/lock"
  rmdir --ignore-fail-on-non-empty -- "$state" 2>/dev/null || true
  check_hyprland
  echo "Stararchy removed. Star Citizen itself is untouched."
  exit 0
fi

install -Dm755 "$here/bin/stararchy" "$bin"
"$bin" restore --if-stale
[[ -e $state/status.json ]] || "$bin" restore

mkdir -p "$plugin/i18n"
install -m644 "$here/plugin/manifest.json" "$here/plugin/BarWidget.qml" "$plugin/"
install -m644 "$here"/plugin/i18n/*.json "$plugin/i18n/"
omarchy plugin validate "$plugin"

# The shell finds new plugins a moment after they land on disk.
omarchy-shell shell reloadPlugins >/dev/null
deadline=$((SECONDS + 15))
until grep -q "\"$id\"" <<< "$(omarchy plugin list --json)"; do
  ((SECONDS < deadline)) || { echo "The Omarchy shell did not pick up the plugin." >&2; exit 1; }
  sleep 0.2
done

grep -q "\"$id\"" "$HOME/.config/omarchy/shell.json" || {
  cp "$HOME/.config/omarchy/shell.json" "$HOME/.config/omarchy/shell.json.bak.$(date +%s)"
  omarchy bar put "$id" --section centerBegin
}

# LUG Helper's icon, unless you have put your own stararchy.png in your icon folder.
icon=starcitizen
[[ ! -e $HOME/.local/share/icons/hicolor/256x256/apps/stararchy.png ]] || icon=stararchy
mkdir -p "$(dirname "$desktop")"
# Replaced, not rewritten: the Omarchy shell misses a change made in place.
cat > "$desktop.new" <<EOF
[Desktop Entry]
Type=Application
Name=Star Citizen
Comment=Play Star Citizen in game mode
Exec=$bin play
Icon=$icon
Categories=Game;
EOF
mv -- "$desktop.new" "$desktop"

if ! grep -qxF -- "$begin" "$bindings"; then
  if grep -qE '^SUPER ALT \+ C ' <<< "$(omarchy menu keybindings --print)"; then
    echo "Super + Alt + C is already in use, so no key was bound."
  else
    cp "$bindings" "$bindings.bak.$(date +%s)"
    printf '%s\no.bind("SUPER + ALT + C", "Star Citizen", "%s play")\n%s\n' "$begin" "$bin" "$end" >> "$bindings"
  fi
fi
check_hyprland
echo
"$bin" doctor || true
echo
if grep -qxF -- "$begin" "$bindings"; then
  echo "Installed. Press Super + Alt + C to play."
else
  echo "Installed. Start Star Citizen from the app launcher, or run: stararchy play"
fi
