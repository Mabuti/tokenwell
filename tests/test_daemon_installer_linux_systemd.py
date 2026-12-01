"""Command-shape and pure-logic tests only.

These lock in which systemd commands get run; they do not exercise a real
systemd user session. See linux_systemd.py's module docstring.
"""

from unittest.mock import MagicMock, patch

import pytest

from tokenwell.daemon_installer import linux_systemd as backend


def _ok(stdout="", returncode=0):
    return MagicMock(returncode=returncode, stdout=stdout, stderr="")


@pytest.fixture(autouse=True)
def isolated_unit_dir(tmp_path, monkeypatch):
    monkeypatch.setattr(backend, "UNIT_DIR", tmp_path / "systemd-user")
    monkeypatch.setattr(backend, "UNIT_PATH", tmp_path / "systemd-user" / backend.UNIT_NAME)
    monkeypatch.setattr(backend, "LEGACY_UNIT_PATH", tmp_path / "systemd-user" / backend.LEGACY_UNIT_NAME)
    monkeypatch.setattr(backend, "LOG_DIR", tmp_path / "logs")
    # Never touch a real loginctl or systemd version during these tests.
    monkeypatch.setattr(backend, "_enable_linger", lambda: None)
    monkeypatch.setattr(backend, "_systemd_version", lambda: 249)
    return tmp_path


def test_install_writes_unit_file_enables_and_restarts():
    with patch.object(backend, "_run_systemctl", return_value=_ok()) as mock_run:
        backend.install(4317)

    assert backend.UNIT_PATH.exists()
    contents = backend.UNIT_PATH.read_text()
    assert "tokenwell start --port 4317" in contents
    assert "[Install]" in contents
    # The crash-loop protection must be present, or a fast-failing daemon gets
    # permanently disabled by systemd's default start limit.
    assert "StartLimitIntervalSec=0" in contents
    assert "PassEnvironment=DISPLAY WAYLAND_DISPLAY" in contents

    calls = [c.args for c in mock_run.call_args_list]
    assert ("daemon-reload",) in calls
    assert ("enable", backend.UNIT_NAME) in calls
    # restart, NOT `enable --now`: a re-install to change the port must actually
    # replace the running process, which `start` on an active unit does not do.
    assert ("restart", backend.UNIT_NAME) in calls
    assert ("enable", "--now", backend.UNIT_NAME) not in calls


def test_install_imports_only_present_display_variables(monkeypatch):
    monkeypatch.setenv("DISPLAY", ":0")
    monkeypatch.delenv("WAYLAND_DISPLAY", raising=False)
    with patch.object(backend, "_run_systemctl", return_value=_ok()) as mock_run:
        backend.install(4317)
    calls = [c.args for c in mock_run.call_args_list]
    assert ("import-environment", "DISPLAY") in calls


def test_import_display_environment_ignores_failure(monkeypatch):
    monkeypatch.setenv("WAYLAND_DISPLAY", "wayland-0")
    monkeypatch.delenv("DISPLAY", raising=False)
    with patch.object(backend, "_run_systemctl", side_effect=OSError("no user bus")) as mock_run:
        backend.import_display_environment()
    mock_run.assert_called_once_with("import-environment", "WAYLAND_DISPLAY")


def test_rewrite_service_paths_after_migration_reloads_without_restarting(tmp_path, monkeypatch):
    home = tmp_path / "home"
    monkeypatch.setattr(backend.Path, "home", classmethod(lambda cls: home))
    old_root = home / ".claude-unlimited"
    new_root = home / ".tokenwell"
    backend.UNIT_PATH.parent.mkdir(parents=True)
    backend.UNIT_PATH.write_text(
        f"StandardOutput=append:{old_root}/logs/daemon.out.log\n",
        encoding="utf-8",
    )
    calls = []
    with patch.object(backend, "_run_systemctl", side_effect=lambda *args: calls.append(args) or _ok()):
        backend.rewrite_service_paths_after_migration()

    assert str(new_root) in backend.UNIT_PATH.read_text(encoding="utf-8")
    assert str(old_root) not in backend.UNIT_PATH.read_text(encoding="utf-8")
    assert calls == [("daemon-reload",)]


def test_rewrite_service_paths_does_not_create_missing_unit(tmp_path, monkeypatch):
    monkeypatch.setattr(backend, "UNIT_PATH", tmp_path / "systemd-user" / backend.UNIT_NAME)
    assert not backend.UNIT_PATH.exists()

    with patch.object(backend, "_run_systemctl") as mock_run:
        backend.rewrite_service_paths_after_migration()

    assert not backend.UNIT_PATH.exists()
    mock_run.assert_not_called()


def test_rewrite_service_paths_swallows_backend_exception(monkeypatch):
    unit_path = MagicMock()
    unit_path.is_file.return_value = True
    unit_path.read_text.side_effect = RuntimeError("unit read failed")
    monkeypatch.setattr(backend, "UNIT_PATH", unit_path)

    backend.rewrite_service_paths_after_migration()


def test_rewrite_service_paths_logs_reload_failure_and_does_not_raise(tmp_path, monkeypatch, caplog):
    home = tmp_path / "home"
    monkeypatch.setattr(backend.Path, "home", classmethod(lambda cls: home))
    backend.UNIT_PATH.parent.mkdir(parents=True)
    backend.UNIT_PATH.write_text(
        f"StandardError=append:{home / '.claude-unlimited'}/logs/daemon.err.log\n",
        encoding="utf-8",
    )
    with patch.object(backend, "_run_systemctl", return_value=_ok(returncode=1, stdout="reload failed")):
        backend.rewrite_service_paths_after_migration()

    assert "reload failed" in caplog.text


def test_install_raises_on_systemctl_failure_and_cleans_up_the_unit():
    def selective(*args):
        if args and args[0] == "restart":
            return _ok(returncode=1, stdout="boom")
        return _ok()

    with patch.object(backend, "_run_systemctl", side_effect=selective):
        with pytest.raises(backend.DaemonInstallerError):
            backend.install(4317)
    # A failed install must not leave an orphan unit that then makes every
    # later status()/doctor() misreport "installed".
    assert not backend.UNIT_PATH.exists()


def test_upgrade_stops_old_service_before_starting_new_and_preserves_dropin(tmp_path):
    old_path = backend.UNIT_DIR / backend.LEGACY_UNIT_NAME
    old_dropin = backend.UNIT_DIR / f"{backend.LEGACY_UNIT_NAME}.d"
    new_dropin = backend.UNIT_DIR / f"{backend.UNIT_NAME}.d"
    backend.UNIT_DIR.mkdir(parents=True)
    old_path.write_text("old", encoding="utf-8")
    old_dropin.mkdir()
    (old_dropin / "limits.conf").write_text("old-dropin", encoding="utf-8")
    new_dropin.mkdir()
    (new_dropin / "limits.conf").write_text("new-dropin", encoding="utf-8")
    calls = []

    def run(*args):
        calls.append(args)
        return _ok()

    with patch.object(backend, "_run_systemctl", side_effect=run):
        backend.install(4317)

    assert not old_path.exists()
    assert backend.UNIT_PATH.exists()
    assert (old_dropin / "limits.conf").read_text() == "old-dropin"
    assert (new_dropin / "limits.conf").read_text() == "new-dropin"
    assert calls.index(("stop", backend.LEGACY_UNIT_NAME)) < calls.index(("restart", backend.UNIT_NAME))
    assert calls.index(("disable", backend.LEGACY_UNIT_NAME)) > calls.index(("restart", backend.UNIT_NAME))


def test_upgrade_failure_restores_old_service_and_removes_new_unit(tmp_path):
    old_path = backend.UNIT_DIR / backend.LEGACY_UNIT_NAME
    backend.UNIT_DIR.mkdir(parents=True)
    old_path.write_text("old", encoding="utf-8")
    calls = []

    def run(*args):
        calls.append(args)
        if args == ("restart", backend.UNIT_NAME):
            return _ok(returncode=1, stdout="new failed")
        return _ok()

    with patch.object(backend, "_run_systemctl", side_effect=run):
        with pytest.raises(backend.DaemonInstallerError):
            backend.install(4317)

    assert old_path.exists()
    assert not backend.UNIT_PATH.exists()
    assert ("enable", backend.LEGACY_UNIT_NAME) in calls
    assert ("start", backend.LEGACY_UNIT_NAME) in calls


def test_failed_reinstall_restores_existing_tokenwell_definition_and_state():
    backend.UNIT_DIR.mkdir(parents=True)
    backend.UNIT_PATH.write_text("previous unit", encoding="utf-8")
    calls = []

    def run(*args):
        calls.append(args)
        if args == ("is-enabled", backend.UNIT_NAME):
            return _ok(returncode=1)
        if args == ("is-active", backend.UNIT_NAME):
            return _ok(returncode=0)
        if args == ("restart", backend.UNIT_NAME):
            return _ok(returncode=1, stdout="new failed")
        return _ok()

    with patch.object(backend, "_run_systemctl", side_effect=run):
        with pytest.raises(backend.DaemonInstallerError):
            backend.install(4317)

    assert backend.UNIT_PATH.read_text(encoding="utf-8") == "previous unit"
    assert ("disable", backend.UNIT_NAME) in calls
    assert ("restart", backend.UNIT_NAME) in calls[ calls.index(("restart", backend.UNIT_NAME)) + 1: ]


def test_failed_upgrade_removes_only_dropins_copied_by_this_run(tmp_path):
    old_path = backend.UNIT_DIR / backend.LEGACY_UNIT_NAME
    old_dropin = backend.UNIT_DIR / f"{backend.LEGACY_UNIT_NAME}.d"
    new_dropin = backend.UNIT_DIR / f"{backend.UNIT_NAME}.d"
    backend.UNIT_DIR.mkdir(parents=True)
    old_path.write_text("old", encoding="utf-8")
    old_dropin.mkdir()
    (old_dropin / "copied.conf").write_text("old-only", encoding="utf-8")
    new_dropin.mkdir()
    (new_dropin / "existing.conf").write_text("keep", encoding="utf-8")

    def run(*args):
        if args == ("restart", backend.UNIT_NAME):
            return _ok(returncode=1, stdout="new failed")
        return _ok()

    with patch.object(backend, "_run_systemctl", side_effect=run):
        with pytest.raises(backend.DaemonInstallerError):
            backend.install(4317)

    assert not (new_dropin / "copied.conf").exists()
    assert (new_dropin / "existing.conf").read_text(encoding="utf-8") == "keep"


def test_failed_upgrade_does_not_restart_legacy_after_data_migration(tmp_path, monkeypatch):
    home = tmp_path / "home"
    home.mkdir()
    new = home / ".tokenwell"
    new.mkdir()
    (new / "tokenwell.db").write_bytes(b"db")
    (home / ".claude-unlimited").symlink_to(new, target_is_directory=True)
    monkeypatch.setattr(backend.Path, "home", classmethod(lambda cls: home))
    backend.UNIT_DIR.mkdir(parents=True)
    (backend.UNIT_DIR / backend.LEGACY_UNIT_NAME).write_text("old", encoding="utf-8")
    calls = []

    def run(*args):
        calls.append(args)
        if args == ("restart", backend.UNIT_NAME):
            return _ok(returncode=1, stdout="new failed")
        return _ok()

    with patch.object(backend, "_run_systemctl", side_effect=run):
        with pytest.raises(backend.DaemonInstallerError):
            backend.install(4317)

    assert ("start", backend.LEGACY_UNIT_NAME) not in calls


def test_install_on_a_systemd_less_box_raises_cleanly_and_leaves_no_unit():
    # _run_systemctl turns a missing `systemctl` into DaemonInstallerError; the
    # very first call (is-system-running) must abort before any unit is written.
    with patch.object(backend, "_run_systemctl",
                      side_effect=backend.DaemonInstallerError("no systemctl")):
        with pytest.raises(backend.DaemonInstallerError):
            backend.install(4317)
    assert not backend.UNIT_PATH.exists()


def test_run_systemctl_maps_missing_binary_to_our_error(monkeypatch):
    monkeypatch.setattr(backend.subprocess, "run",
                        lambda *a, **k: (_ for _ in ()).throw(FileNotFoundError()))
    with pytest.raises(backend.DaemonInstallerError, match="systemd"):
        backend._run_systemctl("status")


def test_is_installed_false_before_install_true_after():
    assert backend.is_installed() is False
    with patch.object(backend, "_run_systemctl", return_value=_ok()):
        backend.install(4317)
    assert backend.is_installed() is True


def test_uninstall_removes_unit_file():
    with patch.object(backend, "_run_systemctl", return_value=_ok()):
        backend.install(4317)
        assert backend.UNIT_PATH.exists()
        backend.uninstall()
    assert not backend.UNIT_PATH.exists()


def test_status_not_installed():
    assert backend.status() == {"installed": False, "running": False, "pid": None}


def test_status_parses_pid_and_active_state():
    with patch.object(backend, "_run_systemctl", return_value=_ok()):
        backend.install(4317)
    with patch.object(backend, "_run_systemctl",
                       return_value=_ok(stdout="MainPID=12345\nActiveState=active\n")):
        s = backend.status()
    assert s == {"installed": True, "running": True, "pid": 12345}


def test_status_not_running_when_inactive():
    with patch.object(backend, "_run_systemctl", return_value=_ok()):
        backend.install(4317)
    with patch.object(backend, "_run_systemctl",
                       return_value=_ok(stdout="MainPID=0\nActiveState=inactive\n")):
        s = backend.status()
    assert s == {"installed": True, "running": False, "pid": None}


def test_status_marks_unreachable_user_bus():
    backend.UNIT_PATH.parent.mkdir(parents=True, exist_ok=True)
    backend.UNIT_PATH.write_text("unit")
    with patch.object(backend, "_run_systemctl",
                      return_value=MagicMock(returncode=1, stdout="",
                                             stderr="Failed to connect to bus: No medium found")):
        assert backend.status()["manager_reachable"] is False


def test_start_requires_installed():
    with pytest.raises(backend.DaemonInstallerError):
        backend.start()


def test_start_issues_restart(monkeypatch):
    monkeypatch.setattr(backend, "is_installed", lambda: True)
    calls = []
    monkeypatch.setattr(backend, "_run_systemctl", lambda *args: calls.append(args) or _ok())
    backend.start()
    assert calls == [("restart", backend.UNIT_NAME)]


def test_stop_requires_installed():
    with pytest.raises(backend.DaemonInstallerError):
        backend.stop()
