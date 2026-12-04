import pytest

from app.data import OpsData
from app.semantic import SemanticError, SemanticLayer


@pytest.fixture(scope="module")
def sem():
    return SemanticLayer(OpsData())


def rows_by(sem, name, group_by=None, filters=None):
    res = sem.query(name, group_by=group_by, filters=filters)
    key = (group_by or ["scope"])[0]
    return {r[key]: r["value"] for r in res["rows"]}


def test_well_count_by_pad(sem):
    assert rows_by(sem, "well_count", ["pad_id"]) == {
        "PAD-N1": 4, "PAD-N2": 4, "PAD-S1": 4}


def test_active_well_count_total(sem):
    # 5 producing + 2 injecting + 2 monitoring
    assert rows_by(sem, "active_well_count") == {"all": 9}


def test_open_event_count_by_severity(sem):
    got = rows_by(sem, "open_event_count", ["severity"])
    assert got == {"critical": 1, "high": 3, "medium": 5, "low": 1}


def test_flow_decline_geo04_is_materially_negative(sem):
    got = rows_by(sem, "flow_decline_pct", ["well_id"])
    assert got["GEO-04"] < -10.0
    assert abs(got["GEO-01"]) < 3.0


def test_query_carries_definition(sem):
    res = sem.query("well_count", group_by=["pad_id"])
    assert res["definition"] and res["unit"] == "wells"


def test_unknown_metric_rejected(sem):
    with pytest.raises(SemanticError):
        sem.query("raw_sql_metric")


def test_disallowed_dimension_rejected(sem):
    with pytest.raises(SemanticError):
        sem.query("well_count", group_by=["severity"])


def test_filter_narrows_rows(sem):
    assert rows_by(sem, "well_count", ["pad_id"], {"pad_id": "PAD-N2"}) == {"PAD-N2": 4}
