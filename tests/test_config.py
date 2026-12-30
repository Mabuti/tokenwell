import json
import threading
import pytest

from tokenwell.config import (
    Pool, Profile, Settings, save_pool, load_pool, DEFAULT_SWITCH_THRESHOLD, CONFIG_FILE, _default_port,
)


def test_resolve_install_port_uses_legacy_systemd_unit_when_settings_port_missing(tmp_path, monkeypatch):
    import tokenwell.config as config
    monkeypatch.setattr(config, "CONFIG_FILE", tmp_path / "config.json")
    monkeypatch.setattr(config.Path, "home", lambda: tmp_path)
    monkeypatch.setattr(config.sys, "platform", "linux")
    monkeypatch.setattr(config.os, "name", "posix")
    (tmp_path / ".config/systemd/user").mkdir(parents=True)
    (tmp_path / ".config/systemd/user/claude-unlimited.service").write_text(
        "ExecStart=/usr/bin/python -m tokenwell start --port 5123", encoding="utf-8"
    )
    monkeypatch.delenv("TOKENWELL_PORT", raising=False)
    monkeypatch.delenv("CLAUDE_UNLIMITED_PORT", raising=False)
    assert config.resolve_install_port() == 5123


def test_resolve_install_port_uses_legacy_windows_launcher_and_task(tmp_path, monkeypatch):
    import tokenwell.config as config
    monkeypatch.setattr(config, "CONFIG_FILE", tmp_path / "config.json")
    monkeypatch.setattr(config.Path, "home", lambda: tmp_path)
    monkeypatch.setattr(config.os, "name", "nt")
    monkeypatch.delenv("TOKENWELL_PORT", raising=False)
    monkeypatch.delenv("CLAUDE_UNLIMITED_PORT", raising=False)
    legacy_dir = tmp_path / ".claude-unlimited"
    legacy_dir.mkdir()
    (legacy_dir / "daemon_launcher.cmd").write_text("python -m tokenwell start --port 5234", encoding="utf-8")
    assert config.resolve_install_port() == 5234


def test_resolve_install_port_reads_legacy_windows_task_xml(tmp_path, monkeypatch):
    import subprocess
    import tokenwell.config as config
    monkeypatch.setattr(config, "CONFIG_FILE", tmp_path / "config.json")
    monkeypatch.setattr(config.Path, "home", lambda: tmp_path)
    monkeypatch.setattr(config.os, "name", "nt")
    monkeypatch.delenv("TOKENWELL_PORT", raising=False)
    monkeypatch.delenv("CLAUDE_UNLIMITED_PORT", raising=False)
    def fake_run(*args, **kwargs):
        return subprocess.CompletedProcess(args[0], 0, stdout="<Arguments>python -m tokenwell start --port 5235</Arguments>", stderr="")
    monkeypatch.setattr(subprocess, "run", fake_run)
    assert config.resolve_install_port() == 5235


def test_resolve_install_port_uses_legacy_launchd_program_arguments(tmp_path, monkeypatch):
    import plistlib
    import tokenwell.config as config
    monkeypatch.setattr(config, "CONFIG_FILE", tmp_path / "config.json")
    monkeypatch.setattr(config.Path, "home", lambda: tmp_path)
    monkeypatch.setattr(config.os, "name", "posix")
    monkeypatch.setattr(config.sys, "platform", "darwin")
    monkeypatch.delenv("TOKENWELL_PORT", raising=False)
    monkeypatch.delenv("CLAUDE_UNLIMITED_PORT", raising=False)
    agents = tmp_path / "Library/LaunchAgents"
    agents.mkdir(parents=True)
    (agents / "com.claude-unlimited.daemon.plist").write_bytes(plistlib.dumps({
        "ProgramArguments": ["python", "-m", "tokenwell", "start", "--port", "5345"]
    }))
    assert config.resolve_install_port() == 5345


def test_resolve_install_port_precedence_and_invalid_legacy_values(tmp_path, monkeypatch):
    import tokenwell.config as config
    monkeypatch.setattr(config, "CONFIG_FILE", tmp_path / "config.json")
    monkeypatch.setattr(config.Path, "home", lambda: tmp_path)
    monkeypatch.setattr(config.sys, "platform", "linux")
    monkeypatch.setattr(config.os, "name", "posix")
    (tmp_path / ".config/systemd/user").mkdir(parents=True)
    (tmp_path / ".config/systemd/user/claude-unlimited.service").write_text(
        "ExecStart=tokenwell start --port 6004", encoding="utf-8"
    )
    monkeypatch.delenv("TOKENWELL_PORT", raising=False)
    monkeypatch.setenv("CLAUDE_UNLIMITED_PORT", "6001")
    assert config.resolve_install_port() == 6001
    monkeypatch.setenv("TOKENWELL_PORT", "6002")
    assert config.resolve_install_port() == 6002
    monkeypatch.delenv("TOKENWELL_PORT")
    monkeypatch.delenv("CLAUDE_UNLIMITED_PORT")
    config.CONFIG_FILE.write_text('{"settings":{"port":6003}}', encoding="utf-8")
    (tmp_path / ".config/systemd/user/claude-unlimited.service").write_text(
        "ExecStart=tokenwell start --port 6004", encoding="utf-8"
    )
    assert config.resolve_install_port() == 6003
    config.CONFIG_FILE.write_text('{"settings":{"port":4317}}', encoding="utf-8")
    assert config.resolve_install_port() == 6004
    config.CONFIG_FILE.write_text('{"settings":{}}', encoding="utf-8")
    (tmp_path / ".config/systemd/user/claude-unlimited.service").write_text(
        "ExecStart=tokenwell start --port 99999", encoding="utf-8"
    )
    assert config.resolve_install_port() == config._default_port()


def test_resolve_install_port_is_read_only_for_legacy_and_environment_ports(tmp_path, monkeypatch):
    import tokenwell.config as config
    monkeypatch.setattr(config, "APP_DIR", tmp_path)
    monkeypatch.setattr(config, "CONFIG_FILE", tmp_path / "config.json")
    monkeypatch.setattr(config.Path, "home", lambda: tmp_path)
    monkeypatch.setattr(config.sys, "platform", "linux")
    monkeypatch.setattr(config.os, "name", "posix")
    (tmp_path / ".config/systemd/user").mkdir(parents=True)
    (tmp_path / ".config/systemd/user/claude-unlimited.service").write_text(
        "ExecStart=tokenwell start --port 5123", encoding="utf-8"
    )
    config.CONFIG_FILE.write_text('{"settings":{"port":4317}}', encoding="utf-8")
    monkeypatch.delenv("TOKENWELL_PORT", raising=False)
    monkeypatch.delenv("CLAUDE_UNLIMITED_PORT", raising=False)

    before = config.CONFIG_FILE.read_bytes()
    assert config.resolve_install_port() == 5123
    assert config.CONFIG_FILE.read_bytes() == before

    monkeypatch.setenv("TOKENWELL_PORT", "6001")
    before = config.CONFIG_FILE.read_bytes()
    assert config.resolve_install_port() == 6001
    assert config.CONFIG_FILE.read_bytes() == before


def test_persist_install_port_changes_only_port_and_skips_equal(tmp_path, monkeypatch):
    import tokenwell.config as config
    monkeypatch.setattr(config, "APP_DIR", tmp_path)
    monkeypatch.setattr(config, "CONFIG_FILE", tmp_path / "config.json")
    monkeypatch.delenv("TOKENWELL_PORT", raising=False)
    monkeypatch.delenv("CLAUDE_UNLIMITED_PORT", raising=False)
    original = {
        "profiles": [{"id": "p", "priority": 7, "automatic": True}],
        "settings": {"port": 4317, "distribute_sessions_default": True,
                     "rotation_pools": {"custom": ["p"]}},
        "unknown": {"preserved": [1, 2]},
    }
    config.CONFIG_FILE.write_text(json.dumps(original, indent=2) + "\n", encoding="utf-8")

    assert config.persist_install_port(5123) is True
    changed = json.loads(config.CONFIG_FILE.read_text(encoding="utf-8"))
    expected = json.loads(json.dumps(original))
    expected["settings"]["port"] = 5123
    assert changed == expected

    before = config.CONFIG_FILE.read_bytes()
    assert config.persist_install_port(5123) is False
    assert config.CONFIG_FILE.read_bytes() == before

    monkeypatch.setenv("CLAUDE_UNLIMITED_PORT", "6001")
    assert config.persist_install_port(6001) is True
    changed = json.loads(config.CONFIG_FILE.read_text(encoding="utf-8"))
    expected["settings"]["port"] = 6001
    assert changed == expected


def test_resolve_install_port_prefers_saved_custom_port_over_legacy(tmp_path, monkeypatch):
    import tokenwell.config as config
    monkeypatch.setattr(config, "APP_DIR", tmp_path)
    monkeypatch.setattr(config, "CONFIG_FILE", tmp_path / "config.json")
    monkeypatch.setattr(config.Path, "home", lambda: tmp_path)
    monkeypatch.setattr(config.sys, "platform", "linux")
    monkeypatch.setattr(config.os, "name", "posix")
    (tmp_path / ".config/systemd/user").mkdir(parents=True)
    (tmp_path / ".config/systemd/user/claude-unlimited.service").write_text(
        "ExecStart=tokenwell start --port 5123", encoding="utf-8"
    )
    monkeypatch.delenv("TOKENWELL_PORT", raising=False)
    monkeypatch.delenv("CLAUDE_UNLIMITED_PORT", raising=False)

    config.CONFIG_FILE.write_text('{"settings":{"port":6000}}', encoding="utf-8")
    assert config.resolve_install_port() == 6000
    config.CONFIG_FILE.write_text('{"settings":{"port":4317}}', encoding="utf-8")
    assert config.resolve_install_port() == 5123
    assert config._saved_settings_port() == 4317


def test_resolve_install_port_uses_legacy_when_saved_port_is_out_of_range(tmp_path, monkeypatch):
    import tokenwell.config as config
    monkeypatch.setattr(config, "CONFIG_FILE", tmp_path / "config.json")
    monkeypatch.setattr(config.Path, "home", lambda: tmp_path)
    monkeypatch.setattr(config.sys, "platform", "linux")
    monkeypatch.setattr(config.os, "name", "posix")
    monkeypatch.delenv("TOKENWELL_PORT", raising=False)
    monkeypatch.delenv("CLAUDE_UNLIMITED_PORT", raising=False)
    config.CONFIG_FILE.write_text('{"settings":{"port":99999}}', encoding="utf-8")
    (tmp_path / ".config/systemd/user").mkdir(parents=True)
    (tmp_path / ".config/systemd/user/claude-unlimited.service").write_text(
        "ExecStart=tokenwell start --port 5123", encoding="utf-8"
    )
    assert config.resolve_install_port() == 5123


def test_settings_launchers_and_port_defaults():
    s = Settings()
    assert s.launchers == {}
    assert s.port == _default_port()


def test_new_environment_name_wins_and_legacy_name_falls_back(monkeypatch):
    monkeypatch.setenv("CLAUDE_UNLIMITED_PORT", "6000")
    monkeypatch.delenv("TOKENWELL_PORT", raising=False)
    assert __import__("tokenwell.config", fromlist=["resolve_port"]).resolve_port(None) == 6000
    monkeypatch.setenv("TOKENWELL_PORT", "6001")
    assert __import__("tokenwell.config", fromlist=["resolve_port"]).resolve_port(None) == 6001


def test_profile_defaults():
    p = Profile(id="a", name="Personal Max")
    assert p.kind == "oauth"
    assert p.switch_threshold == DEFAULT_SWITCH_THRESHOLD
    assert p.enabled is True
    assert Settings().rotation_pools is None  # None marks a legacy config awaiting one-time migration.


def test_unified_api_kind_has_no_gateway_split():
    # There is deliberately no "gateway" kind — an API-kind Profile pointed at
    # a custom base_url IS the gateway case.
    p = Profile(id="g", name="Team Gateway", kind="api", base_url="https://gateway.example/v1")
    assert p.kind == "api"


def test_pool_enabled_profiles_filters_disabled():
    pool = Pool(profiles=[
        Profile(id="a", name="A", enabled=True),
        Profile(id="b", name="B", enabled=False),
    ])
    assert [p.id for p in pool.enabled_profiles()] == ["a"]


def test_pool_get_by_id():
    pool = Pool(profiles=[Profile(id="a", name="A"), Profile(id="b", name="B")])
    assert pool.get("b").name == "B"
    assert pool.get("missing") is None


def test_save_and_load_pool_roundtrip(tmp_path, monkeypatch):
    monkeypatch.setattr("tokenwell.config.APP_DIR", tmp_path)
    monkeypatch.setattr("tokenwell.config.CONFIG_FILE", tmp_path / "config.json")

    pool = Pool(profiles=[
        Profile(id="a", name="Personal Max", kind="oauth", priority=1, switch_threshold=98.0, automatic=True,
                account_uuid="uuid-a", plan="max"),
        Profile(id="b", name="Team Gateway", kind="api", base_url="https://gw.example", priority=2,
                monthly_budget_cap=50.0, token_threshold=250000, tag_color="#43C6FF"),
    ])
    save_pool(pool)

    loaded = load_pool()
    assert [p.id for p in loaded.profiles] == ["a", "b"]
    assert loaded.profiles[1].monthly_budget_cap == 50.0
    assert loaded.profiles[1].tag_color == "#43C6FF"
    # Full dataclass equality, not spot-checked fields: load_pool() rebuilds
    # Profile field-by-field, so a field added to Profile but not to that
    # reconstruction would silently reset to its default on every load.
    assert loaded.profiles[0] == __import__("dataclasses").replace(pool.profiles[0], automatic=False)
    assert loaded.profiles[1] == __import__("dataclasses").replace(pool.profiles[1], automatic=False, priority=1)


def test_org_uuid_and_organization_type_round_trip_through_save_and_load(tmp_path, monkeypatch):
    monkeypatch.setattr("tokenwell.config.APP_DIR", tmp_path)
    monkeypatch.setattr("tokenwell.config.CONFIG_FILE", tmp_path / "config.json")

    pool = Pool(profiles=[
        Profile(id="a", name="Org Seat", kind="oauth", account_uuid="uuid-a",
                org_uuid="org-a", organization_type="claude_team", plan="team"),
    ])
    save_pool(pool)

    loaded = load_pool()
    assert loaded.profiles[0].org_uuid == "org-a"
    assert loaded.profiles[0].organization_type == "claude_team"
    assert loaded.profiles[0] == __import__("dataclasses").replace(pool.profiles[0], automatic=False)


def test_profile_without_org_uuid_or_organization_type_loads_with_none_for_both(tmp_path, monkeypatch):
    # Backward-compatibility guarantee: a config.json written before A3 has
    # neither key on a profile entry at all, and load_pool() must not KeyError
    # — both fields come back None, exactly like every other optional field.
    monkeypatch.setattr("tokenwell.config.APP_DIR", tmp_path)
    cfg_file = tmp_path / "config.json"
    monkeypatch.setattr("tokenwell.config.CONFIG_FILE", cfg_file)
    cfg_file.write_text(json.dumps({
        "profiles": [{"id": "a", "name": "Personal Max", "kind": "oauth", "account_uuid": "uuid-a", "plan": "max"}],
        "settings": {},
    }))

    loaded = load_pool()
    assert loaded.profiles[0].org_uuid is None
    assert loaded.profiles[0].organization_type is None
    assert loaded.profiles[0].account_uuid == "uuid-a"  # unaffected sibling field still loads


def test_launchers_and_port_round_trip_through_save_and_load(tmp_path, monkeypatch):
    monkeypatch.setattr("tokenwell.config.APP_DIR", tmp_path)
    monkeypatch.setattr("tokenwell.config.CONFIG_FILE", tmp_path / "config.json")

    pool = Pool(settings=Settings(launchers={"claude": "claude --dangerously-skip-permissions"}, port=9999))
    save_pool(pool)

    loaded = load_pool()
    assert loaded.settings.launchers == {"claude": "claude --dangerously-skip-permissions"}
    assert loaded.settings.port == 9999


def test_config_without_launchers_or_port_keys_loads_with_backward_compatible_defaults(tmp_path, monkeypatch):
    # Every config.json written before this ticket has no "launchers"/"port"
    # key under settings at all — load_pool() must not KeyError on it.
    monkeypatch.setattr("tokenwell.config.APP_DIR", tmp_path)
    cfg_file = tmp_path / "config.json"
    monkeypatch.setattr("tokenwell.config.CONFIG_FILE", cfg_file)
    cfg_file.write_text(json.dumps({"profiles": [], "settings": {"update_mode": "manual"}}))

    loaded = load_pool()
    assert loaded.settings.launchers == {}
    assert loaded.settings.port == _default_port()
    assert loaded.settings.update_mode == "manual"


def test_save_pool_writes_atomically_no_leftover_tmp_file(tmp_path, monkeypatch):
    monkeypatch.setattr("tokenwell.config.APP_DIR", tmp_path)
    cfg_file = tmp_path / "config.json"
    monkeypatch.setattr("tokenwell.config.CONFIG_FILE", cfg_file)

    save_pool(Pool(profiles=[Profile(id="a", name="A")]))

    assert cfg_file.exists()
    assert not (tmp_path / "config.json.tmp").exists()
    data = json.loads(cfg_file.read_text())
    assert data["profiles"][0]["id"] == "a"


def test_legacy_config_backup_written_once_for_multiple_loaded_pools(tmp_path, monkeypatch):
    monkeypatch.setattr("tokenwell.config.APP_DIR", tmp_path)
    cfg_file = tmp_path / "config.json"
    monkeypatch.setattr("tokenwell.config.CONFIG_FILE", cfg_file)
    cfg_file.write_text(json.dumps({"profiles": [], "settings": {}}))
    first = load_pool()
    second = load_pool()
    save_pool(first)
    save_pool(second)
    assert len(list(tmp_path.glob("config.json.bak-pre-rotation-pools-*"))) == 1


def test_a_retired_codex_effort_in_a_saved_config_loads_as_its_equivalent(tmp_path, monkeypatch):
    # Issue #8: "ultra" was offered once and the backend now refuses it. A
    # config saved back then must neither send it nor fail to save again.
    monkeypatch.setattr("tokenwell.config.APP_DIR", tmp_path)
    monkeypatch.setattr("tokenwell.config.CONFIG_FILE", tmp_path / "config.json")
    (tmp_path / "config.json").write_text(json.dumps({
        "profiles": [{"id": "c", "name": "C", "kind": "codex", "codex_reasoning_effort": "ultra"}],
        "settings": {"model_parity": [{"claude_model": "claude-opus-5-5", "model": "gpt-5.6-terra",
                                       "effort": "ultra"}]},
    }))
    pool = load_pool()
    assert pool.profiles[0].codex_reasoning_effort == "max"
    assert pool.settings.model_parity[0]["effort"] == "max"
    assert pool.settings.model_parity[0]["model"] == "gpt-6.1-terra"


def test_tier_migration_moves_base_and_effort_override_rows_as_one_group(tmp_path, monkeypatch):
    import tokenwell.config as config

    monkeypatch.setattr(config, "APP_DIR", tmp_path)
    cfg_file = tmp_path / "config.json"
    monkeypatch.setattr(config, "CONFIG_FILE", cfg_file)
    cfg_file.write_text(json.dumps({"profiles": [], "settings": {"model_parity": [
        {"claude_model": "claude-opus-5-5", "model": "gpt-6.1-terra", "effort": "high"},
        {"claude_model": "claude-opus-5-5", "source_effort": "low", "model": "gpt-6.2-sol", "effort": "low"},
    ]}}))

    pool = config.load_pool()

    assert [row["claude_model"] for row in pool.settings.model_parity] == [
        "claude-opus-5-6", "claude-opus-5-6"]
    assert [row.get("source_effort", "*") for row in pool.settings.model_parity] == ["*", "low"]
    saved = json.loads(cfg_file.read_text())["settings"]["model_parity"]
    assert [row["claude_model"] for row in saved] == ["claude-opus-5-6", "claude-opus-5-6"]


@pytest.mark.parametrize("rows", [
    [
        {"claude_model": "claude-opus-5-5", "model": "gpt-6.1-terra"},
        {"claude_model": "claude-opus-5-6", "model": "gpt-6.2-sol"},
    ],
    [
        {"claude_model": "claude-opus-5-5", "model": "gpt-6.1-terra"},
        {"claude_model": "claude-opus-5-5-20250101", "model": "gpt-6.2-sol"},
    ],
])
def test_skip_only_tier_migration_is_silent_and_does_not_write(tmp_path, monkeypatch, rows):
    import tokenwell.activity as activity
    import tokenwell.config as config

    monkeypatch.setattr(config, "APP_DIR", tmp_path)
    cfg_file = tmp_path / "config.json"
    monkeypatch.setattr(config, "CONFIG_FILE", cfg_file)
    cfg_file.write_text(json.dumps({"profiles": [], "settings": {"model_parity": rows}}))
    original = cfg_file.read_bytes()
    events = []
    monkeypatch.setattr(activity, "record", lambda kind, message: events.append((kind, message)))

    config.load_pool()
    config.load_pool()

    assert not [event for event in events if event[0] == "config"]
    assert cfg_file.read_bytes() == original


def test_tier_migration_records_changes_and_skip_reasons_once(tmp_path, monkeypatch):
    import tokenwell.activity as activity
    import tokenwell.config as config

    monkeypatch.setattr(config, "APP_DIR", tmp_path)
    cfg_file = tmp_path / "config.json"
    monkeypatch.setattr(config, "CONFIG_FILE", cfg_file)
    cfg_file.write_text(json.dumps({"profiles": [], "settings": {"model_parity": [
        {"claude_model": "claude-fable-5-1", "model": "gpt-5.6-terra"},
        {"claude_model": "claude-opus-5-5", "model": "gpt-6.2-sol"},
        {"claude_model": "claude-opus-5-6", "model": "gpt-6.1-terra"},
        {"claude_model": "claude-sonnet-5", "model": "gpt-6.1-terra"},
        {"claude_model": "claude-sonnet-5-20250101", "model": "gpt-6.2-sol"},
    ]}}))
    events = []
    monkeypatch.setattr(activity, "record", lambda kind, message: events.append((kind, message)))

    config.load_pool()
    messages = [message for kind, message in events if kind == "config"]
    assert len(messages) == 1
    assert "claude-fable-5-1 → claude-fable-5-2" in messages[0]
    assert "claude-opus-5-5 (left unchanged: successor already saved)" in messages[0]
    assert "claude-sonnet-5, claude-sonnet-5-20250101 (left unchanged: several saved ids)" in messages[0]
    assert "gpt-5.6-terra → gpt-6.1-terra" in messages[0]

    config.load_pool()
    assert len([event for event in events if event[0] == "config"]) == 1


def test_retired_model_successors_are_shared_with_config_migration():
    from tokenwell.openai_models import RETIRED_MODEL_SUCCESSORS
    from tokenwell.config import _upgrade_retired_codex_models

    assert RETIRED_MODEL_SUCCESSORS == {
        "gpt-5.6-terra": "gpt-6.1-terra",
        "gpt-5.6-sol": "gpt-6.2-sol",
    }
    upgraded, replacements = _upgrade_retired_codex_models([
        {"claude_model": "claude-opus-5-5", "model": "gpt-5.6-terra"},
    ])
    assert upgraded[0]["model"] == RETIRED_MODEL_SUCCESSORS["gpt-5.6-terra"]
    assert replacements == [("gpt-5.6-terra", "gpt-6.1-terra")]


@pytest.mark.parametrize("settings_writer", ["update_settings", "set_port"])
def test_settings_writers_reenter_config_lock_and_save_migrations_once(tmp_path, monkeypatch, settings_writer):
    import tokenwell.config as config

    config_path = tmp_path / "config.json"
    monkeypatch.setattr(config, "APP_DIR", tmp_path)
    monkeypatch.setattr(config, "CONFIG_FILE", config_path)
    config_path.write_text(json.dumps({
        "profiles": [],
        "settings": {"model_parity": [
            {"claude_model": "claude-fable-5", "model": "gpt-5.6-terra", "effort": "medium"},
            {"claude_model": "claude-opus-5-5", "model": "gpt-6.1-terra", "effort": "high"},
        ]},
    }))

    errors = []
    def invoke():
        try:
            if settings_writer == "update_settings":
                config.update_settings(language="en")
            else:
                config.set_port(4318)
        except BaseException as exc:
            errors.append(exc)

    worker = threading.Thread(target=invoke, daemon=True)
    worker.start()
    worker.join(timeout=3)
    assert not worker.is_alive(), f"{settings_writer} hung acquiring CONFIG_LOCK during load_pool migration"
    assert not errors, errors

    saved = json.loads(config_path.read_text())
    rows = saved["settings"]["model_parity"]
    assert [row["model"] for row in rows] == ["gpt-6.1-terra", "gpt-6.1-terra"]
    assert [row["claude_model"] for row in rows] == ["claude-fable-5", "claude-opus-5-6"]
    assert not any(row["model"] == "gpt-5.6-terra" or row["claude_model"] == "claude-opus-5-5" for row in rows)
