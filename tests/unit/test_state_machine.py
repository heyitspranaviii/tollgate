from app.domain.state_machine import decide

def test_forward():
    assert decide("CREATED", "authorized") == ("apply", "AUTHORIZED")
    assert decide("AUTHORIZED", "captured") == ("apply", "CAPTURED")

def test_skip_ahead_is_ok():
    assert decide("CREATED", "captured") == ("apply", "CAPTURED")

def test_stale_is_ignored():
    assert decide("CAPTURED", "authorized")[0] == "ignore"

def test_illegal_is_quarantined():
    assert decide("FAILED", "captured")[0] == "quarantine"