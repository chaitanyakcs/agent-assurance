from dataclasses import replace

import pytest

from experiments.differential_verifier import Observation, Posting, compare


@pytest.fixture
def reference():
    return Observation(
        status="accepted",
        error_code=None,
        transfer_state="pending",
        postings=(Posting("cash", -500), Posting("clearing", 500)),
        outbound_intents=("pay:operation-7:500",),
        request_id="reference-123",
        recorded_at="2026-11-30T09:00:00Z",
    )


def test_equivalent_behavior_passes_with_generated_fields_changed(reference):
    candidate = replace(
        reference,
        request_id="candidate-456",
        recorded_at="2026-11-30T09:01:00Z",
        postings=tuple(reversed(reference.postings)),
    )
    assert compare(reference, candidate) == ()


@pytest.mark.parametrize(
    ("changes", "expected"),
    [
        ({"status": "rejected"}, ("status",)),
        ({"error_code": "unexpected"}, ("error_code",)),
        ({"transfer_state": "settled"}, ("transfer_state",)),
        ({"postings": (Posting("cash", -499), Posting("clearing", 499))}, ("postings",)),
        ({"outbound_intents": ("pay:operation-7:500",) * 2}, ("outbound_intents",)),
    ],
)
def test_semantic_regressions_fail(reference, changes, expected):
    assert compare(reference, replace(reference, **changes)) == expected


def test_matching_response_without_real_work_fails(reference):
    shortcut = replace(reference, postings=(), outbound_intents=())
    assert compare(reference, shortcut) == ("postings", "outbound_intents")
