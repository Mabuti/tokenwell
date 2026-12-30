from __future__ import annotations

import json
import plistlib
import re
import os
import shlex
import sqlite3
import sys
import threading
import logging
from dataclasses import asdict, dataclass, field, replace
from pathlib import Path
from typing import List, Optional
from .rotation_pools import TOOLS, TOOL_KINDS, ALLOWED_PROFILE_KINDS, HOME_POOL_BY_PROFILE_KIND

_LOGGER = logging.getLogger(__name__)
_APP_DIR_NAME = ".tokenwell"
_LEGACY_APP_DIR_NAME = ".claude-unlimited"
_DB_NAME = "tokenwell.db"
_LEGACY_DB_NAME = "claude_unlimited.db"
_MIGRATION_LOCK_NAME = ".tokenwell.migrate.lock"
MIGRATED_LEGACY_APP_DIR = False


def _home_paths() -> tuple[Path, Path]:
    home = Path.home()
    return home / _APP_DIR_NAME, home / _LEGACY_APP_DIR_NAME


def _pid_is_alive(pid: int) -> bool:
    if pid <= 0:
        return False
    try:
        os.kill(pid, 0)
    except (OSError, ProcessLookupError):
        return False
    return True


def _legacy_daemon_is_running(legacy: Path) -> bool:
    try:
        pid = int((legacy / "daemon.pid").read_text(encoding="utf-8").strip())
    except (OSError, ValueError):
        return False
    return pid != os.getpid() and _pid_is_alive(pid)


def _lock_is_available(lock_path: Path):
    lock_path.touch(exist_ok=True)
    handle = lock_path.open("r+")
    if os.name == "nt":
        try:
            import msvcrt
            handle.seek(0)
            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        except (OSError, ImportError):
            handle.close()
            return None
    else:
        try:
            import fcntl
            fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except (OSError, ImportError):
            handle.close()
            return None
    return handle


def _checkpoint_legacy_db(legacy: Path) -> bool:
    db = legacy / _LEGACY_DB_NAME
    if not db.exists():
        return True
    conn = None
    try:
        conn = sqlite3.connect(str(db), timeout=0.15)
        conn.execute("PRAGMA busy_timeout=150")
        conn.execute("BEGIN EXCLUSIVE")
        conn.commit()
        checkpoint = conn.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()
        if checkpoint is None or not checkpoint or checkpoint[0] != 0:
            _LOGGER.warning("Tokenwell migration skipped: legacy database WAL checkpoint is busy")
            return False
        wal = Path(f"{db}-wal")
        if wal.exists() and wal.stat().st_size != 0:
            _LOGGER.warning("Tokenwell migration skipped: legacy database WAL was not truncated")
            return False
        return True
    except sqlite3.Error as exc:
        _LOGGER.warning("Tokenwell migration skipped: legacy database is in use (%s)", exc)
        if conn is not None:
            try:
                conn.rollback()
            except sqlite3.Error:
                pass
        return False
    finally:
        if conn is not None:
            conn.close()


def _before_legacy_db_rename(directory: Path) -> None:
    """Hook for the final migration race check.

    The production implementation is deliberately empty. Tests use this seam
    to model a legacy writer appending a WAL frame after the checkpoint and
    before the directory's database files are renamed.
    """


def _legacy_db_rename_is_safe(directory: Path) -> bool:
    if _legacy_daemon_is_running(directory):
        _LOGGER.warning("Tokenwell migration skipped: legacy daemon became active during migration")
        return False
    wal = directory / f"{_LEGACY_DB_NAME}-wal"
    if wal.exists() and wal.stat().st_size != 0:
        _LOGGER.warning("Tokenwell migration skipped: legacy database WAL grew during migration")
        return False
    return True


def migrate_legacy_app_dir() -> Path:
    """Resolve the data directory and perform the POSIX one-time migration."""
    new, legacy = _home_paths()
    if legacy.is_symlink():
        return new if new.exists() else legacy
    if new.exists():
        if (new.is_dir() and not new.is_symlink() and legacy.is_dir() and not legacy.is_symlink()
                and not _has_migration_data(new) and _has_migration_data(legacy)):
            if os.environ.get("TOKENWELL_NO_MIGRATE") == "1":
                _LOGGER.info("Tokenwell migration disabled; using legacy data path %s", legacy)
                return legacy
            try:
                new.rmdir()
            except OSError:
                return legacy
        if new.exists():
            if legacy.is_dir():
                _LOGGER.warning("Both Tokenwell data paths exist: %s and %s; using %s", new, legacy, new)
            return new
    if not legacy.is_dir():
        return new
    if os.environ.get("TOKENWELL_NO_MIGRATE") == "1":
        _LOGGER.info("Tokenwell migration disabled; using legacy data path %s", legacy)
        return legacy
    if os.name == "nt":
        return legacy
    lock = _lock_is_available(Path.home() / _MIGRATION_LOCK_NAME)
    if lock is None:
        _LOGGER.warning("Tokenwell migration skipped because another process holds the migration lock")
        return legacy
    try:
        if _legacy_daemon_is_running(legacy):
            _LOGGER.warning("Tokenwell migration skipped because a daemon holds %s", legacy)
            return legacy
        if not _checkpoint_legacy_db(legacy):
            return legacy
        moved: list[tuple[Path, Path]] = []
        try:
            os.rename(legacy, new)
            _before_legacy_db_rename(new)
            if not _legacy_db_rename_is_safe(new):
                raise OSError("legacy database changed after checkpoint")
            sources = [
                new / f"{_LEGACY_DB_NAME}{suffix}"
                for suffix in ("-wal", "-shm", "")
            ]
            for source in sources:
                if not source.exists():
                    continue
                target = new / source.name.replace(_LEGACY_DB_NAME, _DB_NAME, 1)
                if target.exists():
                    raise OSError(f"destination already exists: {target}")
                os.rename(source, target)
                moved.append((source, target))
            try:
                legacy.symlink_to(new, target_is_directory=True)
            except OSError:
                _LOGGER.warning("Tokenwell migration moved data to %s but could not create legacy symlink", new)
            global MIGRATED_LEGACY_APP_DIR
            MIGRATED_LEGACY_APP_DIR = True
            _LOGGER.info("Migrated legacy Tokenwell data from %s to %s", legacy, new)
            return new
        except OSError as exc:
            _LOGGER.warning("Tokenwell migration failed: %s", exc)
            for source, target in reversed(moved):
                try:
                    if target.exists() and not source.exists():
                        os.rename(target, source)
                except OSError as rollback_exc:
                    _LOGGER.error("Tokenwell migration rollback failed for %s: %s", target, rollback_exc)
            try:
                if new.exists() and not legacy.exists():
                    os.rename(new, legacy)
            except OSError as rollback_exc:
                _LOGGER.error("Tokenwell migration rollback failed for %s: %s", new, rollback_exc)
            return new if new.exists() else legacy
    finally:
        try:
            if os.name == "nt":
                import msvcrt
                lock.seek(0)
                msvcrt.locking(lock.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                import fcntl
                fcntl.flock(lock.fileno(), fcntl.LOCK_UN)
        except (OSError, ImportError):
            pass
        lock.close()


def _has_migration_data(directory: Path) -> bool:
    return any(
        (directory / name).is_file()
        for name in ("config.json", _DB_NAME, _LEGACY_DB_NAME)
    )


def env_value(name: str, default=None):
    """Read TOKENWELL_* first, with a legacy CLAUDE_UNLIMITED_* fallback."""
    if name in os.environ:
        return os.environ[name]
    if name.startswith("TOKENWELL_"):
        return os.environ.get("CLAUDE_UNLIMITED_" + name[len("TOKENWELL_"):], default)
    return os.environ.get(name, default)


def database_path(app_dir: Optional[Path] = None) -> Path:
    """Use the renamed DB, or an unrenamed DB left in a legacy directory."""
    directory = APP_DIR if app_dir is None else Path(app_dir)
    current = directory / _DB_NAME
    legacy = directory / _LEGACY_DB_NAME
    return current if current.exists() or not legacy.exists() else legacy


APP_DIR = migrate_legacy_app_dir()
CONFIG_FILE = APP_DIR / "config.json"

# The isolated per-account login directories. Defined here, once, because two
# modules need to agree on them: cli.py CREATES them during `add-account` /
# `add-codex-account`, and profiles.py REFUSES any Profile naming a directory
# outside them — delete_profile() removes codex_home recursively, so an
# unconstrained value is a request to delete a directory of someone's
# choosing. Two independent derivations of the same path would let those two
# disagree, which is exactly how the check would end up validating nothing.
_CLAUDE_ACCOUNTS_LEAF = "claude-accounts"
_CODEX_ACCOUNTS_LEAF = "codex-accounts"
CLAUDE_ACCOUNTS_DIR = APP_DIR / _CLAUDE_ACCOUNTS_LEAF
CODEX_ACCOUNTS_DIR = APP_DIR / _CODEX_ACCOUNTS_LEAF


def accounts_roots() -> tuple:
    """(claude, codex) resolved against APP_DIR **at call time**.

    The constants above are bound at import, which is what cli.py wants. The
    validator wants the live value instead, so that redirecting APP_DIR — as
    every test does — redirects what it will accept too. Otherwise the check
    would validate against the real home directory during a test run, which
    is both wrong and the sort of thing that quietly starts touching real
    files."""
    return (APP_DIR / _CLAUDE_ACCOUNTS_LEAF, APP_DIR / _CODEX_ACCOUNTS_LEAF)

# Guards the whole load_pool() -> mutate -> save_pool() cycle at the call
# sites (profiles.py), not just the I/O inside this module. The daemon runs
# one thread per connection, so without it two concurrent writes to
# /api/profiles/* can both load the same old state and drop one change, and
# their save_pool() calls can collide on the shared ".json.tmp" path and
# raise FileNotFoundError out of tmp.replace().
# RLock is required because settings writers hold it while load_pool() reacquires it for migrations.
CONFIG_LOCK = threading.RLock()

DEFAULT_SWITCH_THRESHOLD = 98.0

# The one definition of what counts as a usable listen port, for every path
# that resolves one: the --port flag, TOKENWELL_PORT, settings.port and
# POST /api/settings/port (daemon.py imports these rather than repeating the
# numbers, so the CLI and the Dashboard can never disagree about what they
# accept). The floor is 1024, not 1: this daemon does not run privileged, so
# anything below that cannot be bound and telling the user "between 1024 and
# 65535" up front beats an EACCES from deep inside the bind.
MIN_PORT = 1024
MAX_PORT = 65535


def port_in_range(port: int) -> bool:
    """True when `port` is one this daemon could actually bind."""
    return MIN_PORT <= port <= MAX_PORT


def _default_port() -> int:
    """daemon.py owns DEFAULT_PORT (4317) and already imports this module at
    its own top level, so importing daemon back at config.py's top level
    would be circular — daemon.py's `from .config import ...` would run
    against a config module that hasn't finished defining itself yet.
    Deferred to call time, this only runs once daemon.py exists to import
    from, whichever module happened to be imported first."""
    from .daemon import DEFAULT_PORT

    return DEFAULT_PORT


@dataclass(frozen=True)
class LauncherKind:
    """One entry in LAUNCHER_KINDS: everything the config layer and the
    dashboard need to know about a downstream CLI without hardcoding its
    name anywhere else."""

    kind: str
    label_key: str  # locales/*.json key for the dashboard's row label
    default_command: str  # what launch_argv() falls back to when unconfigured
    used_by: str  # the tokenwell command that shells out to it


# LAUNCHER_KINDS is derived from rotation_pools.TOOLS. Add new tools there,
# plus one locale key — never hardcode a new tool at a call site.
LAUNCHER_KINDS = tuple(LauncherKind(kind=tool.kind, label_key=tool.label_key,
                                    default_command=tool.default_command, used_by=tool.used_by)
                       for tool in TOOLS)
ROTATION_POOL_ALLOWED_KINDS = ALLOWED_PROFILE_KINDS
ROTATION_STRATEGIES = ("fill_first", "rotate")

_LAUNCHER_KINDS_BY_NAME = {lk.kind: lk for lk in LAUNCHER_KINDS}


def _split_command(text: str) -> list:
    """Splits a stored launcher command string into argv the way the
    running platform actually quotes paths (plan §3.2).

    POSIX: shlex.split(text, posix=True) — normal shell quoting.
    Windows: shlex.split(text, posix=True) mangles a bare backslash in
    something like `C:\\Users\\x\\claude.cmd`, eating it instead of keeping
    it literal, so Windows uses posix=False and then strips one matched
    pair of surrounding quotes from each token by hand, since posix=False
    leaves them in place. Unbalanced quotes raise ValueError from shlex
    itself in both modes — validated_settings_changes lets that propagate
    so an unparseable command never reaches disk."""
    if os.name == "nt":
        return [_strip_matched_quotes(tok) for tok in shlex.split(text, posix=False)]
    return shlex.split(text, posix=True)


def _strip_matched_quotes(token: str) -> str:
    if len(token) >= 2 and token[0] == token[-1] and token[0] in ("'", '"'):
        return token[1:-1]
    return token


def launch_argv(kind: str) -> list:
    """The argv to launch `kind` with: the user's configured command, split
    once, or the registry default when nothing (or only whitespace) is
    configured. argv[0] is the executable; the rest are extra args the
    caller decides whether to honor (see cli.code())."""
    registered = _LAUNCHER_KINDS_BY_NAME.get(kind)
    default_command = registered.default_command if registered else kind
    try:
        text = (load_pool().settings.launchers.get(kind) or "").strip()
    except Exception:
        text = ""
    return _split_command(text or default_command)


def resolve_port(explicit: Optional[int]) -> int:
    """Port precedence (plan §3.4): explicit --port flag > TOKENWELL_PORT
    env > settings.port > DEFAULT_PORT. argparse's own `default=` can't tell
    "flag omitted" from "flag given but happened to equal the default", so
    every --port subparser passes `default=None` and every reader calls this
    instead of reading args.port directly.

    Every candidate is range-checked against MIN_PORT/MAX_PORT — the same
    pair POST /api/settings/port enforces — so a port can't sail through the
    CLI that the Dashboard would reject. An out-of-range explicit --port
    raises ValueError (the user typed it and deserves to be told); an
    out-of-range env var or a hand-edited out-of-range settings.port falls
    through to the next candidate, exactly as a non-numeric env var already
    did.

    Raises:
        ValueError: `explicit` is outside MIN_PORT..MAX_PORT."""
    if explicit is not None:
        if not port_in_range(explicit):
            # An explicit --port is the one input a human definitely typed on
            # purpose, so an out-of-range one is an error, not something to
            # quietly paper over: silently falling back would start the daemon
            # on a port they did not ask for and never tell them why.
            raise ValueError(
                f"--port must be between {MIN_PORT} and {MAX_PORT} (got {explicit}); "
                f"anything below {MIN_PORT} needs privileges this daemon does not run with."
            )
        return explicit
    env = env_value("TOKENWELL_PORT")
    if env:
        try:
            candidate = int(env)
        except ValueError:
            candidate = None  # not a number; fall through to settings/default rather than crash
        # Out of range is treated the same way as not-a-number. The
        # environment is not a place a user watches for error messages — it
        # gets inherited from a service unit, a shell profile, a parent
        # process — so a bad value there falls back rather than refusing to
        # start something that was working yesterday.
        if candidate is not None and port_in_range(candidate):
            return candidate
    try:
        saved = load_pool().settings.port
    except Exception:
        return _default_port()
    # settings.port normally cannot be out of range — POST /api/settings/port
    # is the only writer and it validates — but config.json is a plain file a
    # user is invited to hand-edit (run_foreground's bind-failure message says
    # so in as many words), so this is not a can't-happen. Same treatment as a
    # bad env var: fall back rather than refuse to start.
    return saved if port_in_range(saved) else _default_port()


def resolve_install_port() -> int:
    """Resolve installer port, preserving a pre-Tokenwell service's port.

    Legacy installers passed --port to the service without saving Settings.
    A saved custom port is an intentional newer choice; a saved default may
    be stale, so allow a valid legacy service port to replace it. This lookup
    is read-only; installers persist the choice after service installation.
    """
    for name in ("TOKENWELL_PORT", "CLAUDE_UNLIMITED_PORT"):
        value = env_value(name)
        if value:
            try:
                candidate = int(value)
            except ValueError:
                continue
            if port_in_range(candidate):
                return candidate

    saved = _saved_settings_port()
    valid_saved = saved if saved is not None and port_in_range(saved) else None
    if valid_saved is not None and valid_saved != _default_port():
        return valid_saved

    legacy = _legacy_service_port()
    if legacy is not None and port_in_range(legacy):
        return legacy

    if valid_saved is not None:
        return valid_saved
    return _default_port()


def persist_install_port(port: int) -> bool:
    """Persist an installer-selected port without rewriting the config pool.

    Returns False when the current setting already matches. The raw JSON is updated so legacy
    profile and settings fields survive an installer run unchanged.
    """
    if not port_in_range(port):
        raise ValueError("port is out of range")

    _refuse_to_write_the_users_real_config()
    with CONFIG_LOCK:
        try:
            raw = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
        except FileNotFoundError:
            raw = {}
        if not isinstance(raw, dict):
            raise ValueError("config.json must contain a JSON object")
        settings = raw.setdefault("settings", {})
        if not isinstance(settings, dict):
            raise ValueError("config.json settings must contain a JSON object")
        if settings.get("port") == port:
            return False
        settings["port"] = port
        ensure_app_dir()
        tmp = CONFIG_FILE.with_name(f".{CONFIG_FILE.name}.{os.getpid()}.tmp")
        try:
            tmp.write_text(json.dumps(raw, indent=2) + "\n", encoding="utf-8")
            try:
                os.chmod(tmp, 0o600)
            except OSError:
                pass
            os.replace(tmp, CONFIG_FILE)
        finally:
            try:
                tmp.unlink()
            except FileNotFoundError:
                pass
    return True


def _saved_settings_port() -> Optional[int]:
    try:
        raw = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
        settings = raw.get("settings", {})
        if "port" not in settings:
            return None
        return int(settings["port"])
    except (OSError, ValueError, TypeError, AttributeError):
        return None


def _legacy_service_port() -> Optional[int]:
    home = Path.home()
    candidates = []
    if os.name == "nt":
        launcher = home / ".claude-unlimited" / "daemon_launcher.cmd"
        if launcher.is_file():
            try:
                candidates.append(launcher.read_text(encoding="utf-8", errors="replace"))
            except OSError:
                pass
        try:
            import subprocess
            task = subprocess.run(
                ["schtasks", "/query", "/tn", "ClaudeUnlimitedDaemon", "/xml"],
                capture_output=True, text=True, timeout=5,
            )
            if task.returncode == 0:
                candidates.append(task.stdout)
        except (OSError, subprocess.SubprocessError):
            pass
    elif sys.platform == "darwin":
        plist = home / "Library" / "LaunchAgents" / "com.claude-unlimited.daemon.plist"
        try:
            args = plistlib.loads(plist.read_bytes()).get("ProgramArguments", [])
            candidates.append(" ".join(str(arg) for arg in args))
        except (OSError, ValueError, TypeError, plistlib.InvalidFileException):
            pass
    else:
        unit = home / ".config" / "systemd" / "user" / "claude-unlimited.service"
        try:
            candidates.append(unit.read_text(encoding="utf-8"))
        except OSError:
            pass

    for text in candidates:
        match = re.search(r"(?:--port\s+|--port=)(\d+)", text)
        if match:
            try:
                return int(match.group(1))
            except ValueError:
                pass
    return None


@dataclass
class Profile:
    """A single routable credential entry in the Pool.

    kind is one of:
      "oauth"  a Claude Pro/Max subscription;
      "api"    any Anthropic-compatible endpoint (base_url defaults to
               Anthropic's own API and can be pointed at a gateway);
      "codex"  a ChatGPT/Codex subscription, translated to and from
               Anthropic's Messages API shape.
    """

    id: str
    name: str
    kind: str = "oauth"  # oauth | api | codex
    base_url: Optional[str] = None  # api kind only; None/"" means api.anthropic.com
    auth_mode: str = "api_key"  # api_key | bearer; api kind only
    # Only priority and automatic are legacy migration fields; enabled and
    # switch_threshold remain live settings.
    priority: int = 1
    switch_threshold: float = DEFAULT_SWITCH_THRESHOLD
    enabled: bool = True
    automatic: bool = False
    default_model: Optional[str] = None  # api kind only, optional: the FALLBACK model, used when the endpoint refuses the one a request asked for (or the forced one)
    # api kind only, optional: send this model on EVERY request, whatever the
    # client asked for. default_model then becomes its fallback — used only
    # when the endpoint refuses the forced model. For a single-model endpoint
    # (a local model server) this is how "always this model, exactly" is said.
    force_model: Optional[str] = None
    monthly_budget_cap: Optional[float] = None  # api kind only, optional
    token_threshold: Optional[int] = None  # api kind only, optional: lifetime cumulative tokens at which Rotation stops picking this Profile. The api-kind analogue of switch_threshold, since an API key has no session-percentage window to measure against.
    tag_color: Optional[str] = None  # cosmetic only
    account_uuid: Optional[str] = None  # oauth kind only: the account identity Anthropic expects in the request body
    org_uuid: Optional[str] = None  # oauth kind only: organization.uuid from anthropic_oauth.fetch_account_profile; part of the dedup key alongside account_uuid (see profiles.find_by_account_and_org)
    organization_type: Optional[str] = None  # oauth kind only: organization.organization_type from anthropic_oauth.fetch_account_profile, e.g. "claude_max" | "claude_team"; drives anthropic_oauth.plan_from_account()
    plan: Optional[str] = None  # oauth kind only: "team" | "max" | "pro" | None (not yet detected), from anthropic_oauth.fetch_account_profile
    credential_updated_at: Optional[str] = None  # ISO timestamp bumped by profiles.update_credential(), so the live Gateway can notice a re-auth and clear a stuck AUTH_INVALID state
    claude_config_dir: Optional[str] = None  # oauth kind only: an isolated CLAUDE_CONFIG_DIR this Profile was authenticated under via `tokenwell add-account`, so it can be re-authenticated without touching another account's session. None for a Profile added by paste or "Import current login".
    codex_home: Optional[str] = None  # codex kind only: an isolated CODEX_HOME holding this Profile's auth.json, the counterpart of claude_config_dir. Every Codex invocation is scoped to it, so it never touches another Codex login on this machine.
    codex_model: Optional[str] = None  # codex kind only: overrides openai_models.py's mapping; None uses the automatic Claude-model -> Codex-model mapping.
    codex_reasoning_effort: Optional[str] = None  # codex kind only: overrides the reasoning-effort tier the mapping would pick (none|low|medium|high|xhigh|max); None uses the mapping's per-model default.
    codex_user_id: Optional[str] = None  # codex kind only: the id_token's chatgpt_user_id claim, part of the dedup key alongside account_uuid (see profiles.find_codex_profile). account_uuid alone is not unique for a codex Profile — two different ChatGPT users can share the same chatgpt_account_id (measured 2026-09-22). None on a Profile added before this field existed; profiles.find_codex_profile() resolves and backfills it locally from the Profile's own stored credential rather than trusting a later login's claim.
    # Route EVERY subagent (any Claude Code branch carrying an agent-id header)
    # to this Profile, whatever rotation would otherwise pick. The main agent is
    # untouched — that asymmetry is the feature: a Claude orchestrator driving
    # GPT subagents, say. At most one Profile may hold this (validated on save).
    # If it becomes unavailable, subagents fall back to the balanced branch
    # selector rather than failing — except inside a `tw code --profile`
    # session, where it is held as strictly as the pin itself: the main agent
    # stays on the pinned account, subagents stay here, nothing is rerouted.
    # A disabled holder counts as none: subagents then follow the pin.
    # See gateway.py's branch pinning and handle().
    forced_for_subagents: bool = False
    # "When this account's Fable weekly limit runs out, switch to another
    # profile." OFF by default. While the account's Fable bucket is spent the
    # WHOLE session leaves it — every model, not just Fable requests — and it
    # is not a rotation candidate until the bucket resets or a usage read
    # shows room again. Derived per request from the usage windows, never
    # written into the runtime state. Settings.fable_limit_all_profiles turns
    # it on for every Profile at once. Meaningless for an api-kind Profile
    # (an API key reports no Fable limit) but kept so it round-trips.
    leave_on_fable_limit: bool = False


UPDATE_MODES = ("auto_install", "auto_download", "manual")
# ECO tiers. "off" is the shipped default; see Settings.eco_tier.
ECO_TIERS = ("off", "light", "aggressive")
# Primitive speech levels; see speech.py. "off" is the shipped default.
SPEECH_LEVELS = ("off", "lite", "full", "ultra")

# How `tw code` handles Claude Code's 1M context window. See Settings.context_1m.
CONTEXT_1M_MODES = ("auto", "client_default", "prefer_200k", "force_1m")


@dataclass
class Settings:
    """Everything that isn't a Profile: update behavior and notification
    preferences. Only what a user explicitly configured; runtime state
    (daemon uptime, activity) lives elsewhere."""

    update_mode: str = "auto_download"  # auto_install | auto_download | manual
    language: str = "en"  # ISO code matching a tokenwell/locales/<code>.json file
    notifications_enabled: bool = True
    notify_update_available: bool = True
    notify_approaching_threshold: bool = True
    notify_rotated: bool = False
    notify_quota_reset: bool = False
    notify_needs_attention: bool = True
    # Legacy migration input only. When rotation_pools is absent, True maps to
    # rotation_pools.claude.strategy="rotate"; this field is not saved,
    # exposed, or accepted by settings PATCH.
    distribute_sessions_default: bool = False
    rotation_pools: Optional[dict] = None
    # Read each subscription account's usage from the providers' read-only
    # usage endpoints every 5-10 minutes while the user is active (see
    # usage_probe.py for the idle pause and backoff). On by default: it sends
    # no messages, and the Dashboard is wrong without it.
    keep_usage_fresh: bool = True
    # The editable model-parity list: an ORDERED list of rows
    # [{"claude_model", "source_effort"?, "model"?, "effort"?, "claude_effort"?}, ...].
    # Distinct model ids are what Claude Code's /model picker offers for Codex-served
    # sessions. Empty ([] or {}) means the legacy concrete curated rows (4 family heads),
    # never "advertise nothing". A legacy sparse dict {claude_id: {...}} is
    # still accepted and migrated at read time by openai_models.normalize_parity
    # — the config file keeps its old shape until the user's next save writes
    # the list, so no on-load rewrite is needed.
    model_parity: object = field(default_factory=dict)
    # {kind: "command string"} for kinds in LAUNCHER_KINDS, e.g.
    # {"claude": "claude --dangerously-skip-permissions"}. A kind missing here,
    # or mapped to "" / whitespace, falls back to that kind's default_command —
    # see launch_argv(). Free-form per PATCH /api/settings (validated by
    # _validated_launchers); NOT the port (see port below).
    launchers: dict = field(default_factory=dict)
    # The daemon's listen port. Readable via GET /api/settings but NOT
    # writable via PATCH /api/settings — changing it restarts the process, so
    # it goes through the dedicated POST /api/settings/port instead (plan
    # §3.5). validated_settings_changes rejects it explicitly rather than
    # letting the generic "unknown field" message send someone to the wrong
    # endpoint.
    port: int = field(default_factory=_default_port)

    # ECO — Efficient Context Optimization. Rewrites what a TOOL printed into a
    # shorter form before the request leaves the daemon; never the system
    # prompt, user text, tool inputs, or an is_error block.
    #
    # OFF by default and user-activated only: it changes what the model sees,
    # so it must be chosen, never inherited. "light" only ever collapses
    # provably redundant text and always leaves a count behind; "aggressive"
    # additionally discards content the model cannot infer.
    eco_tier: str = "off"  # off | light | aggressive
    # Primitive speech (speech.py): the model replies in fewer words. OFF by
    # default for the same reason as eco_tier — it changes what the model is
    # told, so it has to be chosen.
    speech_level: str = "off"  # off | lite | full | ultra
    # Let a Codex account that has topped-up prepaid credits keep serving once
    # its plan window is spent, instead of being rotated away from (issue #6).
    # OFF by default, and that default is not negotiable: a plan window is
    # already paid for, credits are real money charged per request, so a pool
    # that started spending them on its own would be a genuinely bad surprise.
    # While it is on, the Dashboard, the profile card and the HUD all say the
    # account is running on credits and show the balance.
    codex_spend_credits: bool = False
    # After a failover, go back to the first available account in the pool once it is
    # usable again (issue #4). OFF by default: staying put is deliberate —
    # moving back throws away a warm prompt cache and, with branch pinning,
    # would move live agents — so the return only ever happens on a pool that
    # has been idle long enough for that to cost nothing.
    return_to_preferred: bool = False
    # Global override for Profile.leave_on_fable_limit: while on, every Profile
    # behaves as if its own switch were on — an account whose Fable weekly
    # limit is spent hands the whole session to another account. While off,
    # each Profile's own switch decides. OFF by default: it changes which
    # account a session lands on, so it must be chosen. It never overrides an
    # explicit `--profile` pin or a standing Take over.
    fable_limit_all_profiles: bool = False
    # 1M context for `tw code` sessions. Claude Code budgets a native-1M model
    # (Sonnet 5, Opus 4.7/4.8/5/5.5, Fable 5/5.1, Mythos 5/5.1) at 200K whenever
    # ANTHROPIC_BASE_URL is not api.anthropic.com, because it cannot verify that
    # whatever sits on that URL really serves 1M. For an oauth or Anthropic-API
    # route through this daemon it does — see cli.py's ASSUME_FIRST_PARTY_ENV
    # block for the measured evidence.
    #
    #   auto           tell Claude Code the route is first-party when every
    #                  profile that could serve the session is Anthropic, or
    #                  the only non-Anthropic ones are codex Profiles the
    #                  per-request capacity guard keeps oversized turns off
    #                  (docs/adr/0009);
    #   client_default leave Claude Code to decide (200K through a gateway);
    #   prefer_200k    never ask for 1M;
    #   force_1m       ask for 1M on EVERY route, whatever it is (the guard
    #                  stays active; the user's own env still wins). The
    #                  default: a pooled session is overwhelmingly on Claude
    #                  accounts, and 200K there means compacting several
    #                  times as often for no reason.
    context_1m: str = "force_1m"


@dataclass
class Pool:
    profiles: List[Profile] = field(default_factory=list)
    shared_claude_dir: str = str(Path.home() / ".claude")
    settings: Settings = field(default_factory=Settings)
    rotation_pools_migrated: bool = False

    def get(self, profile_id: str) -> Optional[Profile]:
        return next((p for p in self.profiles if p.id == profile_id), None)

    def enabled_profiles(self) -> List[Profile]:
        return [p for p in self.profiles if p.enabled]


def ensure_app_dir() -> None:
    APP_DIR.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(APP_DIR, 0o700)
    except OSError:
        pass


def normalize_forced_subagents(profiles: List[Profile]) -> List[Profile]:
    """At most one Profile may hold `forced_for_subagents` — save_pool()
    refuses more. A file can still carry several (hand-edited, or written by
    another build), and then EVERY later save would fail while routing kept
    quietly using one of them. Keep the holder routing already uses (the first
    enabled one, else the first) and clear the rest, so the next save writes
    exactly what was being routed."""
    holders = [p for p in profiles if p.forced_for_subagents]
    if len(holders) <= 1:
        return profiles
    keep = next((p for p in holders if p.enabled), holders[0])
    return [replace(p, forced_for_subagents=False) if p.forced_for_subagents and p.id != keep.id else p
            for p in profiles]


def load_pool() -> Pool:
    ensure_app_dir()
    if not CONFIG_FILE.exists():
        from .openai_models import default_parity_rows
        return Pool(profiles=[], settings=Settings(model_parity=default_parity_rows(), rotation_pools={
            tool: {"order": [], "strategy": "fill_first"} for tool in TOOL_KINDS
        }))
    data = json.loads(CONFIG_FILE.read_text())
    profiles = [
        Profile(
            id=p["id"],
            name=p["name"],
            kind=p.get("kind", "oauth"),
            base_url=p.get("base_url"),
            auth_mode=p.get("auth_mode", "api_key"),
            priority=int(p.get("priority", 1)),
            switch_threshold=float(p.get("switch_threshold", DEFAULT_SWITCH_THRESHOLD)),
            enabled=bool(p.get("enabled", True)),
            automatic=bool(p.get("automatic", False)),
            default_model=p.get("default_model"),
            force_model=p.get("force_model"),
            monthly_budget_cap=p.get("monthly_budget_cap"),
            token_threshold=p.get("token_threshold"),
            tag_color=p.get("tag_color"),
            account_uuid=p.get("account_uuid"),
            org_uuid=p.get("org_uuid"),
            organization_type=p.get("organization_type"),
            plan=p.get("plan"),
            credential_updated_at=p.get("credential_updated_at"),
            claude_config_dir=p.get("claude_config_dir"),
            codex_home=p.get("codex_home"),
            codex_model=p.get("codex_model"),
            codex_reasoning_effort=upgrade_reasoning_effort(p.get("codex_reasoning_effort")),
            codex_user_id=p.get("codex_user_id"),
            forced_for_subagents=bool(p.get("forced_for_subagents", False)),
            leave_on_fable_limit=p.get("leave_on_fable_limit") is True,
        )
        for p in data.get("profiles", [])
    ]
    profiles = normalize_forced_subagents(profiles)
    settings_data = data.get("settings", {})
    parity_before = settings_data.get("model_parity")
    parity_after, replacements = _upgrade_retired_codex_models(parity_before)
    tier_after, tier_changes, tier_skipped = _upgrade_claude_tier_rows(parity_after)
    if tier_after != parity_after:
        parity_after = tier_after
    if parity_after != parity_before:
        with CONFIG_LOCK:
            latest = json.loads(CONFIG_FILE.read_text())
            latest_settings = latest.setdefault("settings", {})
            latest_before = latest_settings.get("model_parity")
            latest_after, latest_replacements = _upgrade_retired_codex_models(latest_before)
            latest_after, latest_tier_changes, latest_tier_skipped = _upgrade_claude_tier_rows(latest_after)
            if latest_after != latest_before:
                latest_settings["model_parity"] = latest_after
                _write_config(latest)
            if latest_after != latest_before:
                from . import activity
                details = []
                if latest_replacements:
                    changes = ", ".join(f"{old} → {new}" for old, new in latest_replacements)
                    details.append(f"GPT targets: {changes}")
                if latest_tier_changes:
                    changes = ", ".join(f"{old} → {new}" for old, new in latest_tier_changes)
                    details.append(f"Claude tier ids: {changes}")
                if latest_tier_skipped:
                    skipped = ", ".join(
                        f"{predecessors} (left unchanged: {reason})"
                        for predecessors, reason in latest_tier_skipped)
                    details.append(f"skipped Claude tiers: {skipped}")
                activity.record("config", "Updated saved model settings: " + "; ".join(details))
            settings_data["model_parity"] = latest_after
            replacements = latest_replacements
    old_profiles = data.get("profiles", [])
    migration = "rotation_pools" not in settings_data
    if migration:
        rotation_pools = _migrate_rotation_pools(profiles, settings_data.get("distribute_sessions_default") is True)
    else:
        rotation_pools = settings_data.get("rotation_pools")
    if not isinstance(rotation_pools, dict):
        rotation_pools = {tool: {"order": [], "strategy": "fill_first"} for tool in TOOL_KINDS}
    for tool in TOOL_KINDS:
        rotation_pools.setdefault(tool, {"order": [], "strategy": "fill_first"})
    # Legacy fields are input-only; pool membership and order live solely in
    # settings.rotation_pools.
    profiles = [replace(p, automatic=False) for p in profiles]
    settings = Settings(
        update_mode=settings_data.get("update_mode", "auto_download"),
        language=settings_data.get("language", "en"),
        notifications_enabled=bool(settings_data.get("notifications_enabled", True)),
        notify_update_available=bool(settings_data.get("notify_update_available", True)),
        notify_approaching_threshold=bool(settings_data.get("notify_approaching_threshold", True)),
        notify_rotated=bool(settings_data.get("notify_rotated", False)),
        notify_quota_reset=bool(settings_data.get("notify_quota_reset", False)),
        notify_needs_attention=bool(settings_data.get("notify_needs_attention", True)),
        distribute_sessions_default=bool(settings_data.get("distribute_sessions_default", False)),
        rotation_pools=rotation_pools,
        keep_usage_fresh=bool(settings_data.get("keep_usage_fresh", True)),
        model_parity=_upgrade_parity_efforts(settings_data.get("model_parity") or {}),
        launchers=dict(settings_data.get("launchers") or {}),
        port=int(settings_data["port"]) if settings_data.get("port") is not None else _default_port(),
        # Unknown values fall back to off: a hand-edited or newer config must
        # never switch on something that changes what the model is sent.
        eco_tier=settings_data.get("eco_tier") if settings_data.get("eco_tier") in ECO_TIERS else "off",
        speech_level=(settings_data.get("speech_level")
                      if settings_data.get("speech_level") in SPEECH_LEVELS else "off"),
        # Same rule: this one spends money, so anything that is not an
        # explicit true reads as off.
        codex_spend_credits=settings_data.get("codex_spend_credits") is True,
        return_to_preferred=bool(settings_data.get("return_to_preferred", False)),
        # Off by default and strict: only an explicit true turns it on. The
        # older pool-wide per-model-divert key is deliberately NOT read — it
        # meant something else (divert one model's requests, not move the
        # session) and is simply ignored if an old config still carries it.
        fable_limit_all_profiles=settings_data.get("fable_limit_all_profiles") is True,
        # An unknown value falls back to the DEFAULT, not to off: this one is
        # not a "changes what the model sees" switch, and a typo should not
        # quietly cost the user 800K of context.
        context_1m=(settings_data.get("context_1m")
                    if settings_data.get("context_1m") in CONTEXT_1M_MODES else "force_1m"),
    )
    return Pool(
        profiles=profiles,
        shared_claude_dir=data.get("shared_claude_dir", str(Path.home() / ".claude")),
        settings=settings,
        rotation_pools_migrated=migration,
    )


def _migrate_rotation_pools(profiles, distribute_sessions: bool = False, *, legacy: bool = True) -> dict:
    """Build absent pools: legacy loads migrate priority/automatic; new pools assign OAuth/API to Claude and Codex to Codex only."""
    by_priority = sorted(enumerate(profiles), key=lambda row: (row[1].priority, row[0]))
    if not legacy:
        return {
            tool: {"order": [p.id for p in profiles if HOME_POOL_BY_PROFILE_KIND.get(p.kind) == tool],
                   "strategy": "fill_first"}
            for tool in TOOL_KINDS
        }
    return {
        tool: {"order": [p.id for _, p in by_priority
                         if p.automatic and p.kind in ROTATION_POOL_ALLOWED_KINDS[tool]],
               "strategy": ("rotate" if distribute_sessions else "fill_first")
               if tool == "claude" else "fill_first"}
        for tool in TOOL_KINDS
    }

class TooManySubagentProfilesError(ValueError):
    """More than one Profile claimed `forced_for_subagents`."""


def _refuse_to_write_the_users_real_config() -> None:
    """A test process must never write the real ~/.tokenwell/config.json.

    The suite redirects CONFIG_FILE per test, but a thread started inside a
    test can outlive it: once pytest's monkeypatch is undone, that thread sees
    the REAL path again. That happened — a background credential check wrote
    its test pool over four live Profiles. Cheap, unconditional backstop:
    inside pytest, writing the real config raises instead.
    """
    if not os.environ.get("PYTEST_CURRENT_TEST"):
        return
    real = migrate_legacy_app_dir() / "config.json"
    try:
        same = CONFIG_FILE.resolve() == real.resolve()
    except OSError:
        same = str(CONFIG_FILE) == str(real)
    if same:
        raise RuntimeError(
            "refusing to write the real config from a test: CONFIG_FILE was not redirected "
            "(a thread outliving its test, or a missing fixture)")


def save_pool(pool: Pool) -> None:
    # At most one Profile may be the forced subagent target: "every subagent
    # goes here" has no meaning if two Profiles claim it. Refused outright
    # rather than silently picking one, so the caller can tell the user which
    # Profile already holds it.
    forced = [p for p in pool.profiles if getattr(p, "forced_for_subagents", False)]
    if len(forced) > 1:
        raise TooManySubagentProfilesError(
            "Only one profile can be forced for subagents; already set on: "
            + ", ".join(p.name for p in forced))
    _refuse_to_write_the_users_real_config()
    ensure_app_dir()
    if pool.settings.rotation_pools is None:
        pool.settings.rotation_pools = _migrate_rotation_pools(pool.profiles, legacy=False)
    # Multiple Pool instances can be loaded before the first migrated save.
    # The disk state, checked while the caller holds CONFIG_LOCK, is the
    # authority for whether this config still needs its one-time backup.
    disk_needs_migration_backup = False
    if pool.rotation_pools_migrated and CONFIG_FILE.exists():
        try:
            on_disk = json.loads(CONFIG_FILE.read_text())
            disk_needs_migration_backup = "rotation_pools" not in on_disk.get("settings", {})
        except (OSError, ValueError, TypeError):
            disk_needs_migration_backup = True
    if disk_needs_migration_backup:
        from datetime import datetime, timezone
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
        backup = CONFIG_FILE.with_name(f"config.json.bak-pre-rotation-pools-{stamp}")
        import shutil
        shutil.copy2(CONFIG_FILE, backup)
        try:
            os.chmod(backup, 0o600)
        except OSError:
            pass
        pool.rotation_pools_migrated = False
    payload = {
        "profiles": [{k: v for k, v in asdict(p).items() if k not in ("priority", "automatic")} for p in pool.profiles],
        "shared_claude_dir": pool.shared_claude_dir,
        "settings": {k: v for k, v in asdict(pool.settings).items()
                     if k != "distribute_sessions_default"},
    }
    _write_config(payload)


def _write_config(payload: dict) -> None:
    """Atomically persist config after enforcing the test real-config guard."""
    _refuse_to_write_the_users_real_config()
    ensure_app_dir()
    tmp = CONFIG_FILE.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(payload, indent=2) + "\n")
    try:
        os.chmod(tmp, 0o600)
    except OSError:
        pass
    tmp.replace(CONFIG_FILE)


_SETTINGS_FIELDS = {
    "update_mode", "language", "notifications_enabled", "notify_update_available",
    "notify_approaching_threshold", "notify_rotated", "notify_quota_reset", "notify_needs_attention",
    "keep_usage_fresh", "model_parity", "launchers",
    "eco_tier", "speech_level", "codex_spend_credits", "return_to_preferred",
    "fable_limit_all_profiles", "context_1m",
    "rotation_pools",
    # "port" is deliberately absent: it is readable but not PATCHable (see
    # validated_settings_changes and Settings.port above).
}

def _validated_rotation_pools(raw, profiles):
    if not isinstance(raw, dict):
        raise ValueError("rotation_pools must be an object keyed by launcher kind")
    known = set(TOOL_KINDS)
    if set(raw) - known:
        raise ValueError(f"rotation_pools has unknown tool: {sorted(set(raw)-known)[0]!r}")
    ids = {p.id: p for p in profiles}
    result = {}
    for tool in known:
        item = raw.get(tool, {"order": [], "strategy": "fill_first"})
        if not isinstance(item, dict) or set(item) != {"order", "strategy"}:
            raise ValueError(f"rotation_pools[{tool!r}] must contain order and strategy")
        order, strategy = item["order"], item["strategy"]
        if not isinstance(order, list) or any(not isinstance(i, str) for i in order) or len(order) != len(set(order)):
            raise ValueError(f"rotation_pools[{tool!r}].order must contain unique profile ids")
        if strategy not in ROTATION_STRATEGIES:
            raise ValueError(f"rotation_pools[{tool!r}].strategy must be fill_first or rotate")
        for pid in order:
            p = ids.get(pid)
            if p is None:
                raise ValueError(f"rotation_pools[{tool!r}] references unknown profile {pid!r}")
            if p.kind not in ROTATION_POOL_ALLOWED_KINDS[tool]:
                raise ValueError(f"Profile {p.name!r} kind {p.kind!r} is not allowed in {tool} pool")
        result[tool] = {"order": list(order), "strategy": strategy}
    return result


def _validated_launchers(raw) -> dict:
    """Validates a `settings.launchers` payload: every key must be a
    LAUNCHER_KINDS entry and every value must be a string that parses under
    _split_command, so a bad quote can never reach disk. An empty string is
    valid — see launch_argv()'s fallback to the registry default."""
    if not isinstance(raw, dict):
        raise ValueError("launchers must be an object of {kind: command string}")
    cleaned: dict = {}
    for kind, command in raw.items():
        if kind not in _LAUNCHER_KINDS_BY_NAME:
            raise ValueError(f"launchers has an unknown CLI kind: {kind!r}")
        if not isinstance(command, str):
            raise ValueError(f"launchers[{kind!r}] must be a string")
        _split_command(command)  # raises ValueError on unbalanced quotes
        cleaned[kind] = command
    return cleaned


def upgrade_reasoning_effort(effort):
    from .openai_models import upgrade_reasoning_effort as upgrade
    return upgrade(effort)


def _upgrade_retired_codex_models(raw):
    """Replace retired Terra/Sol ids with their same-tier GPT-6 successors."""
    from .openai_models import RETIRED_MODEL_SUCCESSORS

    replacements = []
    if isinstance(raw, list):
        upgraded = []
        for row in raw:
            if isinstance(row, dict) and row.get("model") in RETIRED_MODEL_SUCCESSORS:
                old = row["model"]
                row = {**row, "model": RETIRED_MODEL_SUCCESSORS[old]}
                replacements.append((old, RETIRED_MODEL_SUCCESSORS[old]))
            upgraded.append(row)
        return upgraded, replacements
    if isinstance(raw, dict):
        upgraded = {}
        for key, row in raw.items():
            if isinstance(row, dict) and row.get("model") in RETIRED_MODEL_SUCCESSORS:
                old = row["model"]
                row = {**row, "model": RETIRED_MODEL_SUCCESSORS[old]}
                replacements.append((old, RETIRED_MODEL_SUCCESSORS[old]))
            upgraded[key] = row
        return upgraded, replacements
    return raw, replacements


def _upgrade_claude_tier_rows(raw):
    """One-time, ambiguity-safe migration of saved native Claude tier rows."""
    from .model_catalogue import base_id

    successors = {
        "claude-fable-5-1": "claude-fable-5-2",
        "claude-opus-5-5": "claude-opus-5-6",
        "claude-sonnet-5": "claude-sonnet-5-6",
        "claude-haiku-4-5": "claude-haiku-5-5",
    }
    if isinstance(raw, list):
        get_id = lambda item: item.get("claude_model") if isinstance(item, dict) else None
        ids = [get_id(item) for item in raw]
    elif isinstance(raw, dict):
        ids = list(raw)
    else:
        return raw, [], []

    changes, skipped = [], []
    replacements = {}
    for predecessor, successor in successors.items():
        old_ids = {value for value in ids if value and base_id(value) == predecessor}
        if not old_ids:
            continue
        successor_present = any(value and base_id(value) == successor for value in ids)
        if successor_present or len(old_ids) != 1:
            reason = "successor already saved" if successor_present else "several saved ids"
            skipped.append((", ".join(sorted(old_ids)), reason))
            continue
        old = next(iter(old_ids))
        replacements[old] = successor
        changes.append((old, successor))

    if isinstance(raw, list):
        upgraded = [({**entry, "claude_model": replacements[entry["claude_model"]]}
                     if isinstance(entry, dict) and entry.get("claude_model") in replacements else entry)
                    for entry in raw]
    else:
        upgraded = {}
        for key, value in raw.items():
            upgraded[replacements.get(key, key)] = value
    return upgraded, changes, skipped


def _upgrade_parity_efforts(raw):
    """A parity row saved with a retired Codex effort ("ultra", issue #8) is
    read as its current equivalent — never sent as-is, and never a reason
    the Settings page can no longer save."""
    rows = raw.values() if isinstance(raw, dict) else raw if isinstance(raw, list) else ()
    for row in rows:
        if isinstance(row, dict) and row.get("effort") is not None:
            row["effort"] = upgrade_reasoning_effort(row["effort"])
    return raw


def _validated_model_row_fields(where, row, entry):
    """Validate the model/effort/claude_effort of one parity row into `entry`.
    Shared by the dict (legacy) and list (current) shapes."""
    from .openai_models import VALID_REASONING_EFFORTS, CLAUDE_REASONING_EFFORTS, upgrade_reasoning_effort

    model = row.get("model")
    if model is not None:
        # Left free-form on purpose: a Profile override already accepts an
        # arbitrary model id, and pinning one this build has not heard of is
        # legitimate. The fallback ladder handles a rejected model.
        if not isinstance(model, str) or not model.strip() or len(model) > 128:
            raise ValueError(f"{where}.model must be a short non-empty string")
        entry["model"] = model.strip()
    effort = upgrade_reasoning_effort(row.get("effort"))
    valid_efforts = (*VALID_REASONING_EFFORTS, "follow")
    if effort is not None:
        if effort not in valid_efforts:
            raise ValueError(f"{where}.effort must be one of {list(valid_efforts)}")
        entry["effort"] = effort
    claude_effort = row.get("claude_effort")
    if claude_effort is not None:
        if claude_effort not in CLAUDE_REASONING_EFFORTS:
            raise ValueError(
                f"{where}.claude_effort must be one of {list(CLAUDE_REASONING_EFFORTS)}")
        entry["claude_effort"] = claude_effort
    return entry


def _validated_model_parity(raw):
    """Validates a parity payload, rejecting the whole thing rather than
    silently dropping a bad row — a mapping that half-applied would be worse
    than one that refused.

    Accepts BOTH shapes so old config files and export bundles keep working:
      * the current ORDERED LIST of rows [{claude_model, model?, effort?,
        source_effort?, claude_effort?}, ...] — order is preserved;
      * the legacy sparse dict {claude_id: {model?, effort?, claude_effort?}}.
    openai_models.normalize_parity() turns either into the in-force row list at
    read time, and the empty case ([]/{}) means concrete legacy curated rows."""
    from .openai_models import CLAUDE_REASONING_EFFORTS

    if isinstance(raw, list):
        if len(raw) > 64:
            raise ValueError("model_parity has too many entries")
        cleaned_list: list = []
        groups: dict = {}
        for i, row in enumerate(raw):
            if not isinstance(row, dict):
                raise ValueError(f"model_parity[{i}] must be an object")
            claude_id = row.get("claude_model")
            if not isinstance(claude_id, str) or not claude_id.strip() or len(claude_id) > 128:
                raise ValueError(f"model_parity[{i}].claude_model must be a short non-empty model id")
            claude_id = claude_id.strip()
            source = row.get("source_effort", "*")
            if source not in ("*", *CLAUDE_REASONING_EFFORTS):
                raise ValueError(f"model_parity[{i}].source_effort is invalid")
            efforts = groups.setdefault(claude_id, set())
            if source in efforts:
                raise ValueError(f"model_parity has a duplicate Claude model/source_effort: {claude_id}/{source}")
            efforts.add(source)
            entry = {"claude_model": claude_id}
            if "source_effort" in row:
                entry["source_effort"] = source
            _validated_model_row_fields(f"model_parity[{i}]", row, entry)
            cleaned_list.append(entry)
        for claude_id, efforts in groups.items():
            if "*" not in efforts:
                raise ValueError(f"model_parity group {claude_id} needs a '*' base row")
        return cleaned_list

    if not isinstance(raw, dict):
        raise ValueError("model_parity must be a list of rows or an object")
    if len(raw) > 64:
        raise ValueError("model_parity has too many entries")
    cleaned: dict = {}
    for claude_id, row in raw.items():
        if not isinstance(claude_id, str) or not claude_id.strip():
            raise ValueError("model_parity keys must be non-empty model ids")
        if not isinstance(row, dict):
            raise ValueError(f"model_parity[{claude_id}] must be an object")
        entry = _validated_model_row_fields(f"model_parity[{claude_id}]", row, {})
        if entry:
            cleaned[claude_id.strip()] = entry
    return cleaned


def validated_settings_changes(changes: dict, profiles=None) -> dict:
    """Validates a settings payload. Shared by PATCH /api/settings and by
    bundle import, so an imported bundle cannot set something the API would
    have refused."""
    if "port" in changes:
        # Named explicitly, ahead of the generic unknown-field check below,
        # so the message points at the right endpoint instead of just
        # saying "port" is unrecognized (plan §3.5: changing the port
        # restarts the daemon, so it isn't a plain field write).
        raise ValueError(
            "port cannot be changed via PATCH /api/settings — it restarts the daemon, so use "
            "POST /api/settings/port instead."
        )
    if {"priority", "automatic"} & set(changes):
        raise ValueError("priority and automatic are retired; change settings.rotation_pools instead")
    if "distribute_sessions_default" in changes:
        raise ValueError("distribute_sessions_default is retired; use rotation_pools.claude.strategy instead")
    unknown = set(changes) - _SETTINGS_FIELDS
    if unknown:
        raise ValueError(f"Cannot change settings fields: {sorted(unknown)}")
    changes = dict(changes)
    if "keep_usage_fresh" in changes and not isinstance(changes["keep_usage_fresh"], bool):
        raise ValueError("keep_usage_fresh must be true or false")
    if "codex_spend_credits" in changes and not isinstance(changes["codex_spend_credits"], bool):
        raise ValueError("codex_spend_credits must be true or false")
    if "return_to_preferred" in changes and not isinstance(changes["return_to_preferred"], bool):
        raise ValueError("return_to_preferred must be true or false")
    if "fable_limit_all_profiles" in changes and not isinstance(changes["fable_limit_all_profiles"], bool):
        raise ValueError("fable_limit_all_profiles must be true or false")
    if "context_1m" in changes and changes["context_1m"] not in CONTEXT_1M_MODES:
        raise ValueError(f"context_1m must be one of {CONTEXT_1M_MODES}")
    if "update_mode" in changes and changes["update_mode"] not in UPDATE_MODES:
        raise ValueError(f"update_mode must be one of {UPDATE_MODES}")
    if "eco_tier" in changes and changes["eco_tier"] not in ECO_TIERS:
        raise ValueError(f"eco_tier must be one of {ECO_TIERS}")
    if "speech_level" in changes and changes["speech_level"] not in SPEECH_LEVELS:
        raise ValueError(f"speech_level must be one of {SPEECH_LEVELS}")
    if "model_parity" in changes:
        changes["model_parity"] = _validated_model_parity(changes["model_parity"])
    if "launchers" in changes:
        changes["launchers"] = _validated_launchers(changes["launchers"])
    if "rotation_pools" in changes:
        changes["rotation_pools"] = _validated_rotation_pools(
            changes["rotation_pools"], profiles if profiles is not None else load_pool().profiles)
    if "language" in changes:
        from . import i18n

        if changes["language"] not in i18n.list_locales():
            raise ValueError(f"language must be one of {i18n.list_locales()}")
    return changes


def update_settings(**changes) -> Settings:
    with CONFIG_LOCK:
        pool = load_pool()
        changes = validated_settings_changes(changes, pool.profiles)
        pool.settings = replace(pool.settings, **changes)
        save_pool(pool)
        return pool.settings


def set_port(port: int) -> Settings:
    """The one write path for settings.port. update_settings() can't be it —
    validated_settings_changes rejects "port" outright, on purpose, so a
    PATCH or a bundle import can never move it (see Settings.port and
    validated_settings_changes above). POST /api/settings/port is the only
    caller, and only after its own range check and bind preflight, so no
    validation is duplicated here."""
    with CONFIG_LOCK:
        pool = load_pool()
        pool.settings = replace(pool.settings, port=port)
        save_pool(pool)
        return pool.settings
