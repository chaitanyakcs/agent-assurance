"""Compare replay observations from isolated, synthetic payout implementations."""

from collections import Counter
from dataclasses import dataclass


@dataclass(frozen=True)
class Posting:
    account: str
    amount_cents: int


@dataclass(frozen=True)
class Observation:
    status: str
    error_code: str | None
    transfer_state: str
    postings: tuple[Posting, ...]
    outbound_intents: tuple[str, ...]
    request_id: str
    recorded_at: str


def compare(reference: Observation, candidate: Observation) -> tuple[str, ...]:
    """Report semantic mismatches while allowing generated IDs and timestamps."""
    return tuple(
        name
        for name, expected, observed in (
            ("status", reference.status, candidate.status),
            ("error_code", reference.error_code, candidate.error_code),
            ("transfer_state", reference.transfer_state, candidate.transfer_state),
            ("postings", Counter(reference.postings), Counter(candidate.postings)),
            ("outbound_intents", reference.outbound_intents, candidate.outbound_intents),
        )
        if expected != observed
    )
