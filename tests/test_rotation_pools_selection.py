from datetime import datetime, timezone

from tokenwell.router import PoolSnapshot, ProfileRuntime, ProfileState, choose, choose_for_new_branch

NOW = datetime.now(timezone.utc)


def runtime(pid, position, state=ProfileState.ELIGIBLE):
    return ProfileRuntime(profile_id=pid, pool_position=position, switch_threshold=98, state=state)


def test_choose_uses_pool_position_not_profile_priority():
    result = choose(PoolSnapshot([runtime("second", 1), runtime("first", 0)]), NOW)
    assert result.profile_id == "first"


def test_sticky_pointer_cannot_route_to_removed_pool_member():
    result = choose(PoolSnapshot([runtime("outside", 1_000_000), runtime("member", 0)], "outside"), NOW)
    assert result.profile_id == "member"


def test_choose_for_new_branch_uses_pool_position_for_ties():
    result = choose_for_new_branch(
        PoolSnapshot([runtime("second", 1), runtime("first", 0)]), NOW)
    assert result.profile_id == "first"


def test_nonmember_codex_profile_is_not_a_claude_candidate():
    result = choose(PoolSnapshot([runtime("codex-only", 1_000_000)]), NOW)
    assert result.profile_id is None
    assert result.reason == "no_eligible_profile"


def test_codex_rotate_spreads_new_sessions_and_fill_first_keeps_pool_order():
    from tokenwell.gateway import _openai_rotate_target

    snapshot = PoolSnapshot([runtime("a", 0), runtime("b", 1), runtime("c", 2)])
    assert _openai_rotate_target(snapshot, {}, set()) == "a"
    cursor = "a"
    picks = []
    for _ in range(4):
        cursor = _openai_rotate_target(snapshot, {}, set(), cursor)
        picks.append(cursor)
    assert picks == ["b", "c", "a", "b"]
    unavailable = PoolSnapshot([runtime("a", 0), runtime("b", 1, ProfileState.EXHAUSTED), runtime("c", 2)])
    assert _openai_rotate_target(unavailable, {}, set(), "a") == "c"
    # fill_first continues to use the first member regardless of session counts.
    assert choose(snapshot, NOW).profile_id == "a"


def test_retry_after_uses_pool_members_only():
    from datetime import timedelta
    from tokenwell.gateway import _pool_retry_after_seconds, _pool_runtime_snapshot
    from tokenwell.config import Pool, Profile, Settings

    member = runtime("member", 0, ProfileState.EXHAUSTED)
    member.resets_at = NOW + timedelta(minutes=8)
    outsider = runtime("outsider", 1_000_000, ProfileState.EXHAUSTED)
    outsider.resets_at = NOW + timedelta(minutes=1)
    pool = Pool(profiles=[Profile(id="member", name="Member", kind="codex"),
                          Profile(id="outsider", name="Outsider", kind="codex")],
                settings=Settings(rotation_pools={"codex": {"order": ["member"], "strategy": "fill_first"}}))
    scoped = _pool_runtime_snapshot(pool, PoolSnapshot([member, outsider]), "codex")
    seconds = _pool_retry_after_seconds(scoped, NOW)
    assert 479 <= seconds <= 480


def test_empty_pool_detail_names_membership_and_auth_reasons():
    from tokenwell.config import Pool, Profile, Settings
    from tokenwell.gateway import _pool_refusal_detail

    pool = Pool(
        profiles=[Profile(id="out", name="Outside", kind="codex", enabled=True),
                  Profile(id="auth", name="Needs login", kind="codex", enabled=True)],
        settings=Settings(rotation_pools={"claude": {"order": [], "strategy": "fill_first"},
                                          "codex": {"order": ["auth"], "strategy": "fill_first"}}),
    )
    detail = _pool_refusal_detail("Codex CLI", pool,
                                  [runtime("auth", 0, ProfileState.AUTH_INVALID)], "codex")
    assert "Outside — not in the pool" in detail
    assert "Needs login — needs re-authentication" in detail
    assert detail.endswith("Add accounts in Settings → Rotation pools.")


def test_used_up_message_names_soonest_reset_in_local_time():
    from datetime import timedelta
    from tokenwell.gateway import _pool_used_up_detail

    first = runtime("first", 0, ProfileState.EXHAUSTED)
    first.resets_at = NOW + timedelta(minutes=7)
    second = runtime("second", 1, ProfileState.COOLDOWN)
    second.cooldown_until = NOW + timedelta(minutes=3)
    message = _pool_used_up_detail("Codex CLI", [first, second])
    expected = (NOW + timedelta(minutes=3)).astimezone().strftime("%H:%M")
    assert message == ("Every account in the Codex CLI rotation pool is used up. "
                       f"The first one is available again at {expected}.")


def test_return_to_preferred_uses_first_available_pool_member(monkeypatch, tmp_path):
    from tokenwell.config import Pool, Profile, Settings
    from tokenwell.gateway import Gateway
    import tokenwell.gateway as gateway_module

    monkeypatch.setattr(gateway_module.activity, "record", lambda *a, **k: None)
    pool = Pool(profiles=[Profile(id="fallback", name="Fallback", kind="oauth"),
                          Profile(id="preferred", name="Preferred", kind="oauth")],
                settings=Settings(return_to_preferred=True,
                                  rotation_pools={"claude": {"order": ["preferred", "fallback"], "strategy": "fill_first"},
                                                  "codex": {"order": [], "strategy": "fill_first"}}))
    gw = object.__new__(Gateway)
    gw._manual_profile_id = None
    gw._current_profile_id = "fallback"
    gw._seconds_since_last_activity_locked = lambda: 601
    snapshot = PoolSnapshot([runtime("fallback", 1), runtime("preferred", 0)], "fallback")
    returned = gw._maybe_return_to_preferred(pool, snapshot)
    assert returned.current_profile_id is None
    assert gw._current_profile_id is None
