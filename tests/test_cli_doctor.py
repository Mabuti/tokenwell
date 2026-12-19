import os
import re
import sys

import pytest

import tokenwell.cli as cli
import tokenwell.daemon_installer as daemon_installer
import tokenwell.i18n as i18n
import tokenwell.profiles as profile_repo


@pytest.fixture
def env(monkeypatch, tmp_path):
    monkeypatch.setattr("tokenwell.config.APP_DIR", tmp_path)
    monkeypatch.setattr("tokenwell.config.CONFIG_FILE", tmp_path / "config.json")
    # doctor self-heals the CLI launchers; never touch the real ~/.local/bin.
    monkeypatch.setattr(cli.updater, "ensure_cli_aliases", lambda *a, **kw: None)
    # Nor may it query the OS service manager or (re)install the HUD.
    monkeypatch.setattr(daemon_installer, "status",
                        lambda: {"installed": False, "running": False, "pid": None})
    monkeypatch.setattr(cli.hud_installer, "is_supported", lambda: False)
    monkeypatch.setattr("tokenwell.secret_store.store_status_detail", lambda: ("available", "available"))
    monkeypatch.setattr(cli, "_classify_health", lambda *a, **k: "nothing")
    monkeypatch.setattr(cli, "_running_version", lambda *a, **k: None)


def test_doctor_reports_notifications_availability(env, capsys):
    cli.doctor()
    out = capsys.readouterr().out
    assert "Desktop notifications:" in out


def test_doctor_marks_unavailable_credential_store_as_attention(env, monkeypatch, capsys):
    monkeypatch.setattr("tokenwell.secret_store.store_status_detail",
                        lambda: ("locked", "keyring locked"))
    monkeypatch.setattr(cli, "_health_payload", lambda *a, **k: None)
    assert cli.doctor(5001) == 1
    out = capsys.readouterr().out
    assert "Credential store (this shell): NOT available — keyring locked" in out
    assert "Daemon /health on port 5001:" in out
    assert "NEEDS ATTENTION" in out
    assert "Live proxy: not ready" in out


def test_doctor_daemon_store_outage_is_needs_attention(env, monkeypatch, capsys):
    import json
    from contextlib import contextmanager
    monkeypatch.setattr(cli, "_running_version", lambda *a, **k: "1.2.3")
    @contextmanager
    def health(*_args, **_kwargs):
        class Response:
            def read(self):
                return json.dumps({"credential_store": {"available": False,
                                   "reason": "locked", "checked_at": "2026-11-30T12:00:00+00:00"}}).encode()
        yield Response()
    monkeypatch.setattr(cli, "_loopback_urlopen", health)
    monkeypatch.setattr(cli, "_health_payload", lambda *a, **k: {
        "credential_store": {"available": False, "kind": "unreachable", "reason": "bus down"}})
    assert cli.doctor() == 1
    out = capsys.readouterr().out
    assert "Credential store (daemon): NOT available — locked" in out
    assert "checked " in out and "NEEDS ATTENTION" in out
    assert "Live proxy: not ready" in out


def test_doctor_reports_service_not_installed(env, monkeypatch, capsys):
    monkeypatch.setattr(daemon_installer, "status", lambda: {"installed": False, "running": False, "pid": None})
    monkeypatch.setattr(cli, "_running_version", lambda *a, **k: None)
    cli.doctor()
    out = capsys.readouterr().out
    assert "Background service: not installed" in out
    assert "Daemon /health on port 4317: nothing answered" in out


def test_doctor_reports_service_installed_and_running(env, monkeypatch, capsys):
    monkeypatch.setattr(daemon_installer, "status", lambda: {"installed": True, "running": True, "pid": 42})
    monkeypatch.setattr(cli, "_running_version", lambda *a, **k: "1.2.3")
    cli.doctor()
    out = capsys.readouterr().out
    assert "Background service: installed — running (pid 42)" in out
    assert "Daemon /health on port 4317: answering — version 1.2.3" in out


def test_doctor_reports_available_languages(env, capsys):
    cli.doctor()
    out = capsys.readouterr().out
    langs = i18n.list_locales()
    for code in langs:
        assert code in out
    assert "current: en" in out


# --- CLI launchers: another `tw` on PATH must not count as ours ------------
#
# The real installed shape: ~/.local/bin/{tokenwell,tw} are symlinks into
# <install>/venv/bin/, and `tw` is also the name of a foreign system tool.

def _script(path, text="#!/bin/sh\nexit 0\n"):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    path.chmod(0o755)
    return path


@pytest.fixture
def launchers(env, monkeypatch, tmp_path):
    if sys.platform == "win32":
        pytest.skip("POSIX symlinks and extensionless scripts")
    install = tmp_path / "install"
    venv_bin, bin_dir = install / "venv" / "bin", tmp_path / "home" / ".local" / "bin"
    foreign = tmp_path / "usr" / "bin"
    for name in ("tokenwell", "tw"):
        _script(venv_bin / name)
    _script(foreign / "tw")
    bin_dir.mkdir(parents=True)
    monkeypatch.setattr(cli.updater, "INSTALL_ROOT", install)
    monkeypatch.setattr(cli.updater, "VENV_SCRIPTS", venv_bin)
    monkeypatch.setattr(cli.updater, "BIN_DIR", bin_dir)

    def link_ours(*names):
        for name in names:
            (bin_dir / name).symlink_to(venv_bin / name)

    def set_path(*dirs):
        monkeypatch.setenv("PATH", os.pathsep.join(str(d) for d in dirs))

    class Shape:
        pass
    shape = Shape()
    shape.venv_bin, shape.bin_dir, shape.foreign = venv_bin, bin_dir, foreign
    shape.link_ours, shape.set_path = link_ours, set_path
    return shape


def _doctor(capsys):
    code = cli.doctor()
    lines = [ln for ln in capsys.readouterr().out.splitlines()
             if ln.startswith("CLI launchers:")]
    assert len(lines) == 1
    return code, lines[0]


OK_LINE = "CLI launchers: OK — tokenwell and tw both on PATH"


def test_doctor_launchers_ok_when_both_are_our_symlinks(launchers, capsys):
    launchers.link_ours("tokenwell", "tw")
    launchers.set_path(launchers.bin_dir)
    assert _doctor(capsys) == (0, OK_LINE)


def test_doctor_foreign_tw_file_in_our_bin_dir_is_not_ours(launchers, capsys):
    launchers.link_ours("tokenwell")
    _script(launchers.bin_dir / "tw", "#!/bin/sh\necho my-personal-tw\n")
    launchers.set_path(launchers.bin_dir)
    code, line = _doctor(capsys)
    assert code == 0  # a warning: the installer aborts on a failing doctor
    assert line.startswith("CLI launchers: tokenwell OK — but `tw` runs ")
    assert str(launchers.bin_dir / "tw") in line
    assert (f"that file in {launchers.bin_dir} was left alone — run "
            f"`{launchers.bin_dir / 'tokenwell'}`, or remove or rename it and run "
            f"`{launchers.bin_dir / 'tokenwell'} doctor` to recreate ours") in line


def test_doctor_foreign_cu_file_in_our_bin_dir_is_not_ours(launchers, capsys):
    launchers.link_ours("tokenwell", "tw")
    _script(launchers.bin_dir / "cu", "#!/bin/sh\necho my-personal-cu\n")
    launchers.set_path(launchers.bin_dir)
    code, line = _doctor(capsys)
    assert code == 0
    assert f"unrelated program named cu at {launchers.bin_dir / 'cu'}, not ours" in line
    assert "left alone" in line and "remove or rename it" in line
    assert "put " not in line and "cu code" not in line


def test_doctor_tw_symlinked_to_a_foreign_tool_is_not_ours(launchers, capsys):
    launchers.link_ours("tokenwell")
    (launchers.bin_dir / "tw").symlink_to(launchers.foreign / "tw")
    launchers.set_path(launchers.bin_dir)
    code, line = _doctor(capsys)
    assert code == 0
    assert "`tw` runs " in line and "not ours" in line
    assert "left alone" in line
    assert "OK — tokenwell and tw" not in line


def test_doctor_foreign_dir_earlier_on_path_suggests_reordering(launchers, capsys):
    launchers.link_ours("tokenwell", "tw")
    launchers.set_path(launchers.foreign, launchers.bin_dir)
    code, line = _doctor(capsys)
    assert code == 0
    assert f"`tw` runs {launchers.foreign / 'tw'}, not ours" in line
    assert f"put {launchers.bin_dir} before {launchers.foreign} on PATH" in line
    assert "left alone" not in line


def test_doctor_no_tw_of_ours_anywhere_does_not_suggest_moving_a_directory(launchers, capsys):
    (launchers.venv_bin / "tw").unlink()
    launchers.link_ours("tokenwell")
    launchers.set_path(launchers.bin_dir, launchers.foreign)
    code, line = _doctor(capsys)
    assert code == 0
    assert "not ours" in line and "before" not in line
    assert line.endswith(f"run `{launchers.bin_dir / 'tokenwell'}`")


def test_doctor_tw_elsewhere_symlinked_to_our_venv_is_ours(launchers, capsys, tmp_path):
    launchers.link_ours("tokenwell")
    other = tmp_path / "other-bin"
    other.mkdir()
    (other / "tw").symlink_to(launchers.venv_bin / "tw")
    launchers.set_path(launchers.bin_dir, other)
    assert _doctor(capsys) == (0, OK_LINE)


def test_doctor_tw_beside_tokenwell_is_ours_outside_the_install(launchers, capsys, tmp_path):
    # e.g. a pip/dev venv, or Windows' WindowsApps: both launchers together.
    other = tmp_path / "other-venv" / "bin"
    _script(other / "tokenwell")
    _script(other / "tw")
    launchers.set_path(other)
    assert _doctor(capsys) == (0, OK_LINE)


def test_doctor_keeps_the_missing_message_when_tw_is_absent(launchers, capsys):
    launchers.link_ours("tokenwell")
    launchers.set_path(launchers.bin_dir)
    code, line = _doctor(capsys)
    assert code == 1
    assert line == ("CLI launchers: tokenwell on PATH — tw missing "
                    "(ensure ~/.local/bin is on your PATH)")


def test_doctor_shadowed_tw_without_tokenwell_does_not_suggest_it(launchers, capsys):
    launchers.set_path(launchers.foreign)  # only a foreign `tw`; none of ours
    code = cli.doctor()
    lines = [ln for ln in capsys.readouterr().out.splitlines() if ln.startswith("CLI launchers:")]
    assert code == 1
    assert lines == [
        "CLI launchers: none on PATH — tokenwell missing "
        "(ensure ~/.local/bin is on your PATH)",
        f"CLI launchers: `tw` runs {launchers.foreign / 'tw'}, not ours — run `{launchers.bin_dir / 'tokenwell'}`",
    ]


def test_doctor_shadowed_launcher_hint_uses_full_launcher_path(launchers, capsys):
    launchers.link_ours("tokenwell")
    _script(launchers.foreign / "tw")
    launchers.set_path(launchers.bin_dir, launchers.foreign)
    code, line = _doctor(capsys)
    assert code == 0
    assert f"run `{launchers.bin_dir / 'tokenwell'}`" in line


def test_doctor_reports_foreign_cu_earlier_on_path(launchers, capsys):
    _script(launchers.venv_bin / "cu")
    launchers.link_ours("tokenwell", "tw", "cu")
    _script(launchers.foreign / "cu")
    launchers.set_path(launchers.foreign, launchers.bin_dir)
    code = cli.doctor()
    lines = [ln for ln in capsys.readouterr().out.splitlines()
             if ln.startswith("CLI launchers:")]
    cu_line = next(line for line in lines if "unrelated program named cu" in line)
    assert code == 0
    assert f"program named cu at {launchers.foreign / 'cu'}" in cu_line
    assert "put " in cu_line and " before " in cu_line and " on PATH" in cu_line
    assert not re.search(r"(?:use|run|launch) `?cu\b", cu_line, re.I)
