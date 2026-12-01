import threading

import pytest

from tokenwell import gateway as gateway_module
from tokenwell.config import Pool, Profile
from tokenwell.gateway import Gateway
from tokenwell.profiles import save_pool
from tokenwell.secret_store import CredentialNotFoundError, SecretStoreError


@pytest.fixture
def pool_env(monkeypatch, tmp_path):
    monkeypatch.setattr("tokenwell.config.APP_DIR", tmp_path)
    monkeypatch.setattr("tokenwell.config.CONFIG_FILE", tmp_path / "config.json")
    monkeypatch.setattr("tokenwell.activity.APP_DIR", tmp_path)
    monkeypatch.setattr("tokenwell.activity.ACTIVITY_FILE", tmp_path / "activity.jsonl")
    monkeypatch.setattr("tokenwell.gateway.runtime_state.RUNTIME_STATE_FILE",
                        tmp_path / "runtime_state.json")
    monkeypatch.setattr("tokenwell.gateway.usage_history.USAGE_HISTORY_FILE",
                        tmp_path / "usage_history.jsonl")
    return tmp_path


def _profile(profile_id, enabled=True):
    return Profile(id=profile_id, name=profile_id, kind="oauth", automatic=True,
                   enabled=enabled)


def _tick_once(monkeypatch, gw, seconds=60):
    clock = [100.0]

    class TickEvent:
        calls = 0

        def wait(self, _timeout):
            self.calls += 1
            if self.calls == 1:
                clock[0] += seconds
                return False
            return True

        def is_set(self):
            return False

        def set(self):
            pass

    latch_event = TickEvent()
    gw._store_latch_event = latch_event
    gw._store_outage_reason = "store down"
    gw._store_latch_last_read_at = clock[0]
    monkeypatch.setattr(gateway_module.time, "monotonic", lambda: clock[0])
    monkeypatch.setattr(gw, "credential_store_status",
                        lambda **_kwargs: ("unreachable", "still down"))
    gw._store_latch_reprobe_loop(latch_event)


def test_relatched_outage_gets_new_loop_while_old_thread_is_alive(monkeypatch):
    save_pool(Pool(profiles=[_profile("a")]))
    started = []

    class PendingThread:
        def __init__(self, *, target, args, **_kwargs):
            self.target = target
            self.args = args
            started.append(self)

        def start(self):
            pass

        def is_alive(self):
            return True

    monkeypatch.setattr(gateway_module.threading, "Thread", PendingThread)
    gw = Gateway()
    with gw._store_probe_lock:
        gw._record_store_result_locked(("unreachable", "first failure"))
    old_latch = gw._store_latch_event
    with gw._store_probe_lock:
        gw._record_store_result_locked(("available", "recovered"))
        gw._record_store_result_locked(("unreachable", "second failure"))
    new_latch = gw._store_latch_event

    assert len(started) == 2
    assert old_latch.is_set()
    assert not new_latch.is_set()
    assert started[1].args == (new_latch,)

    calls = []
    def recovered_probe(**_kwargs):
        calls.append(1)
        gw.note_credential_read_success()
        return "available", "available"

    monkeypatch.setattr(gw, "credential_store_status", recovered_probe)

    class OneProbe:
        calls = 0

        def wait(self, _timeout):
            self.calls += 1
            return self.calls > 1

        def is_set(self):
            return False

        def set(self):
            pass

    new_latch.wait = OneProbe().wait
    started[1].target(*started[1].args)
    assert calls == [1]
    assert gw._store_outage_reason is None


def test_stale_loop_cannot_probe_or_run_canary_for_new_latch(monkeypatch):
    gw = Gateway()
    class StaleEvent:
        def wait(self, _timeout):
            return False

        def is_set(self):
            return False

    stale = StaleEvent()
    current = threading.Event()
    gw._store_outage_reason = "new failure"
    gw._store_latch_event = current
    probes = []
    reads = []
    monkeypatch.setattr(gw, "credential_store_status", lambda **_kwargs:
                        probes.append(1) or ("unreachable", "down"))
    monkeypatch.setattr(gateway_module.secret_store, "get_token",
                        lambda _pid: reads.append(1))
    gw._store_latch_reprobe_loop(stale)
    assert not probes
    assert not reads
    gw._run_store_probe(lambda: ("available", "late result"),
                        gw._store_generation, 0.0, stale)
    assert gw._store_outage_reason == "new failure"
    assert not current.is_set()


@pytest.mark.parametrize("recovered_kind", ["available", "locked"])
def test_single_latch_probe_clears_latch(monkeypatch, recovered_kind):
    gw = Gateway()
    calls = []

    class OneWait:
        def __init__(self):
            self.calls = 0

        def wait(self, _timeout):
            self.calls += 1
            return self.calls > 1

        def is_set(self):
            return False

        def set(self):
            pass

    event = OneWait()
    gw._store_outage_reason = "down"
    gw._store_latch_event = event
    def recovered_probe(**_kwargs):
        calls.append(1)
        with gw._store_probe_lock:
            gw._record_store_result_locked((recovered_kind, "again"))
        return recovered_kind, "again"

    monkeypatch.setattr(gw, "credential_store_status", recovered_probe)
    gw._store_latch_reprobe_loop(event)
    assert calls == [1]
    assert gw._store_outage_reason is None


def test_canary_clean_missing_credential_proves_store_answered(pool_env, monkeypatch):
    save_pool(Pool(profiles=[_profile("empty"), _profile("later")]))
    reads = []

    def get_token(profile_id):
        reads.append(profile_id)
        raise CredentialNotFoundError("missing")

    monkeypatch.setattr(gateway_module.secret_store, "get_token", get_token)
    gw = Gateway()
    _tick_once(monkeypatch, gw)
    assert reads == ["empty"]
    assert gw._store_outage_reason is None


def test_canary_skips_store_error_and_tries_next_profile(pool_env, monkeypatch):
    save_pool(Pool(profiles=[_profile("first"), _profile("second")]))
    reads = []

    def get_token(profile_id):
        reads.append(profile_id)
        if profile_id == "first":
            raise SecretStoreError("temporary failure")
        return "credential-value"

    monkeypatch.setattr(gateway_module.secret_store, "get_token", get_token)
    gw = Gateway()
    _tick_once(monkeypatch, gw)
    assert reads == ["first", "second"]
    assert gw._store_outage_reason is None


def test_canary_remains_latched_when_all_profiles_error(pool_env, monkeypatch):
    save_pool(Pool(profiles=[_profile("first"), _profile("second")]))
    reads = []

    def get_token(profile_id):
        reads.append(profile_id)
        raise SecretStoreError("still unavailable")

    monkeypatch.setattr(gateway_module.secret_store, "get_token", get_token)
    gw = Gateway()
    _tick_once(monkeypatch, gw)
    assert reads == ["first", "second"]
    assert gw._store_outage_reason == "store down"


def test_canary_without_enabled_profiles_stays_latched(pool_env, monkeypatch):
    save_pool(Pool(profiles=[_profile("disabled", enabled=False)]))
    reads = []
    monkeypatch.setattr(gateway_module.secret_store, "get_token",
                        lambda profile_id: reads.append(profile_id))
    gw = Gateway()
    _tick_once(monkeypatch, gw)
    assert not reads
    assert gw._store_outage_reason == "store down"
