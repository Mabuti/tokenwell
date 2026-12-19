#!/usr/bin/env bash
set -euo pipefail

REPO_URL="${TOKENWELL_REPO:-${CLAUDE_UNLIMITED_REPO:-https://github.com/Mabuti/tokenwell.git}}"
REPO_BRANCH="${TOKENWELL_BRANCH:-${CLAUDE_UNLIMITED_BRANCH:-main}}"
INSTALL_SCRIPT_PATH="${BASH_SOURCE[0]:-}"
INSTALL_ROOT="$HOME/.local/share/tokenwell"
VENV_BACKUP="$INSTALL_ROOT/venv.previous"
LEGACY_INSTALL_ROOT="$HOME/.local/share/claude-unlimited"
BIN_DIR="$HOME/.local/bin"
PATH_NOTE=""
LEGACY_SERVICE_STOPPED=0
export TOKENWELL_NO_MIGRATE=1
SOURCE_DIR=""
CLONED=""
DOCTOR_FAILED=0

# Works two ways: run from a checkout (./install.sh), or piped straight from
# the network (curl … | bash), in which case there is no checkout to copy from
# and the sources are cloned into a temp directory first.
cleanup() {
  local cloned="${CLONED:-}"
  if [ -n "$cloned" ]; then
    rm -rf "$cloned" || true
  fi
}

wait_for_legacy_pid() {
  local pid_file="$HOME/.claude-unlimited/daemon.pid" pid pid_check
  for pid_check in 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15 16 17 18 19 20; do
    if [ ! -f "$pid_file" ]; then return 0; fi
    pid="$(tr -d '[:space:]' < "$pid_file" 2>/dev/null || true)"
    if [ -z "$pid" ] || ! kill -0 "$pid" 2>/dev/null; then return 0; fi
    sleep 0.25
  done
  echo "Legacy service stopped, but its daemon process ($pid) did not exit." >&2
  return 1
}

stop_legacy_service() {
  case "$(uname -s)" in
    Linux)
      if command -v systemctl >/dev/null 2>&1 && systemctl --user is-active --quiet claude-unlimited.service; then
        if ! stop_output="$(systemctl --user stop claude-unlimited.service 2>&1)"; then
          echo "Could not stop claude-unlimited.service: $stop_output" >&2
          return 1
        fi
        LEGACY_SERVICE_STOPPED=1
        wait_for_legacy_pid || return 1
      fi
      ;;
    Darwin)
      if launchctl print "gui/$(id -u)/com.claude-unlimited.daemon" >/dev/null 2>&1; then
        if ! stop_output="$(launchctl bootout "gui/$(id -u)/com.claude-unlimited.daemon" 2>&1)"; then
          echo "Could not stop com.claude-unlimited.daemon: $stop_output" >&2
          return 1
        fi
        LEGACY_SERVICE_STOPPED=1
        wait_for_legacy_pid || return 1
      fi
      ;;
  esac
}

restore_legacy_service() {
  [ "$LEGACY_SERVICE_STOPPED" -eq 1 ] || return 0
  local legacy_data="$HOME/.claude-unlimited" new_data="$HOME/.tokenwell" legacy_target="" plist=""
  if [ -f "$new_data/tokenwell.db" ]; then
    if [ -L "$legacy_data" ]; then
      legacy_target="$(readlink "$legacy_data" 2>/dev/null || true)"
    fi
    if [ "$legacy_target" = "$new_data" ] || [ ! -f "$legacy_data/claude_unlimited.db" ]; then
      echo "Legacy data has been migrated; leaving the legacy service stopped. Start Tokenwell with: tw start" >&2
      LEGACY_SERVICE_STOPPED=0
      return 0
    fi
  fi
  case "$(uname -s)" in
    Linux)
      if systemctl --user start claude-unlimited.service >/dev/null 2>&1; then
        echo "Legacy service restored after the failed upgrade." >&2
      else
        echo "Could not restart claude-unlimited.service after the failed upgrade." >&2
      fi
      ;;
    Darwin)
      plist="$HOME/Library/LaunchAgents/com.claude-unlimited.daemon.plist"
      if [ -f "$plist" ]; then
        if launchctl bootstrap "gui/$(id -u)" "$plist" >/dev/null 2>&1; then
          echo "Legacy service restored after the failed upgrade." >&2
        else
          echo "Could not restart com.claude-unlimited.daemon after the failed upgrade." >&2
        fi
      else
        echo "Could not restart com.claude-unlimited.daemon: its plist is missing." >&2
      fi
      ;;
  esac
  LEGACY_SERVICE_STOPPED=0
}

on_exit() {
  local status=$?
  if [ "$status" -ne 0 ] && [ -e "$VENV_BACKUP" ]; then
    rm -rf "$INSTALL_ROOT/venv"
    mv "$VENV_BACKUP" "$INSTALL_ROOT/venv" || true
  fi
  if [ "${LEGACY_SERVICE_STOPPED:-0}" -eq 1 ]; then
    restore_legacy_service || true
  fi
  cleanup
  return "$status"
}

venv_usable() {
  local venv_dir="$1"
  [ -x "$venv_dir/bin/python" ] &&
    (cd / && "$venv_dir/bin/python" -I -c 'from tokenwell.config import resolve_install_port' >/dev/null 2>&1)
}

setup_venv() {
  echo "Setting up an isolated environment…"
  if venv_usable "$INSTALL_ROOT/venv"; then
    # A verified current environment replaces any older rollback point.
    rm -rf "$VENV_BACKUP"
    mv "$INSTALL_ROOT/venv" "$VENV_BACKUP"
  elif venv_usable "$VENV_BACKUP"; then
    # Keep the only usable environment as rollback after an interrupted install.
    rm -rf "$INSTALL_ROOT/venv"
  else
    rm -rf "$INSTALL_ROOT/venv" "$VENV_BACKUP"
  fi
  if ! python3 -m venv "$INSTALL_ROOT/venv"; then
    rm -rf "$INSTALL_ROOT/venv"
    [ ! -e "$VENV_BACKUP" ] || mv "$VENV_BACKUP" "$INSTALL_ROOT/venv"
    echo "Could not rebuild the Tokenwell Python environment; previous environment restored." >&2
    return 1
  fi
  # --no-cache-dir: this venv is built once and never shares wheels with
  # anything else, so the cache buys nothing — and a corrupt entry in the user's
  # existing pip cache prints alarming warnings during an otherwise clean install.
  PIP="$INSTALL_ROOT/venv/bin/pip"
  if ! "$PIP" install --upgrade pip -q --no-cache-dir --disable-pip-version-check ||
      ! "$PIP" install "$INSTALL_ROOT/app" -q --no-cache-dir --disable-pip-version-check ||
      ! venv_usable "$INSTALL_ROOT/venv"; then
    rm -rf "$INSTALL_ROOT/venv"
    [ ! -e "$VENV_BACKUP" ] || mv "$VENV_BACKUP" "$INSTALL_ROOT/venv"
    echo "Could not verify the Tokenwell Python environment; previous environment restored." >&2
    return 1
  fi
}

resolve_install_port() {
  if ! PORT="$("$INSTALL_ROOT/venv/bin/python" -c 'from tokenwell.config import resolve_install_port; print(resolve_install_port())' 2>/dev/null)"; then
    echo "Tokenwell installer port lookup failed: Python exited with a non-zero status." >&2
    return 1
  fi
  case "$PORT" in
    ''|*[!0-9]*) echo "Tokenwell installer port lookup failed: Python returned non-numeric output." >&2; return 1 ;;
  esac
  rm -rf "$VENV_BACKUP"
}

check_install_doctor() {
  if ! PATH="$BIN_DIR:$PATH" "$CLI" doctor; then
    DOCTOR_FAILED=1
    echo "Doctor found something to fix; continuing with service installation." >&2
  fi
}

main() {
local script_dir=""
if [ -n "$INSTALL_SCRIPT_PATH" ]; then
  script_dir="$(dirname "$INSTALL_SCRIPT_PATH")"
fi
if [ -n "$script_dir" ] && [ -f "$script_dir/pyproject.toml" ] && {
  [ -f "$script_dir/tokenwell/__init__.py" ] ||
  grep -Eq "^[[:space:]]*name[[:space:]]*=[[:space:]]*[\"']tokenwell[\"']([[:space:]]*#.*)?$" "$script_dir/pyproject.toml"
}; then
  SOURCE_DIR="$(cd "$script_dir" && pwd)"
else
  SOURCE_DIR="$(mktemp -d)"
  CLONED="$SOURCE_DIR"
fi
trap on_exit EXIT

echo "Tokenwell installer"
echo "=========================="

if ! stop_legacy_service; then
  echo "Legacy service was not safely stopped; no backup or Tokenwell install was started." >&2
  exit 1
fi

# Keep a recoverable copy before installing or invoking the new command. A
# symlink is the migration compatibility path, not user data to duplicate.
LEGACY_DATA_ROOT="$HOME/.claude-unlimited"
if [ -d "$LEGACY_DATA_ROOT" ] && [ ! -L "$LEGACY_DATA_ROOT" ]; then
  LEGACY_BACKUP="$HOME/.claude-unlimited.bak-$(date +%Y%m%d-%H%M%S)"
  if [ ! -e "$LEGACY_BACKUP" ]; then
    cp -a "$LEGACY_DATA_ROOT" "$LEGACY_BACKUP"
    echo "Backed up legacy data to: $LEGACY_BACKUP"
  fi
fi
if [ -d "$LEGACY_INSTALL_ROOT" ]; then
  echo "Old install found at $LEGACY_INSTALL_ROOT; it is no longer used and can be removed after you check the upgrade."
fi

missing=""
command -v python3 >/dev/null 2>&1 || missing="$missing python3"
command -v claude  >/dev/null 2>&1 || missing="$missing claude"
[ -n "$CLONED" ] && { command -v git >/dev/null 2>&1 || missing="$missing git"; }
if [ -n "$missing" ]; then
  echo "Missing required command(s):$missing" >&2
  echo "Install them first, then re-run this installer." >&2
  exit 1
fi

if ! python3 -c 'import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)'; then
  echo "Python 3.10 or newer is required (found $(python3 -V 2>&1))." >&2
  exit 1
fi

# Debian/Ubuntu ship python3 WITHOUT venv/ensurepip — `python3 -m venv` then
# fails halfway through this script. Check up front with an actionable message
# rather than aborting mid-install after files are already copied.
if ! python3 -c 'import ensurepip, venv' >/dev/null 2>&1; then
  echo "Python's venv/ensurepip module is missing — on Debian/Ubuntu install it with:" >&2
  echo "  sudo apt install python3-venv" >&2
  exit 1
fi

# curl is used for the health probe near the end; warn (don't abort) if absent
# so the install still completes on a minimal server without it.
command -v curl >/dev/null 2>&1 || echo "NOTE: curl not found — skipping the post-install dashboard health check."

if [ -n "$CLONED" ]; then
  echo "Downloading Tokenwell…"
  git clone --depth 1 --branch "$REPO_BRANCH" "$REPO_URL" "$SOURCE_DIR" --quiet
fi

mkdir -p "$INSTALL_ROOT" "$BIN_DIR"
rm -rf "$INSTALL_ROOT/app"
cp -R "$SOURCE_DIR" "$INSTALL_ROOT/app"
rm -rf "$INSTALL_ROOT/app/.git"
find "$INSTALL_ROOT/app" -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true

setup_venv || exit 1

# Keep the backup through doctor and the port lookup, the remaining Python
# calls that must succeed before service installation.
# The backup is removed just after the port lookup below.

# Symlink the venv's own console_scripts (pyproject's [project.scripts]) so the
# commands on PATH always match what was installed, with dependencies resolved,
# instead of a wrapper hoping the system python3 has cryptography. All four
# launcher names point at the same entry point; only Tokenwell and tw are advertised.
for name in tokenwell tw cu claude-unlimited; do
  ln -sf "$INSTALL_ROOT/venv/bin/$name" "$BIN_DIR/$name"
done

echo
echo "Installed: $BIN_DIR/tokenwell"
case ":$PATH:" in
  *":$BIN_DIR:"*) ;;
  *)
    echo
    echo "NOTE: $BIN_DIR is not on your PATH. Add this to your shell profile:"
    echo '  export PATH="$HOME/.local/bin:$PATH"'
    PATH_NOTE=1
    ;;
esac

CLI="$BIN_DIR/tokenwell"

echo
echo "Checking the install…"
echo
# doctor looks the launchers up on PATH, and on a fresh account $BIN_DIR isn't
# on it yet — the NOTE above already told the reader to add it. Put it first for
# this one command so the check judges the install rather than this shell, and
# the steps below (service, HUD, dashboard) still run.
check_install_doctor

# The dashboard is where accounts are actually added, so it is worth being one
# click away rather than a command the reader has to find. Started detached:
# this makes it usable right now, while `tokenwell install` is what
# makes it come back on login.
# Resolve the port using the package just installed, including a legacy service
# definition when older installs never saved the port in Settings. A
# bare "${TOKENWELL_PORT:-4317}" here silently moved a saved port back
# to 4317 on every re-run, since an explicit --port outranks the setting.
resolve_install_port || exit 1
URL="http://127.0.0.1:${PORT}/"

# Registered as a login service by default. The alternative is a detached
# process that dies with the terminal or the next reboot, leaving a tool whose
# whole job is to be there when Claude Code needs it silently absent. It can be
# turned off in Settings, which is also where its state is visible.
echo
echo "Setting it to run in the background…"
# `install` stops whatever already holds the port and then verifies the daemon
# answering is the version just installed, so its exit status is meaningful —
# don't discard it. Upgrading over a running daemon used to report success
# while the OLD version kept serving, because nobody checked.
if INSTALL_OUTPUT="$("$CLI" install --port "$PORT" 2>&1)"; then
  echo "Background service: installed (starts on login)"
  LEGACY_SERVICE_STOPPED=0
else
  echo "$INSTALL_OUTPUT" >&2
  echo "Background service: could not be installed." >&2
  exit 1
fi

# Save the chosen port, whatever its source, only after the new service is
# installed. This narrow raw-JSON update preserves fields unknown to Tokenwell's pool model.
if ! "$INSTALL_ROOT/venv/bin/python" -c "from tokenwell.config import persist_install_port; persist_install_port($PORT)"; then
  echo "Warning: background service is running on port $PORT, but that port could not be saved. Use Settings, Port, Apply in the dashboard to repair it, or set settings.port in the data directory's config.json." >&2
fi

# macOS gets the HUD — the floating dock of accounts — without asking for it.
# Non-fatal on purpose: a failed download is a missing ornament, not a failed
# install, and `tw hud install` retries it whenever the user wants.
if [ "$(uname -s)" = "Darwin" ]; then
  echo
  echo "Installing HUD - Heads-Up Display…"
  "$CLI" hud install || echo "The HUD could not be installed right now — try later with: tw hud install"
fi

for _ in 1 2 3 4 5 6 7 8 9 10 11 12; do
  curl -fsS --max-time 1 "${URL}health" >/dev/null 2>&1 && break
  sleep 0.5
done

echo
if curl -fsS --max-time 2 "${URL}health" >/dev/null 2>&1; then
  echo "Dashboard: $URL"
  case "$(uname -s)" in
    Darwin) open "$URL" >/dev/null 2>&1 || true ;;
    Linux)  command -v xdg-open >/dev/null 2>&1 && (xdg-open "$URL" >/dev/null 2>&1 || true) ;;
  esac
else
  echo "The daemon did not come up. Start it yourself with:"
  echo "  tw start"
fi

echo
echo "Next steps:"
echo "  Add an API key from the dashboard, or add a subscription:"
echo "    tw add-account         # a Claude subscription"
echo "    tw add-codex-account   # a ChatGPT/Codex subscription"
echo "  tw uninstall             # stop it starting on login"
echo
echo "To remove everything later:"
echo "  tw purge"
if [ -n "$PATH_NOTE" ]; then
  echo
  echo "Before using the commands above, add $BIN_DIR to your PATH:"
  echo '  export PATH="$HOME/.local/bin:$PATH"'
fi
}

if [ -z "${BASH_SOURCE[0]:-}" ] || [ "${BASH_SOURCE[0]}" = "$0" ]; then
  main ${1+"$@"}
  if [ "$DOCTOR_FAILED" -eq 1 ]; then
    echo "Install and background service completed, but the check found something to fix. Run:" >&2
    echo "  tw doctor" >&2
    exit 1
  fi
fi
