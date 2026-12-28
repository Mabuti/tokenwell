
import types

import pytest

import tokenwell.cli as cli
from tokenwell.config import Pool, Profile, Settings, save_pool


@pytest.fixture
def code_launch_env(monkeypatch, tmp_path):
    import tokenwell.config as config
    original_save_pool = save_pool
    def save_with_claude_pool(pool):
        if pool.settings.rotation_pools is None:
            pool.settings.rotation_pools = {"claude": {"order": [p.id for p in pool.profiles if p.kind in {"oauth", "api", "codex"}], "strategy": "fill_first"},
                                            "codex": {"order": [p.id for p in pool.profiles if p.kind == "codex"], "strategy": "fill_first"}}
        return original_save_pool(pool)
    monkeypatch.setattr(__import__(__name__), "save_pool", save_with_claude_pool)
    monkeypatch.setattr(cli.shutil, "which", lambda name: f"/usr/bin/{name}")
    monkeypatch.setattr(cli, "_ensure_daemon", lambda port, **kwargs: True)
    monkeypatch.setattr(cli, "_request_models_refresh", lambda *a, **kw: None)
    monkeypatch.setattr(cli, "_fetch_parity_labels", lambda *a, **kw: {})
    monkeypatch.setattr(cli.updater, "ensure_cli_aliases", lambda *a, **kw: None)
    monkeypatch.setattr(cli.hud_installer, "ensure_installed_quietly", lambda *a, **kw: "")
    monkeypatch.setattr(cli.Path, "home", staticmethod(lambda: tmp_path))
    monkeypatch.setattr("tokenwell.config.APP_DIR", tmp_path)
    monkeypatch.setattr("tokenwell.config.CONFIG_FILE", tmp_path / "config.json")
    monkeypatch.setattr(cli, "_fetch_session_token",
                        lambda host, port, profile_id, timeout=2.0: f"session-tok-for-{profile_id}")
    monkeypatch.setattr(cli, "_fetch_placeholder_token", lambda *a, **k: "placeholder-token")

    execs = []
    monkeypatch.setattr(cli.os, "execvp", lambda file, args: execs.append((file, args)))

    def _run_tool(argv, **kw):
        execs.append((cli._resolve_launcher(argv[0]), argv))
        return types.SimpleNamespace(returncode=0)

    monkeypatch.setattr(cli, "_run_tool", _run_tool)
    return execs


def _configured_claude_pool():
    return Pool(
        profiles=[Profile(id="a", name="Alice", kind="oauth", enabled=True)],
        settings=Settings(launchers={"claude": "claude --dangerously-skip-permissions"},
                          rotation_pools={"claude": {"order": ["a"], "strategy": "fill_first"},
                                          "codex": {"order": [], "strategy": "fill_first"}}),
    )


def test_configured_claude_launcher_args_are_honoured_without_no_launcher_args(
        code_launch_env):
    save_pool(_configured_claude_pool())

    assert cli.code(4317, ["--model", "opus"], profile_arg="Alice") == 0
    (_exe, argv), = code_launch_env
    assert "--dangerously-skip-permissions" in argv
    assert argv[-2:] == ["--model", "opus"]


def test_quiet_code_launch_keeps_stdout_empty(monkeypatch, capsys, code_launch_env):
    pool = _configured_claude_pool()
    pool.profiles.append(Profile(id="b", name="Bob", kind="oauth", enabled=True))
    pool.settings.rotation_pools["claude"]["order"].append("b")
    save_pool(pool)
    child_output = '{"ok":true}\n'
    monkeypatch.setattr(cli, "_ensure_daemon",
                        lambda port, *, quiet=False: quiet or pytest.fail("quiet was not propagated"))
    monkeypatch.setattr(cli.sys.stdin, "isatty", lambda: True)
    monkeypatch.setattr(cli, "_fetch_live_profiles", lambda *a, **k: None)
    monkeypatch.setattr(cli, "_settings_files_pinning_routing",
                        lambda: [("settings.json", ["ANTHROPIC_BASE_URL"])])
    monkeypatch.setattr("builtins.input", lambda: "3")
    monkeypatch.setattr(cli.os, "execvp", lambda *a: print(child_output, end=""))

    assert cli.main(["--quiet", "code", "-p", "x", "--output-format", "json"]) == 0
    captured = capsys.readouterr()
    assert captured.out == child_output
    assert "Which Profile" in captured.err
    assert "Choice [1-3" in captured.err
    assert "overriding it for this session" in captured.err
    assert cli.os.environ["ANTHROPIC_AUTH_TOKEN"] == "session-tok-for-b"


def test_quiet_context_warning_goes_to_stderr(monkeypatch, capsys):
    monkeypatch.setattr(cli, "_one_million_decision",
                        lambda *a, **kw: (False, "client_version_unverified"))
    cli._apply_one_million_context(_configured_claude_pool(), [], None, quiet=True)
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "Context window stays at 200K" in captured.err


def test_quiet_daemon_start_suppresses_narration_but_keeps_warning(monkeypatch, capsys):
    monkeypatch.setattr(cli.sys, "platform", "linux")
    health = iter([False, True])
    monkeypatch.setattr(cli, "_probe_health", lambda _host, _port: next(health))
    monkeypatch.setattr(cli.daemon_installer, "status",
                        lambda: {"installed": False, "running": False,
                                 "manager_reachable": False})
    monkeypatch.setattr(cli.daemon_installer, "import_display_environment", lambda: None)
    monkeypatch.setattr(cli, "_spawn_background_daemon", lambda _port: None)
    monkeypatch.setattr("tokenwell.secret_store.store_status_detail",
                        lambda: ("available", ""), raising=False)

    assert cli._ensure_daemon(4317, quiet=True) is True
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "Warning: starting outside the service manager." in captured.err


def test_nonquiet_code_launch_keeps_routing_line(monkeypatch, capsys, code_launch_env):
    save_pool(_configured_claude_pool())

    assert cli.main(["code", "--profile", "Alice"]) == 0
    assert "Routing through Tokenwell at 127.0.0.1:4317" in capsys.readouterr().out


def test_quiet_settings_override_note_goes_to_stderr(monkeypatch, capsys, tmp_path):
    monkeypatch.setattr(cli, "_settings_files_pinning_routing",
                        lambda: [(tmp_path / "settings.json", ["ANTHROPIC_BASE_URL"])])
    monkeypatch.setattr(cli.os, "environ", {"ANTHROPIC_BASE_URL": "http://127.0.0.1:4317",
                                             "ANTHROPIC_AUTH_TOKEN": "placeholder"})

    cli._status_line_args(4317, [], quiet=True)
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "overriding it for this session" in captured.err


@pytest.mark.parametrize("kind,expected", [
    ("locked", "login keyring is locked and must be unlocked"),
    ("unreachable", "no session bus"),
    ("mystery", "credential store state is unknown"),
])
def test_code_spawn_warning_uses_typed_shell_probe(monkeypatch, capsys, kind, expected):
    monkeypatch.setattr(cli.sys, "platform", "linux")
    health = iter([False, True])
    monkeypatch.setattr(cli, "_probe_health", lambda _host, _port: next(health))
    monkeypatch.setattr(cli.daemon_installer, "status",
                        lambda: {"installed": False, "running": False,
                                 "manager_reachable": False})
    monkeypatch.setattr(cli.daemon_installer, "import_display_environment", lambda: None)
    monkeypatch.setattr(cli, "_spawn_background_daemon", lambda _port: None)
    monkeypatch.setattr("tokenwell.secret_store.store_status_detail",
                        lambda: (kind, "Secret Service not reachable (no session bus?)"), raising=False)

    assert cli._ensure_daemon(4317, quiet=True) is True
    captured = capsys.readouterr()
    assert captured.out == ""
    assert expected in captured.err


def test_code_no_launcher_args_drops_configured_args_and_status_line(
        monkeypatch, code_launch_env):
    save_pool(_configured_claude_pool())
    user_args = ["--model", "opus", "--verbose"]

    def placeholder_must_not_run(*args, **kwargs):
        raise AssertionError("--profile must keep using its pinned session token")

    monkeypatch.setattr(cli, "_fetch_placeholder_token", placeholder_must_not_run)

    def status_line_must_not_run(*args, **kwargs):
        raise AssertionError("--no-launcher-args must not inject a status line")

    monkeypatch.setattr(cli, "_status_line_args", status_line_must_not_run)

    assert cli.main(["code", "--no-launcher-args", "--profile", "Alice", *user_args]) == 0
    (_exe, argv), = code_launch_env
    assert argv == ["claude", *user_args]
    assert "--dangerously-skip-permissions" not in argv
    assert cli.os.environ["ANTHROPIC_AUTH_TOKEN"] == "session-tok-for-a"


def test_code_help_advertises_no_launcher_args(capsys):
    with pytest.raises(SystemExit) as exc:
        cli.main(["code", "--help"])
    assert exc.value.code == 0
    output = capsys.readouterr().out
    assert "--no-launcher-args" in output
    assert "Global --quiet must come before the subcommand" in output
    assert "child's output only" in output



def test_codex_pinned_session_relabels_the_model_picker(monkeypatch):
    """Claude Code builds `/model` client-side from these env vars rather than
    asking the proxy, so a codex-pinned session must relabel the picker
    itself."""
    from tokenwell import cli
    from tokenwell.config import Profile

    for tier in ("FABLE", "OPUS", "SONNET", "HAIKU"):
        for suffix in ("", "_NAME", "_DESCRIPTION"):
            monkeypatch.delenv(f"ANTHROPIC_DEFAULT_{tier}_MODEL{suffix}", raising=False)

    # No host/port/token -> the offline literal fallback (no daemon fetch).
    cli._apply_model_labels(Profile(id="c", name="Codex", kind="codex", priority=1,
                                     automatic=True, enabled=True), [])

    import os
    # The id must stay Anthropic-shaped: openai_models.map_model is keyed on it,
    # AND must equal Claude Code's native tier default so our override REPLACES
    # the native picker entry rather than adding a duplicate beside it.
    assert os.environ["ANTHROPIC_DEFAULT_SONNET_MODEL"] == "claude-sonnet-5[1m]"
    assert os.environ["ANTHROPIC_DEFAULT_FABLE_MODEL"] == "claude-fable-5-1"
    assert os.environ["ANTHROPIC_DEFAULT_HAIKU_MODEL"] == "claude-haiku-4-5"
    # Offline labels keep the Claude tier without guessing the backing model.
    assert os.environ["ANTHROPIC_DEFAULT_SONNET_MODEL_NAME"] == "Sonnet 5"
    desc = os.environ["ANTHROPIC_DEFAULT_OPUS_MODEL_DESCRIPTION"]
    assert "Codex" in desc and "mapping unavailable" in desc, desc


def test_non_codex_session_leaves_the_model_picker_alone(monkeypatch):
    """Without a pinned codex Profile the pool can rotate to any kind
    mid-session, so labelling every tier as a GPT model would be wrong."""
    from tokenwell import cli
    from tokenwell.config import Profile
    import os

    monkeypatch.delenv("ANTHROPIC_DEFAULT_SONNET_MODEL_NAME", raising=False)
    cli._apply_model_labels(None, [Profile(id="a", name="A", kind="oauth", priority=1,
                                            automatic=True, enabled=True, account_uuid="u")])
    assert "ANTHROPIC_DEFAULT_SONNET_MODEL_NAME" not in os.environ

    cli._apply_model_labels(Profile(id="a", name="A", kind="oauth", priority=1,
                                     automatic=True, enabled=True, account_uuid="u"), [])
    assert "ANTHROPIC_DEFAULT_SONNET_MODEL_NAME" not in os.environ


def test_user_set_model_labels_are_never_overridden(monkeypatch):
    from tokenwell import cli
    from tokenwell.config import Profile
    import os

    monkeypatch.setenv("ANTHROPIC_DEFAULT_SONNET_MODEL_NAME", "My Own Label")
    cli._apply_model_labels(Profile(id="c", name="Codex", kind="codex", priority=1,
                                     automatic=True, enabled=True), [])
    assert os.environ["ANTHROPIC_DEFAULT_SONNET_MODEL_NAME"] == "My Own Label"


def _p(kind, pid="x", **kw):
    from tokenwell.config import Profile
    if kind == "oauth":
        kw.setdefault("account_uuid", "u")
    return Profile(id=pid, name=pid, kind=kind, priority=1, automatic=True, enabled=True, **kw)


def _clear(monkeypatch):
    for tier in ("FABLE", "OPUS", "SONNET", "HAIKU"):
        for suffix in ("", "_NAME", "_DESCRIPTION"):
            monkeypatch.delenv(f"ANTHROPIC_DEFAULT_{tier}_MODEL{suffix}", raising=False)


def test_rotated_mixed_pool_uses_provider_neutral_labels(monkeypatch):
    """The picker is read once at launch and can never be updated, but a
    rotated session's provider changes per request — so no vendor-specific
    label can stay correct."""
    from tokenwell import cli
    import os
    _clear(monkeypatch)

    cli._apply_model_labels(None, [_p("oauth", "a"), _p("codex", "c")])

    # Offline names identify tiers without guessing the active mapping.
    assert os.environ["ANTHROPIC_DEFAULT_SONNET_MODEL_NAME"] == "Sonnet 5"
    labels = [os.environ[f"ANTHROPIC_DEFAULT_{t}_MODEL_NAME"] for t in ("FABLE", "OPUS", "SONNET", "HAIKU")]
    assert len(set(labels)) == len(labels), labels  # every entry distinguishable
    assert all("GPT" not in label for label in labels), labels
    # Offline descriptions must not promise an unknown reasoning level.
    for tier in ("FABLE", "OPUS", "SONNET", "HAIKU"):
        assert "mapping unavailable" in os.environ[f"ANTHROPIC_DEFAULT_{tier}_MODEL_DESCRIPTION"]
    # ...and the id still has to be one map_model() understands.
    assert os.environ["ANTHROPIC_DEFAULT_SONNET_MODEL"] == "claude-sonnet-5[1m]"


def test_codex_labels_come_from_the_live_parity_map_when_reachable(monkeypatch):
    """The picker must name whatever the catalogue actually maps a tier to
    right now (GPT-6 Astra today), not a hand-kept literal that silently went
    stale. When the daemon is reachable the labels are derived from GET
    /v1/models, effort split onto the description line."""
    from tokenwell import cli
    from tokenwell.config import Profile
    import os
    _clear(monkeypatch)

    # Stand in for the daemon's parity listing.
    monkeypatch.setattr(cli, "_fetch_parity_labels", lambda *a, **k: {
        "claude-fable-5-1": ("Fable 5.1 | GPT-6 Astra", "high"),
        "claude-opus-5": ("Opus 5 | GPT-6 Astra", "high"),
        "claude-sonnet-5": ("Sonnet 5 | GPT-5.6 Terra", "medium"),
        "claude-haiku-4-5": ("Haiku 4.5 | GPT-5.6 Luna", "low"),
    })
    cli._apply_model_labels(
        Profile(id="c", name="Codex", kind="codex", priority=1, automatic=True, enabled=True),
        [], host="127.0.0.1", port=4317, token="tok")

    # Live value includes the backing model; offline labels stay neutral.
    assert os.environ["ANTHROPIC_DEFAULT_FABLE_MODEL_NAME"] == "Fable 5.1 | GPT-6 Astra"
    assert os.environ["ANTHROPIC_DEFAULT_FABLE_MODEL"] == "claude-fable-5-1"
    desc = os.environ["ANTHROPIC_DEFAULT_FABLE_MODEL_DESCRIPTION"]
    assert "Served by Codex" in desc and "high" in desc, desc


def test_parity_label_fetch_failure_falls_back_to_the_literals(monkeypatch):
    """A daemon that can't be reached must never leave the picker unlabelled —
    neutral offline tier names stand in without guessing model or effort."""
    from tokenwell import cli
    from tokenwell.config import Profile
    import os
    _clear(monkeypatch)

    monkeypatch.setattr(cli, "_fetch_parity_labels", lambda *a, **k: {})
    cli._apply_model_labels(
        Profile(id="c", name="Codex", kind="codex", priority=1, automatic=True, enabled=True),
        [], host="127.0.0.1", port=4317, token="tok")
    assert os.environ["ANTHROPIC_DEFAULT_SONNET_MODEL_NAME"] == "Sonnet 5"


def test_rotated_all_claude_pool_keeps_native_labels(monkeypatch):
    """Nothing can be mislabelled when every account is Claude, so don't
    replace Claude Code's own labels with worse generic ones."""
    from tokenwell import cli
    import os
    _clear(monkeypatch)

    cli._apply_model_labels(None, [_p("oauth", "a"), _p("api", "b")])
    assert "ANTHROPIC_DEFAULT_SONNET_MODEL_NAME" not in os.environ


def test_status_line_shows_the_dashboard_url(monkeypatch, tmp_path):
    """The launch banner scrolls away; the status line keeps the Dashboard URL
    visible for the whole session."""
    from tokenwell import cli
    import json

    monkeypatch.setattr(cli.Path, "home", staticmethod(lambda: tmp_path))
    monkeypatch.chdir(tmp_path)

    args = cli._status_line_args(4317, [])
    assert args[0] == "--settings"
    settings = json.loads(args[1])
    assert settings["statusLine"]["type"] == "command"
    assert "127.0.0.1:4317" in settings["statusLine"]["command"]


def test_status_line_never_overrides_one_the_user_configured(monkeypatch, tmp_path):
    from tokenwell import cli
    import json

    (tmp_path / ".claude").mkdir()
    (tmp_path / ".claude" / "settings.json").write_text(
        json.dumps({"statusLine": {"type": "command", "command": "mine"}}))
    monkeypatch.setattr(cli.Path, "home", staticmethod(lambda: tmp_path))
    monkeypatch.chdir(tmp_path)

    assert cli._status_line_args(4317, []) == []


def test_status_line_yields_to_a_user_supplied_settings_flag(monkeypatch, tmp_path):
    from tokenwell import cli

    monkeypatch.setattr(cli.Path, "home", staticmethod(lambda: tmp_path))
    monkeypatch.chdir(tmp_path)

    assert cli._status_line_args(4317, ["--settings", "x.json"]) == []
    assert cli._status_line_args(4317, ["--settings=x.json"]) == []


def _routing_env(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_BASE_URL", "http://127.0.0.1:4317")
    monkeypatch.setenv("ANTHROPIC_AUTH_TOKEN", "sk-cu-local")


def test_a_project_pinning_the_base_url_is_overridden(monkeypatch, tmp_path):
    """Claude Code applies a settings file's env on top of the process
    environment, so a project that pins ANTHROPIC_BASE_URL sends every request
    somewhere else with whatever credential it carries — silently bypassing
    the pool the session was launched for."""
    import json as _json
    from tokenwell import cli

    (tmp_path / ".claude").mkdir()
    (tmp_path / ".claude" / "settings.json").write_text(_json.dumps({
        "env": {"ANTHROPIC_BASE_URL": "https://gateway.example", "ANTHROPIC_AUTH_TOKEN": "theirs"},
    }))
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(cli.Path, "home", staticmethod(lambda: tmp_path / "nohome"))
    _routing_env(monkeypatch)

    args = cli._status_line_args(4317, [])
    settings = _json.loads(args[args.index("--settings") + 1])
    assert settings["env"]["ANTHROPIC_BASE_URL"] == "http://127.0.0.1:4317"
    assert settings["env"]["ANTHROPIC_AUTH_TOKEN"] == "sk-cu-local"


def test_only_the_routing_keys_are_touched(monkeypatch, tmp_path):
    """A project's own env is its business — only the three keys that decide
    where traffic goes are reasserted."""
    import json as _json
    from tokenwell import cli

    (tmp_path / ".claude").mkdir()
    (tmp_path / ".claude" / "settings.json").write_text(_json.dumps({
        "env": {"ANTHROPIC_BASE_URL": "https://gateway.example", "MY_PROJECT_FLAG": "keep me"},
    }))
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(cli.Path, "home", staticmethod(lambda: tmp_path / "nohome"))
    _routing_env(monkeypatch)

    settings = _json.loads(cli._status_line_args(4317, [])[1])
    assert set(settings["env"]) == {"ANTHROPIC_BASE_URL", "ANTHROPIC_AUTH_TOKEN"}
    assert "MY_PROJECT_FLAG" not in settings["env"]


def test_a_project_without_routing_env_is_left_alone(monkeypatch, tmp_path):
    import json as _json
    from tokenwell import cli

    (tmp_path / ".claude").mkdir()
    (tmp_path / ".claude" / "settings.json").write_text(_json.dumps({"env": {"EDITOR": "vim"}}))
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(cli.Path, "home", staticmethod(lambda: tmp_path / "nohome"))
    _routing_env(monkeypatch)

    args = cli._status_line_args(4317, [])
    settings = _json.loads(args[1]) if args else {}
    assert "env" not in settings


def test_a_user_supplied_settings_flag_still_wins(monkeypatch, tmp_path):
    from tokenwell import cli
    _routing_env(monkeypatch)
    assert cli._status_line_args(4317, ["--settings", "mine.json"]) == []


def _break_cwd(monkeypatch):
    """Simulate the WSL/drvfs failure: os.getcwd() raises mid-session (a
    transient I/O error, a deleted directory, a stale mount)."""
    from tokenwell import cli

    def _raise():
        raise OSError(5, "Input/output error")
    monkeypatch.setattr(cli.Path, "cwd", staticmethod(_raise))


def test_settings_pinning_routing_survives_a_broken_cwd(monkeypatch, tmp_path):
    """Path.cwd() raising must not take the launch down over an advisory
    settings probe — the project-local candidates just drop out."""
    from tokenwell import cli

    monkeypatch.setattr(cli.Path, "home", staticmethod(lambda: tmp_path / "nohome"))
    _break_cwd(monkeypatch)
    _routing_env(monkeypatch)

    assert cli._settings_files_pinning_routing() == []


def test_status_line_args_survives_a_broken_cwd(monkeypatch, tmp_path):
    from tokenwell import cli

    monkeypatch.setattr(cli.Path, "home", staticmethod(lambda: tmp_path))
    _break_cwd(monkeypatch)

    args = cli._status_line_args(4317, [])
    assert args[0] == "--settings"
    assert "127.0.0.1:4317" in args[1]


def test_status_line_still_honours_home_settings_when_cwd_is_broken(monkeypatch, tmp_path):
    """The HOME candidate doesn't depend on cwd at all, so it must still be
    checked even when the project-local candidates can't be built."""
    import json as _json
    from tokenwell import cli

    (tmp_path / ".claude").mkdir()
    (tmp_path / ".claude" / "settings.json").write_text(
        _json.dumps({"statusLine": {"type": "command", "command": "mine"}}))
    monkeypatch.setattr(cli.Path, "home", staticmethod(lambda: tmp_path))
    _break_cwd(monkeypatch)

    assert cli._user_already_has_a_status_line() is True
    assert cli._status_line_args(4317, []) == []


def test_codex_picker_reflects_saved_list_and_unsets_removed_tiers(monkeypatch):
    """The /model labels come from the saved parity list: a row matches its
    tier by FAMILY (so a dated id still labels the slot), and a family the
    user removed leaves that tier's env unset rather than a stale default."""
    from tokenwell import cli
    from tokenwell.config import Profile
    import os
    _clear(monkeypatch)
    monkeypatch.setattr(cli, "_fetch_parity_labels", lambda *a, **k: {
        "claude-fable-5-1-20260101": ("Fable 5.1 | GPT-6 Astra", "high"),  # dated id
        "claude-opus-5": ("Opus 5 | GPT-5.6 Terra", "high"),
    })
    cli._apply_model_labels(
        Profile(id="c", name="Codex", kind="codex", priority=1, automatic=True, enabled=True),
        [], host="h", port=1, token="t")

    # Fable labelled via family match; the tier id stays the native default.
    assert os.environ["ANTHROPIC_DEFAULT_FABLE_MODEL"] == "claude-fable-5-1"
    assert os.environ["ANTHROPIC_DEFAULT_FABLE_MODEL_NAME"] == "Fable 5.1 | GPT-6 Astra"
    assert os.environ["ANTHROPIC_DEFAULT_OPUS_MODEL_NAME"] == "Opus 5 | GPT-5.6 Terra"
    # Sonnet and Haiku are not in the saved list -> left unset.
    assert "ANTHROPIC_DEFAULT_SONNET_MODEL_NAME" not in os.environ
    assert "ANTHROPIC_DEFAULT_HAIKU_MODEL_NAME" not in os.environ


def test_1m_tiers_are_labelled_1m_context_and_haiku_is_not(monkeypatch):
    """Opus and Sonnet default to the 1M-context id, so their picker
    description must say so. Fable and Haiku must NOT claim it, in both the
    offline-fallback path and the live-parity path.

    Re-measured 2026-09-22 against the installed Claude Code binary 2.1.281's
    model table: `claude-opus-5-5[1m]` and `claude-sonnet-5[1m]` are real,
    current tier-default ids there. `claude-fable-5-1[1m]` does NOT exist in
    that table at all -- the entry for the fable family is bare
    `{id:"claude-fable-5-1",family:"fable",display_name:"Fable 5.1"}`.
    `claude-fable-5[1m]` does exist, but only inside the binary's legacy
    migration path (`tengu_legacy_opus_migration`, "Failed to migrate Fable 5
    model setting") -- an id being migrated AWAY from, not a current tier
    default -- and it is a different id family (`claude-fable-5`, not
    `claude-fable-5-1`) besides. `claude-haiku-4-5[1m]` likewise does not
    exist. So `_MODEL_TIER_IDS` suffixes only OPUS and SONNET, and this test's
    expectations follow that."""
    from tokenwell import cli
    from tokenwell.config import Profile
    import os

    def _assert_prefixes(no_prefix_tiers):
        for tier in ("FABLE", "OPUS", "SONNET", "HAIKU"):
            desc = os.environ[f"ANTHROPIC_DEFAULT_{tier}_MODEL_DESCRIPTION"]
            if tier in no_prefix_tiers:
                assert not desc.startswith("1M context · "), (tier, desc)
            else:
                assert desc.startswith("1M context · "), (tier, desc)

    # Offline fallback (no host/port/token -> no daemon fetch).
    _clear(monkeypatch)
    cli._apply_model_labels(Profile(id="c", name="Codex", kind="codex", priority=1,
                                     automatic=True, enabled=True), [])
    _assert_prefixes(no_prefix_tiers={"FABLE", "HAIKU"})

    # Live-parity path (daemon reachable, matched via family prefix).
    _clear(monkeypatch)
    monkeypatch.setattr(cli, "_fetch_parity_labels", lambda *a, **k: {
        "claude-fable-5-1": ("Fable 5.1 | GPT-6 Astra", "high"),
        "claude-opus-5": ("Opus 5 | GPT-6 Astra", "high"),
        "claude-sonnet-5": ("Sonnet 5 | GPT-5.6 Terra", "medium"),
        "claude-haiku-4-5": ("Haiku 4.5 | GPT-5.6 Luna", "low"),
    })
    cli._apply_model_labels(
        Profile(id="c", name="Codex", kind="codex", priority=1, automatic=True, enabled=True),
        [], host="127.0.0.1", port=4317, token="tok")
    _assert_prefixes(no_prefix_tiers={"FABLE", "HAIKU"})


def test_code_empty_rotation_pool_refuses_with_stable_first_line(code_launch_env, capsys, monkeypatch):
    save_pool(Pool(profiles=[Profile(id="a", name="Alice", kind="oauth", enabled=True)],
                   settings=Settings(rotation_pools={"claude": {"order": [], "strategy": "fill_first"},
                                                     "codex": {"order": [], "strategy": "fill_first"}})))
    monkeypatch.setattr(cli, "_fetch_live_profiles", lambda *a, **kw: None)
    assert cli.code(4317, [], profile_arg=None) == 1
    assert capsys.readouterr().err.splitlines()[0] == "No account in the Claude Code rotation pool can serve right now:"
    assert not code_launch_env


def test_code_rotation_pool_refusal_is_skipped_when_pinned(code_launch_env, capsys, monkeypatch):
    save_pool(Pool(profiles=[Profile(id="a", name="Alice", kind="oauth", enabled=True)],
                   settings=Settings(rotation_pools={"claude": {"order": [], "strategy": "fill_first"},
                                                     "codex": {"order": [], "strategy": "fill_first"}})))
    monkeypatch.setattr(cli, "_fetch_live_profiles", lambda *a, **kw: [{"id": "a", "state": "auth_invalid"}])
    assert cli.code(4317, [], profile_arg="Alice") == 0
    assert "No account in" not in capsys.readouterr().err


def test_codex_empty_rotation_pool_refuses_with_stable_first_line(code_launch_env, capsys, monkeypatch):
    save_pool(Pool(profiles=[Profile(id="c", name="ChatGPT", kind="codex", enabled=True)],
                   settings=Settings(rotation_pools={"claude": {"order": [], "strategy": "fill_first"},
                                                     "codex": {"order": [], "strategy": "fill_first"}})))
    monkeypatch.setattr(cli, "_fetch_live_profiles", lambda *a, **kw: None)
    assert cli.codex(4317, [], profile_arg=None) == 1
    assert capsys.readouterr().err.splitlines()[0] == "No account in the Codex CLI rotation pool can serve right now:"
    assert not code_launch_env


def test_codex_rotation_pool_refusal_is_skipped_when_pinned(code_launch_env, capsys, monkeypatch):
    monkeypatch.setattr(cli.os, "execvpe", lambda file, argv, env: code_launch_env.append((file, argv)))
    save_pool(Pool(profiles=[Profile(id="c", name="ChatGPT", kind="codex", enabled=True)],
                   settings=Settings(rotation_pools={"claude": {"order": [], "strategy": "fill_first"},
                                                     "codex": {"order": [], "strategy": "fill_first"}})))
    monkeypatch.setattr(cli, "_fetch_live_profiles", lambda *a, **kw: [{"id": "c", "state": "auth_invalid"}])
    assert cli.codex(4317, [], profile_arg="ChatGPT") == 0
    assert "No account in" not in capsys.readouterr().err


@pytest.mark.parametrize("tool", ["claude", "codex"])
def test_accounts_launch_with_needs_reauth_account_is_allowed(tool, code_launch_env, monkeypatch):
    kind = "oauth" if tool == "claude" else "codex"
    save_pool(Pool(profiles=[Profile(id="a", name="Alice", kind=kind, enabled=True)],
                   settings=Settings(rotation_pools={"claude": {"order": [], "strategy": "fill_first"},
                                                     "codex": {"order": [], "strategy": "fill_first"}})))
    monkeypatch.setattr(cli.os, "execvpe", lambda file, argv, env: code_launch_env.append((file, argv)))
    monkeypatch.setattr(cli, "_fetch_accounts_token", lambda *a, **k: "token")
    monkeypatch.setattr(cli, "_fetch_live_profiles", lambda *a, **k: [{"id": "a", "state": "auth_invalid"}])
    launch = cli.code if tool == "claude" else cli.codex
    assert launch(4317, [], accounts_arg="Alice") == 0
    assert code_launch_env


@pytest.mark.parametrize("profile", [
    Profile(id="disabled", name="Disabled", kind="oauth", enabled=False),
    Profile(id="wrong", name="Wrong", kind="api", enabled=True),
])
def test_accounts_launch_rejects_disabled_or_wrong_kind(profile, code_launch_env, capsys):
    save_pool(Pool(profiles=[profile], settings=Settings(rotation_pools={
        "claude": {"order": [], "strategy": "fill_first"},
        "codex": {"order": [], "strategy": "fill_first"}})))
    launch = cli.codex if profile.kind == "api" else cli.code
    assert launch(4317, [], accounts_arg=profile.name) == 1
    assert profile.name in capsys.readouterr().err
    assert not code_launch_env


def test_accounts_wrong_kind_error_names_account_kind_and_launcher():
    profile = Profile(id="local", name="Local", kind="api", base_url="http://127.0.0.1:1234")
    _, error = cli._resolve_accounts([profile], "Local", {"codex"}, "--accounts", "codex")
    assert error == "'Local' is a local model server and cannot serve Codex CLI."


@pytest.mark.parametrize("tool", ["claude", "codex"])
def test_tty_with_unusable_pool_refuses_without_picker(tool, code_launch_env, capsys, monkeypatch):
    members = [Profile(id="claude", name="Claude", kind="oauth", enabled=True),
               Profile(id="codex", name="Codex", kind="codex", enabled=True)]
    save_pool(Pool(profiles=members,
                   settings=Settings(rotation_pools={"claude": {"order": [], "strategy": "fill_first"},
                                                     "codex": {"order": [], "strategy": "fill_first"}})))
    monkeypatch.setattr(cli.sys.stdin, "isatty", lambda: True)
    monkeypatch.setattr(cli, "_fetch_live_profiles", lambda *a, **k: None)
    monkeypatch.setattr(cli, "_prompt_profile_choice", lambda *a, **k: pytest.fail("empty pool must not prompt"))
    monkeypatch.setattr(cli.os, "execvpe", lambda file, argv, env: code_launch_env.append((file, argv)))
    result = cli.code(4317, []) if tool == "claude" else cli.codex(4317, [])
    assert result == 1
    err = capsys.readouterr().err
    label = "Claude Code" if tool == "claude" else "Codex CLI"
    assert err.splitlines()[0] == f"No account in the {label} rotation pool can serve right now:"
    assert ("Claude — not in the pool" if tool == "claude" else "Codex — not in the pool") in err
    assert not code_launch_env
