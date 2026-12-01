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
    gw._store_latch_stop = latch_event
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
    old_latch = gw._store_latch_stop
    with gw._store_probe_lock:
        gw._record_store_result_locked(("available", "recovered"))
        gw._record_store_result_locked(("unreachable", "second failure"))
    new_latch = gw._store_latch_stop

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
    gw._store_latch_stop = current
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
    gw._store_latch_stop = event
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
        raise SecretStoreError("temporary failure")

    monkeypatch.setattr(gateway_module.secret_store, "get_token", get_token)
    gw = Gateway()
    _tick_once(monkeypatch, gw)
    assert reads == ["first"]
    assert gw._store_outage_reason == "store down"


def test_canary_remains_latched_when_all_profiles_error(pool_env, monkeypatch):
    save_pool(Pool(profiles=[_profile("first"), _profile("second")]))
    reads = []

    def get_token(profile_id):
        reads.append(profile_id)
        raise SecretStoreError("still unavailable")

    monkeypatch.setattr(gateway_module.secret_store, "get_token", get_token)
    gw = Gateway()
    _tick_once(monkeypatch, gw)
    assert reads == ["first"]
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


def _run_canary_ticks(monkeypatch, gw, ticks, *, stop_after=None):
    clock = [100.0]
    class TickEvent:
        def __init__(self): self.calls = 0
        def wait(self, _timeout):
            self.calls += 1
            clock[0] += 60.0
            return self.calls > ticks
        def is_set(self): return False
        def set(self): pass
    event = TickEvent()
    gw._store_latch_stop = event
    gw._store_outage_reason = "store down"
    gw._store_latch_last_read_at = clock[0]
    monkeypatch.setattr(gateway_module.time, "monotonic", lambda: clock[0])
    monkeypatch.setattr(gw, "credential_store_status", lambda **_kwargs: ("unreachable", "down"))
    gw._store_latch_reprobe_loop(event)


def test_load_pool_failure_does_not_kill_loop_and_later_canary_recovers(pool_env, monkeypatch):
    save_pool(Pool(profiles=[_profile("a")]))
    gw = Gateway()
    real_load = gateway_module.load_pool
    loads = [0]
    def flaky_load():
        loads[0] += 1
        if loads[0] == 1:
            raise ValueError("partial config")
        return real_load()
    reads = []
    monkeypatch.setattr(gateway_module, "load_pool", flaky_load)
    monkeypatch.setattr(gateway_module.secret_store, "get_token",
                        lambda pid: reads.append(pid) or "credential")
    _run_canary_ticks(monkeypatch, gw, 2)
    assert loads == [2]
    assert reads == ["a"]
    assert gw._store_outage_reason is None


def test_canary_rotates_one_profile_per_tick_through_fourth(pool_env, monkeypatch):
    save_pool(Pool(profiles=[_profile(x) for x in "abcd"]))
    gw = Gateway()
    reads = []
    def get_token(pid):
        reads.append(pid)
        if pid != "d": raise SecretStoreError("unavailable")
        return "credential"
    monkeypatch.setattr(gateway_module.secret_store, "get_token", get_token)
    _run_canary_ticks(monkeypatch, gw, 4)
    assert reads == list("abcd")
    assert gw._store_outage_reason is None


def test_canary_cursor_resets_for_new_latch(pool_env, monkeypatch):
    save_pool(Pool(profiles=[_profile(x) for x in "abc"]))
    gw = Gateway()
    gw._store_latch_profile_cursor = 2
    started = []
    class Thread:
        def __init__(self, **kwargs): self.kwargs = kwargs
        def start(self): started.append(self.kwargs["args"][0])
    monkeypatch.setattr(gateway_module.threading, "Thread", Thread)
    with gw._store_probe_lock:
        gw._start_store_latch_reprobe_locked()
    assert gw._store_latch_profile_cursor == 0
    assert started == [gw._store_latch_stop]


def test_canary_clamps_cursor_after_profile_list_shrinks(pool_env, monkeypatch):
    save_pool(Pool(profiles=[_profile(x) for x in "abcd"]))
    gw = Gateway()
    gw._store_latch_profile_cursor = 3
    reads = []
    monkeypatch.setattr(gateway_module, "load_pool",
                        lambda: Pool(profiles=[_profile("a"), _profile("b")]))
    monkeypatch.setattr(gateway_module.secret_store, "get_token",
                        lambda pid: reads.append(pid) or (_ for _ in ()).throw(SecretStoreError("down")))
    _run_canary_ticks(monkeypatch, gw, 1)
    assert reads == ["b"]


def test_stale_canary_success_cannot_clear_replaced_latch():
    gw = Gateway()
    old = threading.Event()
    new = threading.Event()
    gw._store_latch_stop = new
    gw._store_outage_reason = "new outage"
    gw.note_credential_read_success(latch_event=old)
    assert gw._store_outage_reason == "new outage"
    assert not new.is_set()
