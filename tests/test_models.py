from __future__ import annotations

import pytest
from pydantic import ValidationError

from resono_clipper.models import ProjectState

from .conftest import project_state


def test_project_state_rejects_unexpected_fields() -> None:
    payload = project_state().model_dump(mode="json")
    payload["unexpected"] = True

    with pytest.raises(ValidationError):
        ProjectState.model_validate(payload)


def test_project_state_rejects_candidate_past_source_duration() -> None:
    payload = project_state().model_dump(mode="json")
    payload["candidates"] = [
        {
            "id": "clip-01",
            "coarse_start": 4,
            "coarse_end": 25,
            "start": 4,
            "end": 62,
            "title": "A coherent point",
            "reason": "It explains one useful idea.",
            "transcript": "A coherent sentence.",
            "scores": {
                "hook": 4,
                "self_contained": 5,
                "value": 4,
                "ending": 4,
                "energy": 3,
                "visual_interest": 3,
                "request_fit": 4,
                "overall": 3.86,
            },
            "framing_mode": "fit_blur",
            "decision": "pending",
            "preview_path": None,
            "output_path": None,
        }
    ]

    with pytest.raises(ValidationError):
        ProjectState.model_validate(payload)
