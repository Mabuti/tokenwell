#!/usr/bin/env bash
set -euo pipefail

# `tokenwell purge` is the thorough path: it also removes each Profile's
# credential from the OS keystore, which needs the config that names those
# Profiles to still exist. This script only handles the case where the CLI is
# already gone or broken.
#
# Look for the installed launcher by path first: ~/.local/bin is often not on
# PATH (a fresh account), and a PATH-only lookup would skip the purge and leave
# the stored credentials behind. The install's own venv copy goes first, then
# the symlink in ~/.local/bin, then whatever is on PATH.
INSTALL_ROOT="$HOME/.local/share/tokenwell"
LEGACY_INSTALL_ROOT="$HOME/.local/share/claude-unlimited"
LAUNCHER=""
canonical_file() {
  local path="$1" target dir
  while [ -L "$path" ]; do
    dir="$(cd -P "$(dirname "$path")" >/dev/null 2>&1 && pwd)" || return 1
    target="$(readlink "$path")" || return 1
    case "$target" in /*) path="$target" ;; *) path="$dir/$target" ;; esac
  done
  dir="$(cd -P "$(dirname "$path")" >/dev/null 2>&1 && pwd)" || return 1
  printf '%s/%s\n' "$dir" "$(basename "$path")"
}

is_tokenwell_launcher() {
  local resolved
  resolved="$(canonical_file "$1")" || return 1
  case "$resolved" in
    "$INSTALL_ROOT"/venv/bin/*|"$LEGACY_INSTALL_ROOT"/venv/bin/*) return 0 ;;
    *) return 1 ;;
  esac
}

for candidate in \
  "$INSTALL_ROOT/venv/bin/tokenwell" \
  "$LEGACY_INSTALL_ROOT/venv/bin/tokenwell" \
  "$HOME/.local/bin/tokenwell" \
  "$(command -v tokenwell 2>/dev/null || true)"; do
  if [ -n "$candidate" ] && [ -f "$candidate" ] && [ -x "$candidate" ] && is_tokenwell_launcher "$candidate"; then
    LAUNCHER="$candidate"
    break
  fi
done
if [ -z "$LAUNCHER" ]; then
  for candidate in \
    "$HOME/.local/bin/tw" \
    "$INSTALL_ROOT/venv/bin/tw" \
    "$LEGACY_INSTALL_ROOT/venv/bin/tw" \
    "$HOME/.local/bin/claude-unlimited" \
    "$LEGACY_INSTALL_ROOT/venv/bin/claude-unlimited" \
    "$HOME/.local/bin/cu" \
    "$INSTALL_ROOT/venv/bin/cu" \
    "$LEGACY_INSTALL_ROOT/venv/bin/cu" \
    "$(command -v tw 2>/dev/null || true)" \
    "$(command -v cu 2>/dev/null || true)" \
    "$(command -v claude-unlimited 2>/dev/null || true)"; do
    if [ -n "$candidate" ] && [ -f "$candidate" ] && [ -x "$candidate" ] && is_tokenwell_launcher "$candidate"; then
      LAUNCHER="$candidate"
      break
    fi
  done
fi
if [ -n "$LAUNCHER" ]; then
  # Not `exec`: a launcher that cannot start at all (its interpreter is gone)
  # must fall through to the manual removal below. Any other exit status is
  # purge's own answer — including declining its confirmation — and is final.
  purge_status=0
  "$LAUNCHER" purge ${1+"$@"} || purge_status=$?
  case "$purge_status" in
    126|127) echo "$LAUNCHER could not be run (exit $purge_status)." ;;
    *) exit "$purge_status" ;;
  esac
fi

echo "The tokenwell command isn't available — removing files directly."
echo "NOTE: stored credentials cannot be removed this way, because the config"
echo "that names them is about to go. Remove entries with the service prefix"
echo "'tokenwell.oauth.' or 'claude-unlimited.oauth.' from your OS keystore by"
echo "hand if you want them gone."
echo

# Tear down the background service first, so its files aren't orphaned. Without
# this the Linux systemd --user unit stays enabled and pointed at a python that
# no longer exists — producing exec failures on every login — and the macOS
# LaunchAgent stays registered too.
case "$(uname -s)" in
  Linux)
    if command -v systemctl >/dev/null 2>&1; then
      systemctl --user disable --now tokenwell.service 2>/dev/null || true
      systemctl --user disable --now claude-unlimited.service 2>/dev/null || true
      rm -f "$HOME/.config/systemd/user/tokenwell.service"
      rm -f "$HOME/.config/systemd/user/claude-unlimited.service"
      systemctl --user daemon-reload 2>/dev/null || true
    fi
    command -v loginctl >/dev/null 2>&1 && loginctl disable-linger "$(id -un)" 2>/dev/null || true
    ;;
  Darwin)
    PLIST="$HOME/Library/LaunchAgents/com.tokenwell.daemon.plist"
    if [ -f "$PLIST" ]; then
      launchctl bootout "gui/$(id -u)/com.tokenwell.daemon" 2>/dev/null || true
      rm -f "$PLIST"
    fi
    LEGACY_PLIST="$HOME/Library/LaunchAgents/com.claude-unlimited.daemon.plist"
    launchctl bootout "gui/$(id -u)/com.claude-unlimited.daemon" 2>/dev/null || true
    rm -f "$LEGACY_PLIST"
    # The HUD is a separate app with its own login item. Left behind, it keeps
    # starting on every login and polling a daemon that is no longer there.
    HUD_PLIST="$HOME/Library/LaunchAgents/ai.devdock.claude-unlimited.hud.plist"
    launchctl bootout "gui/$(id -u)/ai.devdock.claude-unlimited.hud" 2>/dev/null || true
    rm -f "$HUD_PLIST"
    NEW_HUD_PLIST="$HOME/Library/LaunchAgents/com.tokenwell.hud.plist"
    launchctl bootout "gui/$(id -u)/com.tokenwell.hud" 2>/dev/null || true
    rm -f "$NEW_HUD_PLIST"
    pkill -f "HUD - Heads-Up Display.app/Contents/MacOS/" 2>/dev/null || true
    rm -rf "$HOME/Applications/HUD - Heads-Up Display.app" "$HOME/Applications/CapacityWidget.app"
    ;;
esac

# Remove advertised and compatibility launcher names, including dangling links.
rm -f "$HOME/.local/bin/tokenwell" "$HOME/.local/bin/tw" "$HOME/.local/bin/cu" "$HOME/.local/bin/claude-unlimited"
rm -rf "$HOME/.local/share/tokenwell" "$HOME/.local/share/claude-unlimited" "$HOME/.tokenwell" "$HOME/.claude-unlimited"
echo "Removed. ~/.claude was left untouched."
