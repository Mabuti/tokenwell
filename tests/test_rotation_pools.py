import json

from tokenwell import config
from tokenwell.connectors import CONNECTORS
from tokenwell.rotation_pools import ALLOWED_PROFILE_KINDS, HOME_POOL_BY_PROFILE_KIND, TOOL_KINDS


def test_tool_registry_is_the_source_for_pool_eligibility_and_home_placement():
    assert TOOL_KINDS == ("claude", "codex")
    assert ALLOWED_PROFILE_KINDS == {"claude": ("oauth", "api", "codex"), "codex": ("codex",)}
    assert HOME_POOL_BY_PROFILE_KIND == {"oauth": "claude", "api": "claude", "codex": "codex"}
    assert tuple(kind.kind for kind in config.LAUNCHER_KINDS) == TOOL_KINDS
    assert config.ROTATION_POOL_ALLOWED_KINDS is ALLOWED_PROFILE_KINDS
    assert set(CONNECTORS) <= set(HOME_POOL_BY_PROFILE_KIND)


def test_legacy_migration_orders_members_and_backs_up_once(tmp_path, monkeypatch):
    path = tmp_path / "config.json"
    original = json.dumps({
        "profiles": [
            {"id": "codex", "name": "Codex", "kind": "codex", "priority": 1, "automatic": True},
            {"id": "manual", "name": "Manual", "kind": "oauth", "priority": 0, "automatic": False},
            {"id": "oauth", "name": "OAuth", "kind": "oauth", "priority": 1, "automatic": True},
            {"id": "api", "name": "API", "kind": "api", "priority": 3, "automatic": True},
        ],
        "settings": {"distribute_sessions_default": True},
    })
    path.write_text(original)
    monkeypatch.setattr(config, "CONFIG_FILE", path)
    monkeypatch.setattr(config, "APP_DIR", tmp_path)
    pool = config.load_pool()
    assert pool.settings.rotation_pools == {
        "claude": {"order": ["codex", "oauth", "api"], "strategy": "rotate"},
        "codex": {"order": ["codex"], "strategy": "fill_first"},
    }
    config.save_pool(pool)
    backups = list(tmp_path.glob("config.json.bak-pre-rotation-pools-*"))
    assert len(backups) == 1
    assert backups[0].read_text() == original
    assert "priority" not in json.loads(path.read_text())["profiles"][0]
    config.save_pool(config.load_pool())
    assert len(list(tmp_path.glob("config.json.bak-pre-rotation-pools-*"))) == 1


def test_rotation_pool_patch_validates_members_and_rejects_legacy_fields():
    profiles = [config.Profile(id="a", name="A", kind="oauth"), config.Profile(id="c", name="C", kind="codex")]
    assert config.validated_settings_changes({"rotation_pools": {
        "claude": {"order": ["c", "a"], "strategy": "rotate"},
        "codex": {"order": ["c"], "strategy": "fill_first"},
    }}, profiles)["rotation_pools"]["claude"]["order"] == ["c", "a"]
    for payload in (
        {"priority": 1},
        {"distribute_sessions_default": True},
        {"rotation_pools": {"claude": {"order": ["c", "c"], "strategy": "rotate"}}},
        {"rotation_pools": {"codex": {"order": ["a"], "strategy": "rotate"}}},
    ):
        try:
            config.validated_settings_changes(payload, profiles)
        except ValueError:
            pass
        else:
            raise AssertionError(f"expected validation failure: {payload}")


def test_saving_pool_does_not_enroll_profile_missing_from_explicit_pools(tmp_path, monkeypatch):
    path = tmp_path / "config.json"
    monkeypatch.setattr(config, "APP_DIR", tmp_path)
    monkeypatch.setattr(config, "CONFIG_FILE", path)
    pool = config.Pool(profiles=[config.Profile(id="manual", name="Manual", kind="oauth")],
                       settings=config.Settings(rotation_pools={
                           "claude": {"order": [], "strategy": "fill_first"},
                           "codex": {"order": [], "strategy": "fill_first"}}))
    config.save_pool(pool)
    saved = json.loads(path.read_text())
    assert saved["settings"]["rotation_pools"]["claude"]["order"] == []
    assert "distribute_sessions_default" not in saved["settings"]
