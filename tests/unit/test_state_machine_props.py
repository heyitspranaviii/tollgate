from hypothesis import given, assume, strategies as st
from app.domain.state_machine import decide, ALLOWED

KINDS = ["authorized", "captured", "failed", "refunded"]
STATES = list(ALLOWED)


def run(events, start="CREATED"):
    state = start
    for kind in events:
        action, new = decide(state, kind)
        if action == "apply":
            state = new
    return state


@given(st.lists(st.sampled_from(KINDS), max_size=30))
def test_always_ends_in_a_known_state(events):
    assert run(events) in STATES


@given(st.lists(st.sampled_from(["authorized", "captured"]), min_size=1, max_size=30))
def test_capture_wins_whatever_the_order(events):
    # reordered and duplicated, but the capture arrived at least once
    assume("captured" in events)
    assert run(events) == "CAPTURED"


@given(st.lists(st.sampled_from(KINDS), max_size=30))
def test_terminal_states_never_change(events):
    state = "CREATED"
    for kind in events:
        before = state
        action, new = decide(state, kind)
        if action == "apply":
            state = new
        if before in ("FAILED", "REFUNDED"):
            assert state == before


@given(st.sampled_from(STATES), st.sampled_from(KINDS))
def test_replaying_an_applied_event_is_ignored(state, kind):
    action, new_state = decide(state, kind)
    if action == "apply":
        assert decide(new_state, kind)[0] == "ignore"

def test_replay_of_current_state_is_ignored():
    assert decide("CAPTURED", "captured")[0] == "ignore"

