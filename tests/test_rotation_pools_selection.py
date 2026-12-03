from datetime import datetime, timezone

from tokenwell.router import NOT_IN_TOOL_POOL, PoolSnapshot, ProfileRuntime, ProfileState, choose, choose_for_new_branch

NOW = datetime.now(timezone.utc)


def runtime(pid, position, state=ProfileState.ELIGIBLE, codex_position=None):
    return ProfileRuntime(profile_id=pid,
                          pool_positions={"claude": position,
                                          "codex": position if codex_position is None else codex_position},
                          switch_threshold=98, state=state)


def test_choose_uses_pool_position_not_profile_priority():
    result = choose(PoolSnapshot([runtime("second", 1), runtime("first", 0)]), NOW)
    assert result.profile_id == "first"


def test_sticky_pointer_cannot_route_to_removed_pool_member():
    result = choose(PoolSnapshot([runtime("outside", NOT_IN_TOOL_POOL), runtime("member", 0)], "outside"), NOW)
    assert result.profile_id == "member"


def test_choose_for_new_branch_uses_pool_position_for_ties():
    result = choose_for_new_branch(
        PoolSnapshot([runtime("second", 1), runtime("first", 0)]), NOW)
    assert result.profile_id == "first"


def test_nonmember_codex_profile_is_not_a_claude_candidate():
    result = choose(PoolSnapshot([runtime("codex-only", NOT_IN_TOOL_POOL)]), NOW)
    assert result.profile_id is None
    assert result.reason == "no_eligible_profile"


def test_codex_rotate_spreads_new_sessions_and_fill_first_keeps_pool_order():
    from tokenwell.gateway import _openai_rotate_target

    snapshot = PoolSnapshot([runtime("a", 0), runtime("b", 1), runtime("c", 2)])
    assert _openai_rotate_target(snapshot, set()) == "a"
    cursor = "a"
    picks = []
    for _ in range(4):
        cursor = _openai_rotate_target(snapshot, set(), cursor)
        picks.append(cursor)
    assert picks == ["b", "c", "a", "b"]
    unavailable = PoolSnapshot([runtime("a", 0), runtime("b", 1, ProfileState.EXHAUSTED), runtime("c", 2)])
    assert _openai_rotate_target(unavailable, set(), "a") == "c"
    assert _openai_rotate_target(unavailable, set(), "b") == "c"
    # fill_first continues to use the first member regardless of session counts.
    assert choose(snapshot, NOW).profile_id == "a"


def test_codex_rotate_skips_must_leave_profile():
    from tokenwell.gateway import _openai_rotate_target
    spent = runtime("spent", 0)
    spent.leave_on_fable_limit = True
    spent.blocked_models = frozenset({"claude-fable-5"})
    assert _openai_rotate_target(PoolSnapshot([spent, runtime("available", 1)]), set(), now=NOW) == "available"


def test_codex_rotate_cursor_uses_codex_position_after_account_leaves_pool():
    from tokenwell.gateway import _ordered_rotate_target, _store_rotation_cursor

    # Claude ranks intentionally disagree with Codex ranks. The cursor's
    # account has left the live Codex list, so its saved Codex rank is used.
    snapshot = PoolSnapshot([runtime("first", 2, codex_position=0),
                             runtime("next", 0, codex_position=1),
                             runtime("last", 1, codex_position=2)])
    cursors = __import__("collections").OrderedDict()
    _store_rotation_cursor(cursors, ("codex", None), "removed",
                           PoolSnapshot([runtime("removed", 0, codex_position=1)]), "codex")
    assert cursors[("codex", None)] == ("removed", 1)
    assert _ordered_rotate_target(snapshot, cursors[("codex", None)], set(), tool="codex") == "next"


def test_profile_position_requires_explicit_tool():
    profile = ProfileRuntime("split", 98, pool_positions={"claude": 0, "codex": 2})
    assert profile.position("claude") == 0
    assert profile.position("codex") == 2
    assert choose(PoolSnapshot([profile]), NOW, tool="codex").profile_id == "split"


def test_claude_branch_rotate_continues_after_unavailable_cursor():
    from datetime import datetime, timezone
    from tokenwell.config import Pool, Profile, Settings
    from tokenwell.gateway import Gateway
    from tokenwell.router import ProfileState

    pool = Pool(profiles=[Profile(id=pid, name=pid, kind="oauth") for pid in ("a", "b", "c")],
                settings=Settings(rotation_pools={"claude": {"order": ["a", "b", "c"], "strategy": "rotate"},
                                                  "codex": {"order": [], "strategy": "fill_first"}}))
    gw = object.__new__(Gateway)
    gw._rotation_cursors = __import__("collections").OrderedDict([(("claude", None), "b")])
    gw._branch_pins = {}
    gw._runtime = {pid: runtime(pid, i) for i, pid in enumerate(("a", "b", "c"))}
    gw._runtime["b"].state = ProfileState.EXHAUSTED
    gw._branch_counts = lambda: {}
    gw._remember_pin = lambda *a, **k: None
    decision = gw._branch_decision(pool, PoolSnapshot(list(gw._runtime.values())), NOW,
                                   ("session", "agent"), False, None, set(), True, False)
    assert decision.profile_id == "c"


def test_claude_take_over_beats_rotate_for_branch_traffic():
    from tokenwell.config import Pool, Profile, Settings
    from tokenwell.gateway import Gateway
    pool = Pool(profiles=[Profile(id="a", name="A", kind="oauth"),
                          Profile(id="b", name="B", kind="oauth")],
                settings=Settings(rotation_pools={"claude": {"order": ["b", "a"], "strategy": "rotate"},
                                                  "codex": {"order": [], "strategy": "fill_first"}}))
    gw = object.__new__(Gateway)
    gw._manual_profile_id = "a"
    gw._branch_pins = {}
    gw._rotation_cursors = __import__("collections").OrderedDict()
    gw._runtime = {"a": runtime("a", 1), "b": runtime("b", 0)}
    gw._branch_counts = lambda: {}
    decision = gw._branch_decision(pool, PoolSnapshot(list(gw._runtime.values())), NOW,
                                   ("session", "agent"), False, None, set(), True, False)
    assert decision.profile_id == "a"
    assert decision.reason == "manual_override"


def test_claude_take_over_over_capacity_refuses_in_rotate_and_fill_first():
    from collections import OrderedDict
    from tokenwell.config import Pool, Profile, Settings
    from tokenwell.gateway import Gateway
    from tokenwell.router import RequestFit

    for strategy in ("rotate", "fill_first"):
        pool = Pool(profiles=[Profile(id="takeover", name="Takeover", kind="oauth"),
                              Profile(id="member", name="Member", kind="oauth")],
                    settings=Settings(rotation_pools={"claude": {"order": ["member", "takeover"],
                                                                   "strategy": strategy},
                                                     "codex": {"order": [], "strategy": "fill_first"}}))
        gw = object.__new__(Gateway)
        gw._manual_profile_id = "takeover"
        gw._branch_pins = {}
        gw._rotation_cursors = OrderedDict()
        gw._runtime = {"takeover": runtime("takeover", 1), "member": runtime("member", 0)}
        gw._branch_counts = lambda: {}

        decision = gw._branch_decision(pool, PoolSnapshot(list(gw._runtime.values())), NOW,
                                       ("session", "agent"), False, None, set(), False, False,
                                       fit=RequestFit(over_capacity=frozenset({"takeover"})))

        assert decision.profile_id is None
        assert decision.reason == "no_profile_fits_request"
        assert not gw._branch_pins


def test_launcher_and_gateway_pool_refusal_share_exact_wording():
    from tokenwell.config import Pool, Profile, Settings
    from tokenwell.gateway import _pool_refusal_detail
    from tokenwell.cli import _pool_launch_refusal

    pool = Pool(profiles=[Profile(id="c1", name="C1", kind="codex"),
                          Profile(id="c2", name="C2", kind="codex")],
                settings=Settings(rotation_pools={"claude": {"order": [], "strategy": "fill_first"},
                                                  "codex": {"order": ["c1"], "strategy": "fill_first"}}))
    runtimes = [runtime("c1", 0, ProfileState.AUTH_INVALID)]
    gateway_text = _pool_refusal_detail("Codex CLI", pool, runtimes, "codex")
    launcher_text = _pool_launch_refusal(
        pool, "codex", "Codex CLI", 4317,
        [{"id": "c1", "state": "auth_invalid"}])

    assert launcher_text == gateway_text


def test_accounts_routing_does_not_clear_or_apply_take_over():
    from tokenwell.config import Pool, Profile, Settings
    from tokenwell.gateway import Gateway

    pool = Pool(profiles=[Profile(id="outside", name="Outside", kind="oauth"),
                          Profile(id="listed", name="Listed", kind="oauth")],
                settings=Settings(rotation_pools={"claude": {"order": ["listed"], "strategy": "fill_first"},
                                                  "codex": {"order": [], "strategy": "fill_first"}}))
    gw = object.__new__(Gateway)
    gw._manual_profile_id = "outside"
    gw._branch_pins = {}
    gw._rotation_cursors = __import__("collections").OrderedDict()
    gw._runtime = {"listed": runtime("listed", 0)}
    decision = gw._branch_decision(pool, PoolSnapshot([runtime("listed", 0)]), NOW,
                                   None, False, None, set(), False, False,
                                   preserve_take_over=True)
    assert decision.profile_id == "listed"
    assert gw._manual_profile_id == "outside"


def test_codex_accounts_last_resort_cannot_take_over_outside_list():
    from datetime import timedelta
    from tokenwell.config import Pool, Profile
    from tokenwell.gateway import Gateway

    pool = Pool(profiles=[Profile(id="outside", name="Outside", kind="codex"),
                          Profile(id="listed", name="Listed", kind="codex")])
    gw = object.__new__(Gateway)
    gw._manual_codex_profile_id = "outside"
    gw._runtime = {"outside": runtime("outside", 0, ProfileState.COOLDOWN),
                   "listed": runtime("listed", 1, ProfileState.COOLDOWN)}
    gw._runtime["outside"].cooldown_until = NOW + timedelta(minutes=1)
    gw._runtime["listed"].cooldown_until = NOW + timedelta(minutes=2)

    target = gw._openai_last_resort_target(pool, set(), allowed_profile_ids=("listed",))

    assert target == "listed"


def test_rotation_cursor_keys_are_stable_and_bounded():
    from collections import OrderedDict
    from tokenwell.gateway import _store_rotation_cursor

    cursors = OrderedDict()
    for edit in range(20):
        snapshot = PoolSnapshot([runtime(f"member-{edit}", edit)])
        _store_rotation_cursor(cursors, ("claude", None), f"member-{edit}", snapshot, "claude")
    assert len(cursors) == 1
    assert cursors[("claude", None)] == ("member-19", 19)
    for grant in range(300):
        _store_rotation_cursor(cursors, ("claude", f"grant-{grant}"), "a", PoolSnapshot([]), "claude")
    assert len(cursors) == 256


def test_forced_subagent_is_reachable_outside_rotation_pool():
    from tokenwell.config import Profile
    from tokenwell.context_window import _reachable_by_rotation

    forced = Profile(id="forced", name="Forced", kind="oauth", forced_for_subagents=True)
    assert _reachable_by_rotation(forced, ["other"]) is True


def test_retry_after_uses_pool_members_only():
    from datetime import timedelta
    from tokenwell.gateway import _pool_retry_after_seconds, _pool_runtime_snapshot
    from tokenwell.config import Pool, Profile, Settings

    member = runtime("member", 0, ProfileState.EXHAUSTED)
    member.resets_at = NOW + timedelta(minutes=8)
    outsider = runtime("outsider", NOT_IN_TOOL_POOL, ProfileState.EXHAUSTED)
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
    assert detail.endswith("Add accounts in Settings → Routing → Rotation pools.")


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


def test_take_over_outranks_the_return(monkeypatch, tmp_path):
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
    gw._manual_profile_id = "fallback"
    gw._current_profile_id = "fallback"
    gw._seconds_since_last_activity_locked = lambda: 601
    snapshot = PoolSnapshot([runtime("fallback", 1), runtime("preferred", 0)], "fallback")
    returned = gw._maybe_return_to_preferred(pool, snapshot)
    assert returned.current_profile_id == "fallback"
    assert gw._current_profile_id == "fallback"
    assert gw._manual_profile_id == "fallback"


def test_idle_return_preserves_claude_and_codex_take_over(monkeypatch):
    from tokenwell.config import Pool, Profile, Settings
    from tokenwell.gateway import Gateway
    import tokenwell.gateway as gateway_module

    monkeypatch.setattr(gateway_module.activity, "record", lambda *a, **k: None)
    pool = Pool(profiles=[Profile(id="preferred", name="Preferred", kind="oauth"),
                          Profile(id="fallback", name="Fallback", kind="oauth")],
                settings=Settings(return_to_preferred=True,
                                  rotation_pools={"claude": {"order": ["preferred", "fallback"], "strategy": "fill_first"},
                                                  "codex": {"order": [], "strategy": "fill_first"}}))
    gw = object.__new__(Gateway)
    gw._manual_profile_id = "fallback"
    gw._manual_codex_profile_id = "codex-takeover"
    gw._current_profile_id = "fallback"
    gw._seconds_since_last_activity_locked = lambda: 601
    snapshot = PoolSnapshot([runtime("preferred", 0), runtime("fallback", 1)], "fallback")

    returned = gw._maybe_return_to_preferred(pool, snapshot)

    assert returned.current_profile_id == "fallback"
    assert gw._manual_profile_id == "fallback"
    assert gw._manual_codex_profile_id == "codex-takeover"
