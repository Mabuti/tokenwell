"""Command-shape tests only.

These lock in what commands get run; they do not exercise a real Secret
Service provider or prove `secret-tool`'s behavior. See
linux_secretservice.py's module docstring.
"""

from unittest.mock import MagicMock, patch

import pytest

from tokenwell.secret_store import CredentialNotFoundError
from tokenwell.secret_store import linux_secretservice as backend


def _ok(stdout="", returncode=0):
    return MagicMock(returncode=returncode, stdout=stdout, stderr="")


def test_set_token_calls_secret_tool_store_with_token_on_stdin():
    with patch.object(backend.shutil, "which", return_value="/usr/bin/secret-tool"), \
         patch.object(backend.subprocess, "run", return_value=_ok()) as mock_run:
        backend.set_token("profile-1", "secret-token")

    args, kwargs = mock_run.call_args
    cmd = args[0]
    assert cmd[:2] == ["secret-tool", "store"]
    assert "service" in cmd and "tokenwell.oauth" in cmd
    assert "account" in cmd and "profile-1" in cmd
    assert kwargs["input"] == "secret-token"
    assert kwargs["timeout"] == 120


def test_get_token_calls_secret_tool_lookup_and_strips_output():
    with patch.dict("os.environ", {"DISPLAY": "", "WAYLAND_DISPLAY": ""}, clear=True), \
         patch.object(backend.shutil, "which", return_value="/usr/bin/secret-tool"), \
         patch.object(backend.subprocess, "run", return_value=_ok(stdout="secret-token\n")) as mock_run:
        result = backend.get_token("profile-1")

    assert result == "secret-token"
    args = mock_run.call_args.args[0]
    assert args == ["secret-tool", "lookup", "service", "tokenwell.oauth", "account", "profile-1"]
    assert mock_run.call_args.kwargs["timeout"] == 5


@pytest.mark.parametrize(("env", "expected"), [({"DISPLAY": ":0"}, 30),
                                                  ({"WAYLAND_DISPLAY": "wayland-0"}, 30),
                                                  ({"DISPLAY": "", "WAYLAND_DISPLAY": ""}, 5)])
def test_lookup_timeout_depends_on_display(env, expected):
    with patch.dict("os.environ", env, clear=True), \
         patch.object(backend.shutil, "which", return_value="/usr/bin/secret-tool"), \
         patch.object(backend.subprocess, "run", return_value=_ok(stdout="token")) as run:
        backend.get_token("profile-1")
    assert run.call_args.kwargs["timeout"] == expected


def test_get_token_raises_when_lookup_fails():
    with patch.dict("os.environ", {"DISPLAY": "", "WAYLAND_DISPLAY": ""}), \
         patch.object(backend.shutil, "which", return_value="/usr/bin/secret-tool"), \
         patch.object(backend.subprocess, "run", return_value=_ok(stdout="", returncode=1)):
        with pytest.raises(CredentialNotFoundError):
            backend.get_token("profile-1")


def test_get_token_raises_store_error_for_dbus_stderr_on_either_lookup():
    for failed_lookup in (0, 1):
        responses = [_ok(returncode=1), _ok(returncode=1)]
        responses[failed_lookup].stderr = "Error connecting: No such file or directory"
        with patch.dict("os.environ", {"DISPLAY": "", "WAYLAND_DISPLAY": ""}), \
             patch.object(backend.shutil, "which", return_value="/usr/bin/secret-tool"), \
             patch.object(backend.subprocess, "run", side_effect=responses):
            with pytest.raises(backend.SecretStoreError, match="Error connecting"):
                backend.get_token("profile-1")


def test_get_token_treats_cannot_autolaunch_as_store_error():
    response = _ok(returncode=1)
    response.stderr = "Cannot autolaunch D-Bus without X11 $DISPLAY"
    with patch.object(backend.shutil, "which", return_value="/usr/bin/secret-tool"), \
         patch.object(backend.subprocess, "run", return_value=response):
        with pytest.raises(backend.SecretStoreError, match="Cannot autolaunch D-Bus"):
            backend.get_token("profile-1")


def test_get_token_warning_only_on_new_lookup_still_migrates_legacy():
    responses = [_ok(returncode=1), _ok(stdout="legacy-token\n"), _ok(),
                 _ok(stdout="legacy-token\n"), _ok()]
    responses[0].stderr = "(process:1): GLib-GIO-WARNING **: warning only"
    with patch.object(backend.shutil, "which", return_value="/usr/bin/secret-tool"), \
         patch.object(backend.subprocess, "run", side_effect=responses) as run:
        assert backend.get_token("profile-1") == "legacy-token"
    assert [call.args[0][1] for call in run.call_args_list] == ["lookup", "lookup", "store", "lookup", "clear"]


def test_secret_tool_timeout_is_store_error():
    import subprocess
    with patch.dict("os.environ", {"DISPLAY": "", "WAYLAND_DISPLAY": ""}, clear=True), \
         patch.object(backend.shutil, "which", return_value="/usr/bin/secret-tool"), \
         patch.object(backend.subprocess, "run", side_effect=subprocess.TimeoutExpired("secret-tool", 5)) as run:
        with pytest.raises(backend.SecretStoreError, match="keyring locked"):
            backend.get_token("profile-1")
    assert run.call_args.kwargs["timeout"] == 5


def test_get_token_plain_misses_on_both_services_remain_not_found():
    with patch.object(backend.shutil, "which", return_value="/usr/bin/secret-tool"), \
         patch.object(backend.subprocess, "run", side_effect=[_ok(returncode=1), _ok(returncode=1)]):
        with pytest.raises(CredentialNotFoundError):
            backend.get_token("profile-1")


def test_availability_probe_treats_empty_miss_as_available_without_writing():
    with patch.object(backend.shutil, "which", side_effect=lambda name: None if name == "gdbus" else "/usr/bin/secret-tool"), \
         patch.object(backend.subprocess, "run", return_value=_ok(returncode=1)) as run:
        assert backend.store_status() == (True, "available")
    assert run.call_args.args[0] == ["secret-tool", "lookup", "service",
                                    "tokenwell.availability-probe", "account", "probe"]
    assert run.call_args.kwargs["timeout"] == 3


def test_availability_probe_reports_timeout_and_missing_tool():
    import subprocess
    with patch.object(backend.shutil, "which", return_value="/usr/bin/secret-tool"), \
         patch.object(backend.subprocess, "run", side_effect=subprocess.TimeoutExpired("secret-tool", 3)):
        assert backend.store_status()[0] is False
    with patch.object(backend.shutil, "which", return_value=None):
        assert backend.store_status() == (False, "secret-tool not installed")


@pytest.mark.parametrize(("stdout", "stderr", "returncode", "expected"), [
    ("(true,)", "", 0, (False, "login keyring is locked")),
    ("(false,)", "", 0, (True, "available")),
    ("", "Cannot autolaunch D-Bus", 1, (False, "Cannot autolaunch D-Bus")),
])
def test_dbus_probe_lock_state(stdout, stderr, returncode, expected):
    with patch.object(backend.shutil, "which", side_effect=lambda name: "/usr/bin/" + name), \
         patch.object(backend.subprocess, "run", return_value=_ok(stdout=stdout, returncode=returncode)) as run:
        run.return_value.stderr = stderr
        assert backend.store_status() == expected
    assert run.call_args.args[0][0] == "/usr/bin/gdbus"
    assert run.call_args.kwargs["timeout"] == 3


def test_dbus_probe_falls_back_to_secret_tool_when_gdbus_missing():
    with patch.object(backend.shutil, "which", side_effect=lambda name: None if name == "gdbus" else "/usr/bin/secret-tool"), \
         patch.object(backend.subprocess, "run", return_value=_ok(returncode=1)) as run:
        assert backend.store_status() == (True, "available")
    assert run.call_args.args[0][0] == "secret-tool"


def test_dbus_probe_missing_default_alias_falls_back_to_secret_tool():
    alias_error = _ok(returncode=1)
    alias_error.stderr = "org.freedesktop.DBus.Error.UnknownObject: no default collection"
    with patch.object(backend.shutil, "which", side_effect=lambda name: "/usr/bin/" + name), \
         patch.object(backend.subprocess, "run", side_effect=[
             alias_error, _ok(returncode=1),
         ]) as run:
        assert backend.store_status() == (True, "available")
    assert run.call_count == 2
    assert run.call_args_list[1].args[0][0] == "secret-tool"


def test_missing_secret_tool_raises_clear_error_not_a_crash():
    with patch.object(backend.shutil, "which", return_value=None):
        with pytest.raises(backend.SecretStoreError, match="secret-tool"):
            backend.set_token("profile-1", "secret-token")


def test_delete_token_is_a_noop_when_secret_tool_missing():
    with patch.object(backend.shutil, "which", return_value=None), \
         patch.object(backend.subprocess, "run") as mock_run:
        backend.delete_token("profile-1")  # must not raise
    mock_run.assert_not_called()


def test_has_token_false_on_any_failure():
    with patch.object(backend.shutil, "which", return_value="/usr/bin/secret-tool"), \
         patch.object(backend.subprocess, "run", return_value=_ok(returncode=1)):
        assert backend.has_token("profile-1") is False


def test_legacy_secret_is_rewritten_verified_and_old_entry_deleted():
    responses = [
        _ok(returncode=1),             # new lookup misses
        _ok(stdout="legacy-token\n"), # old lookup
        _ok(),                         # store new
        _ok(stdout="legacy-token\n"), # read-back new
        _ok(),                         # clear old
    ]
    with patch.object(backend.shutil, "which", return_value="/usr/bin/secret-tool"), \
         patch.object(backend.subprocess, "run", side_effect=responses) as mock_run:
        assert backend.get_token("profile-1") == "legacy-token"
    commands = [call.args[0] for call in mock_run.call_args_list]
    assert commands[0][3] == "tokenwell.oauth"
    assert commands[1][3] == "claude-unlimited.oauth"
    assert commands[-1][1] == "clear"
    assert commands[-1][3] == "claude-unlimited.oauth"


def test_failed_legacy_secret_write_keeps_old_entry():
    responses = [_ok(returncode=1), _ok(stdout="legacy-token\n"), _ok(returncode=1)]
    with patch.object(backend.shutil, "which", return_value="/usr/bin/secret-tool"), \
         patch.object(backend.subprocess, "run", side_effect=responses) as mock_run:
        assert backend.get_token("profile-1") == "legacy-token"
    assert not any(call.args[0][1] == "clear" for call in mock_run.call_args_list)


def test_failed_legacy_secret_verify_keeps_old_entry():
    responses = [
        _ok(returncode=1), _ok(stdout="legacy-token\n"), _ok(), _ok(stdout="different\n"),
        _ok(returncode=1), _ok(returncode=1), _ok(), _ok(returncode=1),
    ]
    with patch.object(backend.shutil, "which", return_value="/usr/bin/secret-tool"), \
         patch.object(backend.subprocess, "run", side_effect=responses) as mock_run:
        assert backend.get_token("profile-1") == "legacy-token"
    clear_calls = [call.args[0] for call in mock_run.call_args_list if call.args[0][1] == "clear"]
    assert clear_calls == [
        ["secret-tool", "clear", "service", "tokenwell.oauth", "account", "profile-1"],
        ["secret-tool", "clear", "service", "tokenwell.oauth", "account", "profile-1"],
    ]


def test_failed_verify_clears_new_entry_so_second_read_uses_legacy():
    state = {"new": False, "legacy": True}

    def run(command, **kwargs):
        if command[1] == "lookup":
            service = command[3]
            if service == backend.SERVICE and state["new"]:
                return _ok(stdout="wrong-token\n")
            if service == backend.LEGACY_SERVICE and state["legacy"]:
                return _ok(stdout="legacy-token\n")
            return _ok(returncode=1)
        if command[1] == "store":
            state["new"] = True
        elif command[1] == "clear":
            state["new"] = False
            if command[3] == backend.LEGACY_SERVICE:
                state["legacy"] = False
        return _ok()

    with patch.object(backend.shutil, "which", return_value="/usr/bin/secret-tool"), \
         patch.object(backend.subprocess, "run", side_effect=run):
        assert backend.get_token("profile-1") == "legacy-token"
        state["legacy"] = True
        assert backend.get_token("profile-1") == "legacy-token"
    assert state["new"] is False


def test_secret_tool_probe_classifies_connection_stderr_as_unreachable():
    for stderr in ("Cannot autolaunch D-Bus", "Could not connect", "unexpected provider failure"):
        response = _ok(returncode=1)
        response.stderr = stderr
        with patch.object(backend.shutil, "which", side_effect=lambda name: None if name == "gdbus" else "/usr/bin/secret-tool"), \
             patch.object(backend.subprocess, "run", return_value=response):
            assert backend.store_status() == (False, stderr)
