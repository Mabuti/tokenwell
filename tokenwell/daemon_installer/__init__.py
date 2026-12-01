"""Daemon install/auto-start interface: install/uninstall/is_installed/status/
start/stop. The single point that knows which OS backend to use — every
other module imports THIS package, never a specific backend module. See
docs/adr/0002-pluggable-secret-store-and-daemon-installer.md. Supporting a
new OS means adding a backend module and one branch here, with no call site
changes (the same shape as tokenwell.secret_store).
"""

from __future__ import annotations

import platform

_SYSTEM = platform.system()

if _SYSTEM == "Darwin":
    from .macos_launchd import (DaemonInstallerError, install, is_installed, rewrite_service_paths_after_migration,
                                start, status, stop, uninstall)
    def import_display_environment() -> None:
        return None
elif _SYSTEM == "Linux":
    # UNVERIFIED — see linux_systemd.py's module docstring.
    from .linux_systemd import (DaemonInstallerError, install, is_installed, rewrite_service_paths_after_migration,
                                start, status, stop, uninstall, import_display_environment)
elif _SYSTEM == "Windows":
    # UNVERIFIED — see windows_taskscheduler.py's module docstring.
    from .windows_taskscheduler import (DaemonInstallerError, install, is_installed,
                                        rewrite_service_paths_after_migration, start, status, stop, uninstall)
    def import_display_environment() -> None:
        return None
else:
    class DaemonInstallerError(RuntimeError):
        pass

    def _unsupported(*_args, **_kwargs):
        raise DaemonInstallerError(
            f"No daemon-installer backend for {_SYSTEM!r}. Tokenwell supports "
            "macOS, Linux, and Windows — see docs/adr/0002-pluggable-secret-store-and-daemon-installer.md "
            "for how to add one. Run `tokenwell start` to run the daemon in the "
            "foreground for now."
        )

    install = uninstall = start = stop = _unsupported
    rewrite_service_paths_after_migration = _unsupported
    import_display_environment = lambda: None

    def is_installed() -> bool:
        return False

    def status() -> dict:
        return {"installed": False, "running": False, "pid": None}

__all__ = ["install", "uninstall", "is_installed", "status", "start", "stop", "DaemonInstallerError"]
