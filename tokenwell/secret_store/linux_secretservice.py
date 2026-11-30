"""Linux implementation of the secret-store interface, via the Secret
Service D-Bus API — through the `secret-tool` CLI (part of libsecret,
usually packaged as `libsecret-tools` / `libsecret`), the same "shell out to
a system CLI" shape macos_keychain.py uses for `security`. See
docs/adr/0002-pluggable-secret-store-and-daemon-installer.md — this is the
ONLY file that should ever shell out to `secret-tool` or know its shape.
Callers use tokenwell.secret_store, never this module directly.

UNVERIFIED: written to `secret-tool`'s documented command shape but not yet
exercised against a live Secret Service provider (GNOME Keyring, KWallet's
secret-service compat, etc.). See CONTRIBUTING.md's "third-OS smoke test"
guidance for what closes that gap.

Unlike macOS, where the Keychain is always present, a Secret Service provider
is not guaranteed to be running: a headless install with no desktop session
may have neither a D-Bus session bus nor a provider. Every function here
fails loudly with an actionable message in that case rather than falling back
to writing a credential to disk in plain text.
"""

from __future__ import annotations

import shutil
import subprocess
import logging
import re
import os
from .errors import CredentialNotFoundError, SecretStoreError

SERVICE = "tokenwell.oauth"
LEGACY_SERVICE = "claude-unlimited.oauth"
_SECRET_TOOL_TIMEOUT = 5
_SECRET_TOOL_WRITE_TIMEOUT = 120
_LOGGER = logging.getLogger(__name__)


def _require_secret_tool() -> None:
    if shutil.which("secret-tool") is None:
        raise SecretStoreError(
            "`secret-tool` was not found on PATH. Tokenwell stores credentials "
            "via the Secret Service API (libsecret) on Linux — install it with, e.g., "
            "`sudo apt install libsecret-tools` (Debian/Ubuntu) or `sudo dnf install "
            "libsecret` (Fedora), and make sure a provider (GNOME Keyring, KWallet, or "
            "similar) is running in your session."
        )


def set_token(profile_id: str, token: str) -> None:
    _require_secret_tool()
    result = _run_secret_tool(
        ["secret-tool", "store", "--label", f"Tokenwell: {profile_id}",
         "service", SERVICE, "account", profile_id],
        input=token, capture_output=True, text=True, timeout=_SECRET_TOOL_WRITE_TIMEOUT,
    )
    if result.returncode != 0:
        raise SecretStoreError(
            f"secret-tool store failed for profile {profile_id!r}: {(result.stderr or result.stdout).strip()}"
        )


def get_token(profile_id: str) -> str:
    _require_secret_tool()
    result = _lookup(SERVICE, profile_id)
    if result.returncode == 0 and result.stdout:
        return result.stdout.strip()
    if _has_unexpected_stderr(result.stderr) or result.returncode != 1:
        raise SecretStoreError((result.stderr or result.stdout or
                                f"secret-tool lookup exited {result.returncode}").strip())
    old = _lookup(LEGACY_SERVICE, profile_id)
    if _has_unexpected_stderr(old.stderr) or old.returncode not in (0, 1):
        raise SecretStoreError((old.stderr or old.stdout or
                                f"secret-tool lookup exited {old.returncode}").strip())
    if old.returncode != 0 or not old.stdout:
        raise CredentialNotFoundError(f"No stored credential found for profile {profile_id!r}.")
    token = old.stdout.strip()
    try:
        set_token(profile_id, token)
    except Exception as exc:
        _LOGGER.warning("Tokenwell could not complete legacy secret migration for profile %s: %s",
                        profile_id, exc)
        return token
    try:
        if get_token_new(profile_id) != token:
            raise SecretStoreError("read-back mismatch")
    except Exception as exc:
        _clear_new_after_failed_migration(profile_id)
        _LOGGER.warning("Tokenwell could not complete legacy secret migration for profile %s: %s",
                        profile_id, exc)
        return token
    _run_secret_tool(["secret-tool", "clear", "service", LEGACY_SERVICE, "account", profile_id],
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return token


def get_token_new(profile_id: str) -> str:
    """Read only the new entry; used to verify a legacy rewrite."""
    result = _lookup(SERVICE, profile_id)
    if result.returncode != 0 or not result.stdout:
        raise SecretStoreError("new secret entry missing after migration")
    # secret-tool lookup prints the secret with no trailing newline; strip
    # defensively, matching macos_keychain.get_token.
    return result.stdout.strip()


def _lookup(service: str, profile_id: str):
    timeout = 30 if (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")) else 5
    return _run_secret_tool(["secret-tool", "lookup", "service", service, "account", profile_id],
                            capture_output=True, text=True, timeout=timeout)


def _run_secret_tool(command, **kwargs):
    try:
        timeout = kwargs.pop("timeout", _SECRET_TOOL_TIMEOUT)
        return subprocess.run(command, timeout=timeout, **kwargs)
    except subprocess.TimeoutExpired as exc:
        raise SecretStoreError("credential store did not answer — keyring locked?") from exc


def _is_store_error(stderr: str) -> bool:
    text = (stderr or "").lower()
    return any(marker in text for marker in (
        "cannot autolaunch dbus", "failed to connect", "error connecting", "no such file or directory",
        "could not connect", "no secret service", "timed out", "timeout", "org.freedesktop.dbus.error.",
        "org.freedesktop.secret", "secret-tool: command not found",
    ))


def _has_unexpected_stderr(stderr: str) -> bool:
    return any(line.strip() and not re.match(r"^\(.*\): .*-WARNING \*\*", line.strip())
               for line in (stderr or "").splitlines())


def store_status() -> tuple[bool, str]:
    kind, reason = store_status_detail()
    return kind == "available", reason


def store_status_detail() -> tuple[str, str]:
    gdbus = shutil.which("gdbus")
    if gdbus is not None:
        try:
            result = subprocess.run(
                [gdbus, "call", "--session", "--dest", "org.freedesktop.secrets",
                 "--object-path", "/org/freedesktop/secrets/aliases/default",
                 "--method", "org.freedesktop.DBus.Properties.Get",
                 "org.freedesktop.Secret.Collection", "Locked"],
                capture_output=True, text=True, timeout=3)
        except subprocess.TimeoutExpired:
            return "unreachable", "Secret Service did not answer within 3 s"
        except OSError:
            return "unreachable", "Secret Service not reachable (no session bus?)"
        if result.returncode != 0:
            error = (result.stderr or "Secret Service not reachable").strip()
            if _missing_default_alias(error):
                return _secret_tool_probe()
            if _bus_unavailable(error):
                return "unreachable", error
            return _secret_tool_probe()
        if "true" in result.stdout.lower():
            return "locked", "login keyring is locked"
        if "false" in result.stdout.lower():
            return "available", "available"
        return _secret_tool_probe()
    return _secret_tool_probe()


def _secret_tool_probe() -> tuple[str, str]:
    if shutil.which("secret-tool") is None:
        return "unreachable", "secret-tool not installed"
    try:
        result = subprocess.run(["secret-tool", "lookup", "service", "tokenwell.availability-probe",
                                 "account", "probe"], capture_output=True, text=True, timeout=3)
    except subprocess.TimeoutExpired:
        return "unreachable", "credential store did not answer within 3 s"
    except OSError:
        return "unreachable", "Secret Service not reachable (no session bus?)"
    if _has_unexpected_stderr(result.stderr) or _is_store_error(result.stderr):
        return "unreachable", (result.stderr or "Secret Service not reachable (no session bus?)").strip()
    # An absent probe item and non-connectivity provider responses both prove
    # that the D-Bus call reached a store; neither establishes an outage.
    return "available", "available"


def _missing_default_alias(error: str) -> bool:
    lowered = error.lower()
    return any(marker in lowered for marker in (
        "unknownobject", "unknownmethod", "unknown object", "unknown method",
        "no such object", "does not exist",
    ))


def _bus_unavailable(error: str) -> bool:
    lowered = error.lower()
    return any(marker in lowered for marker in (
        "cannot autolaunch dbus", "cannot autolaunch d-bus", "failed to connect", "error connecting",
        "no such file or directory", "no secret service", "timed out", "timeout",
    ))


def _clear_new_after_failed_migration(profile_id: str) -> None:
    command = ["secret-tool", "clear", "service", SERVICE, "account", profile_id]
    for _attempt in range(2):
        try:
            result = _run_secret_tool(command, capture_output=True, text=True)
            remaining = _lookup(SERVICE, profile_id)
            if (result.returncode == 0 and
                    (remaining.returncode != 0 or not remaining.stdout)):
                return
        except Exception:
            pass
    _LOGGER.error("Tokenwell could not remove failed migrated secret for profile %s", profile_id)


def delete_token(profile_id: str) -> None:
    if shutil.which("secret-tool") is None:
        return  # nothing to delete if the tool (and so the store) isn't even present
    for service in (SERVICE, LEGACY_SERVICE):
        _run_secret_tool(["secret-tool", "clear", "service", service, "account", profile_id],
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def has_token(profile_id: str) -> bool:
    try:
        return bool(get_token(profile_id))
    except Exception:
        return False
