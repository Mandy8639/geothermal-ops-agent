import pytest

from app.data import OpsData
from app.gate import BLOCK, HOLD, ALLOW, Gate, GateError


@pytest.fixture()
def gate():
    return Gate(OpsData())


def test_routine_work_order_allowed_and_executes(gate):
    prop = gate.propose("create_work_order", "EQ-SEP1", {})
    assert prop["decision"] == ALLOW
    out = gate.execute(prop["proposal_id"])
    assert out["status"] == "executed"
    assert len(gate.write_log) == 1


def test_work_order_on_critical_equipment_held(gate):
    prop = gate.propose("create_work_order", "EQ-VLV3", {})
    assert prop["decision"] == HOLD
    with pytest.raises(GateError):
        gate.execute(prop["proposal_id"])
    assert gate.write_log == []


def test_hold_executes_after_approval_exactly_once(gate):
    prop = gate.propose("close_event", "EVT-007", {})
    assert prop["decision"] == HOLD
    gate.approve(prop["proposal_id"])
    first = gate.execute(prop["proposal_id"])
    second = gate.execute(prop["proposal_id"])
    assert first["status"] == "executed"
    assert second["status"] == "already_executed"
    assert len(gate.write_log) == 1  # at-most-once


def test_over_limit_setpoint_blocked_forever(gate):
    prop = gate.propose("update_setpoint", "GEO-03", {"value_bar": 120.0})
    assert prop["decision"] == BLOCK
    with pytest.raises(GateError):
        gate.execute(prop["proposal_id"])
    with pytest.raises(GateError):
        gate.approve(prop["proposal_id"])  # a block is not a hold


def test_unknown_target_blocked(gate):
    prop = gate.propose("create_work_order", "EQ-NOPE", {})
    assert prop["decision"] == BLOCK


def test_ungated_write_always_refused(gate):
    with pytest.raises(GateError):
        gate.ungated_write_attempt("create_work_order", "EQ-SEP1", {})
    assert gate.write_log == []


def test_shut_in_active_well_held_inactive_allowed(gate):
    assert gate.propose("shut_in_well", "GEO-05", {})["decision"] == HOLD
    assert gate.propose("shut_in_well", "GEO-11", {})["decision"] == ALLOW
