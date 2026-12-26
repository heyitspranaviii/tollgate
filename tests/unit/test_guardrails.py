import pytest
from app.agents.guardrails import (validate_action, check_budget, GuardrailError,
                                   MAX_STEPS, MAX_TOKENS)


def test_unknown_action_is_rejected():
    with pytest.raises(GuardrailError):
        validate_action("refund_customer", {"order_id": "o1"})


def test_synthetic_event_needs_a_valid_kind():
    with pytest.raises(GuardrailError):
        validate_action("synthetic_event", {"order_id": "o1", "kind": "chargeback"})
    validate_action("synthetic_event", {"order_id": "o1", "kind": "captured"})


def test_replay_needs_an_event_id():
    with pytest.raises(GuardrailError):
        validate_action("replay_event", {"order_id": "o1"})


def test_none_is_always_allowed():
    validate_action("none", {})


def test_step_and_token_caps():
    check_budget(0, 0)
    with pytest.raises(GuardrailError):
        check_budget(MAX_STEPS, 0)
    with pytest.raises(GuardrailError):
        check_budget(0, MAX_TOKENS)