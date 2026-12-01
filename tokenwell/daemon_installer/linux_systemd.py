"""Linux implementation of the daemon-installer interface, via a
`systemd --user` unit — the direct Linux analogue of macos_launchd.py's
LaunchAgent. See docs/adr/0002-pluggable-secret-store-and-daemon-installer.md
— this is the ONLY file that should ever shell out to `systemctl --user` /
`loginctl` or know the unit file's shape. Callers use
tokenwell.daemon_installer, never this module directly.

UNVERIFIED against real hardware, but written to close the gaps a portability
review found: systemd may be absent (WSL2 default, containers), the daemon
must survive logout (lingering), a re-install must actually pick up a new port,
and a crash-loop must not permanently disable the unit.
"""

from __future__ import annotations

import shlex
import shutil
import subprocess
import logging
import os
from pathlib import Path

from ..config import APP_DIR

UNIT_NAME = "tokenwell.service"
LEGACY_UNIT_NAME = "claude-unlimited.service"
UNIT_DIR = Path.home() / ".config" / "systemd" / "user"
UNIT_PATH = UNIT_DIR / UNIT_NAME
LEGACY_UNIT_PATH = UNIT_DIR / LEGACY_UNIT_NAME
LOG_DIR = APP_DIR / "logs"
_LOGGER = logging.getLogger(__name__)


class DaemonInstallerError(RuntimeError):
    pass


def _legacy_data_was_migrated() -> bool:
    home = Path.home()
    legacy = home / ".claude-unlimited"
    new = home / ".tokenwell"
    if not (new / "tokenwell.db").is_file():
        return False
    if legacy.is_symlink():
        try:
            if legacy.resolve() == new.resolve():
                return True
        except OSError:
            pass
    return not (legacy / "claude_unlimited.db").is_file()


def _leave_legacy_stopped() -> None:
    print(
        "Legacy data has been migrated; the legacy service was left stopped. "
        "Start Tokenwell with `tokenwell start`.",
        flush=True,
    )


def _run_systemctl(*args: str):
    # FileNotFoundError (systemd not installed) is turned into our own error
    # rather than escaping as a raw OSError — every other subprocess site in
    # the codebase does this, and without it `install`/`status`/`doctor` all
    # traceback on a systemd-less box (WSL2 without systemd, minimal containers).
    try:
        return subprocess.run(["systemctl", "--user", *args], capture_output=True, text=True)
    except FileNotFoundError:
        raise DaemonInstallerError(
            "`systemctl` was not found — this Linux environment does not appear to run "
            "systemd (e.g. WSL2 without `systemd=true`, or a minimal container). Run the "
            "daemon in the foreground with `tokenwell start` instead, or enable "
            "systemd for your user session."
        ) from None


def _systemd_version() -> int:
    """Major version of the running systemd, or 0 if it can't be determined.

    `StandardOutput=append:` only exists in systemd >= 240; on older releases
    it is ignored and logs silently go to the journal instead — so the log
    files the CLI points people at would never appear. We check and fall back."""
    try:
        out = subprocess.run(["systemctl", "--version"], capture_output=True, text=True)
    except (OSError, subprocess.SubprocessError):
        return 0
    # First line: "systemd 249 (249.11-0ubuntu3)"
    for token in (out.stdout or "").split():
        if token.isdigit():
            return int(token)
    return 0


def _unit_contents(port: int) -> str:
    import sys

    python = shlex.quote(sys.executable)   # $HOME may contain spaces → quote
    exec_start = f"{python} -m tokenwell start --port {port}"

    # Logs: append: needs systemd >= 240; otherwise omit and let it journal.
    log_lines = ""
    if _systemd_version() >= 240:
        out_log = shlex.quote(str(LOG_DIR / "daemon.out.log"))
        err_log = shlex.quote(str(LOG_DIR / "daemon.err.log"))
        log_lines = f"StandardOutput=append:{out_log}\nStandardError=append:{err_log}\n"

    return (
        "[Unit]\n"
        "Description=Tokenwell daemon\n"
        "After=default.target\n"
        # A daemon that fails fast (e.g. the port is briefly held during an
        # upgrade) must not burn the default 5-starts-in-10s budget and then be
        # left `failed` forever needing a manual reset-failed. 0 disables the
        # rate limiter, matching the macOS LaunchAgent's retry-indefinitely
        # KeepAlive behaviour.
        "StartLimitIntervalSec=0\n"
        "\n"
        "[Service]\n"
        # Without this, stdout is block-buffered and the journal lags a whole
        # run — the log is only useful if it is written as it happens.
        "Environment=PYTHONUNBUFFERED=1\n"
        "PassEnvironment=DISPLAY WAYLAND_DISPLAY\n"
        f"ExecStart={exec_start}\n"
        "Restart=on-failure\n"
        "RestartSec=2\n"
        f"{log_lines}"
        "\n"
        "[Install]\n"
        "WantedBy=default.target\n"
    )


def rewrite_service_paths_after_migration() -> None:
    """Move service log paths off the legacy data directory after migration.

    The installer deliberately resolves the legacy directory while migration is
    disabled.  The first daemon start may therefore find an installed unit
    whose log paths still name that directory.  Rewrite only those paths and
    reload systemd; the running service is not restarted here.
    """
    old_root = str(Path.home() / ".claude-unlimited")
    new_root = str(Path.home() / ".tokenwell")
    try:
        if not UNIT_PATH.is_file():
            return
        contents = UNIT_PATH.read_text(encoding="utf-8")
        if old_root not in contents:
            return
        UNIT_PATH.write_text(contents.replace(old_root, new_root), encoding="utf-8")
        result = _run_systemctl("daemon-reload")
        if result.returncode != 0:
            _LOGGER.warning("Tokenwell could not reload systemd after updating migrated log paths: %s",
                            (result.stderr or result.stdout).strip())
    except Exception:
        _LOGGER.exception("Tokenwell could not update systemd log paths after migration")


def _enable_linger() -> None:
    """Keep the daemon alive after logout. Best-effort and non-fatal.

    A `systemd --user` service is killed when the user's last session ends
    unless lingering is enabled — which would silently break "always there for
    Claude Code" on Linux. With standard polkit a user may linger their OWN
    account without root; on a hardened system it is denied, in which case we
    tell them the one command to run and carry on rather than failing install."""
    user = None
    try:
        import getpass

        user = getpass.getuser()
        result = subprocess.run(["loginctl", "enable-linger", user],
                                capture_output=True, text=True)
        if result.returncode == 0:
            return
    except (OSError, subprocess.SubprocessError):
        pass
    print(
        "  Note: could not enable lingering automatically, so the daemon will stop when "
        "you log out. To keep it running across logouts, run:\n"
        f"      loginctl enable-linger {user or '$USER'}",
        flush=True,
    )


def install(port: int) -> None:
    """Writes the unit, enables it, starts it, and enables lingering. Safe to
    call again to change the port — it restarts, so the new port takes effect."""
    # Fail before writing the unit file if systemd is unusable, so a failed
    # install never leaves an orphan unit that makes every later status/doctor
    # call crash.
    probe = _run_systemctl("is-system-running")  # raises DaemonInstallerError if no systemctl
    del probe  # return code is irrelevant; we only needed it not to raise
    import_display_environment()

    old_present = LEGACY_UNIT_PATH.exists()
    old_enabled = False
    old_running = False
    if old_present:
        old_enabled = _run_systemctl("is-enabled", LEGACY_UNIT_NAME).returncode == 0
        old_running = _run_systemctl("is-active", LEGACY_UNIT_NAME).returncode == 0
        if old_running:
            stopped = _run_systemctl("stop", LEGACY_UNIT_NAME)
            if stopped.returncode != 0:
                raise DaemonInstallerError(
                    f"systemctl --user stop failed: {(stopped.stderr or stopped.stdout).strip()}")
    new_present = UNIT_PATH.exists()
    new_contents = UNIT_PATH.read_bytes() if new_present else None
    new_enabled = False
    new_running = False
    if new_present:
        new_enabled = _run_systemctl("is-enabled", UNIT_NAME).returncode == 0
        new_running = _run_systemctl("is-active", UNIT_NAME).returncode == 0
    old_dropin = UNIT_DIR / f"{LEGACY_UNIT_NAME}.d"
    new_dropin = UNIT_DIR / f"{UNIT_NAME}.d"
    copied_dropins: list[Path] = []
    enabled_new_this_run = False
    UNIT_DIR.mkdir(parents=True, exist_ok=True)
    LOG_DIR.mkdir(parents=True, exist_ok=True)

    try:
        if old_dropin.is_dir():
            new_dropin.mkdir(parents=True, exist_ok=True)
            for item in old_dropin.iterdir():
                target = new_dropin / item.name
                if not target.exists() and item.is_file():
                    shutil.copy2(item, target)
                    copied_dropins.append(target)
        UNIT_PATH.write_text(_unit_contents(port), encoding="utf-8")
        reload_result = _run_systemctl("daemon-reload")
        if reload_result.returncode != 0:
            raise DaemonInstallerError(
                f"systemctl --user daemon-reload failed: {(reload_result.stderr or reload_result.stdout).strip()}")

        enabled_new_this_run = not new_enabled
        enable_result = _run_systemctl("enable", UNIT_NAME)
        if enable_result.returncode != 0:
            raise DaemonInstallerError(
                f"systemctl --user enable failed: {(enable_result.stderr or enable_result.stdout).strip()}")

        # restart, not `enable --now`: start is a no-op on an already-running
        # unit, so a re-install to change the port would leave the old process
        # serving the old port. restart picks up the new unit every time.
        restart_result = _run_systemctl("restart", UNIT_NAME)
        if restart_result.returncode != 0:
            raise DaemonInstallerError(
                f"systemctl --user restart failed: {(restart_result.stderr or restart_result.stdout).strip()}")
    except (OSError, DaemonInstallerError):
        # Remove only the new registration made by this run, restore a prior
        # Tokenwell definition when one existed, then restore the old service
        # only to the enabled/running state it had before the upgrade.
        if new_contents is None:
            UNIT_PATH.unlink(missing_ok=True)
        else:
            UNIT_PATH.write_bytes(new_contents)
        if enabled_new_this_run:
            _run_systemctl("disable", UNIT_NAME)
        for copied in reversed(copied_dropins):
            copied.unlink(missing_ok=True)
        _run_systemctl("daemon-reload")
        if new_present:
            if new_enabled:
                _run_systemctl("enable", UNIT_NAME)
            else:
                _run_systemctl("disable", UNIT_NAME)
            if new_running:
                _run_systemctl("restart", UNIT_NAME)
            else:
                _run_systemctl("stop", UNIT_NAME)
        if old_present:
            if old_enabled:
                _run_systemctl("enable", LEGACY_UNIT_NAME)
            else:
                _run_systemctl("disable", LEGACY_UNIT_NAME)
            if old_running:
                if _legacy_data_was_migrated():
                    _leave_legacy_stopped()
                else:
                    _run_systemctl("start", LEGACY_UNIT_NAME)
        raise

    _run_systemctl("disable", LEGACY_UNIT_NAME)
    LEGACY_UNIT_PATH.unlink(missing_ok=True)
    _enable_linger()


def import_display_environment() -> None:
    """Pass caller display variables into the systemd user manager, best-effort."""
    names = [name for name in ("DISPLAY", "WAYLAND_DISPLAY") if os.environ.get(name)]
    if names:
        try:
            _run_systemctl("import-environment", *names)
        except Exception:
            pass


def uninstall() -> None:
    for unit in (UNIT_NAME, LEGACY_UNIT_NAME):
        _run_systemctl("disable", "--now", unit)  # ignore failure: fine if it wasn't enabled/running
    UNIT_PATH.unlink(missing_ok=True)
    LEGACY_UNIT_PATH.unlink(missing_ok=True)
    _run_systemctl("daemon-reload")
    # Undo the machine-policy change install made — leave nothing behind.
    try:
        import getpass

        subprocess.run(["loginctl", "disable-linger", getpass.getuser()],
                       capture_output=True, text=True)
    except (OSError, subprocess.SubprocessError):
        pass


def is_installed() -> bool:
    return UNIT_PATH.exists()


def status() -> dict:
    if not is_installed():
        return {"installed": False, "running": False, "pid": None}

    try:
        result = _run_systemctl("show", "--property=MainPID,ActiveState", UNIT_NAME)
    except DaemonInstallerError:
        # systemd disappeared but the unit file is still on disk — report
        # not-running rather than crashing the caller.
        return {"installed": True, "running": False, "pid": None, "manager_reachable": False}
    if result.returncode != 0:
        diagnostic = (result.stderr or result.stdout or "").lower()
        unreachable = any(marker in diagnostic for marker in (
            "failed to connect to bus", "no medium found", "not been booted with systemd",
        ))
        result_state = {"installed": True, "running": False, "pid": None}
        if unreachable:
            result_state["manager_reachable"] = False
        return result_state

    props = {}
    for line in result.stdout.splitlines():
        if "=" in line:
            k, v = line.split("=", 1)
            props[k] = v.strip()

    pid = None
    try:
        pid_value = int(props.get("MainPID", "0"))
        pid = pid_value if pid_value > 0 else None
    except ValueError:
        pid = None
    running = props.get("ActiveState") == "active" and pid is not None
    return {"installed": True, "running": running, "pid": pid}


def start() -> None:
    # Restart-not-start: `start` is used by the public CLI to pick up changed
    # configuration even when the unit is already active.
    if not is_installed():
        raise DaemonInstallerError("Not installed — run `tokenwell install` first.")
    result = _run_systemctl("restart", UNIT_NAME)
    if result.returncode != 0:
        raise DaemonInstallerError(f"systemctl --user restart failed: {(result.stderr or result.stdout).strip()}")


def stop() -> None:
    if not is_installed():
        raise DaemonInstallerError("Not installed — nothing to stop.")
    result = _run_systemctl("stop", UNIT_NAME)
    if result.returncode != 0:
        raise DaemonInstallerError(f"systemctl --user stop failed: {(result.stderr or result.stdout).strip()}")
