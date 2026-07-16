import pytest
from pydantic import ValidationError

from repo_repair_agent.models import AgentState, InspectOptions


def test_state_round_trips_as_checkpoint_json() -> None:
    original = AgentState()
    restored = AgentState.model_validate_json(original.model_dump_json())
    assert restored == original


def test_state_rejects_unknown_fields() -> None:
    with pytest.raises(ValidationError):
        AgentState.model_validate({"surprise": True})


def test_limits_are_validated() -> None:
    with pytest.raises(ValidationError):
        InspectOptions(max_files=0)
