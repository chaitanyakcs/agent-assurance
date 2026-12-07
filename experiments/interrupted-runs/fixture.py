"""Evaluate fixed interruption traces without executing an agent or allocating resources."""

from dataclasses import asdict, dataclass
import hashlib
import json


@dataclass(frozen=True)
class Event:
    sequence: int
    time: int
    actor: str
    attempt: str
    kind: str
    key: str
    value: str | None = None


WORK = "synthetic-work-001"
CONFIGURATION = "synthetic-config-v1"
ARTIFACT = "sha256:" + hashlib.sha256(b"synthetic committed result").hexdigest()


def recovery(receipts, transcript, configuration):
    """Check persisted state independently of the current session projection."""
    commits = {event for event in receipts if event.kind == "artifact_persisted"
               and event.actor == "artifact-store" and event.attempt == "attempt-1"}
    current = [event for event in commits if event.key == WORK]
    if len(current) != 1:
        return {"outcome": "conflicting" if current else "unknown", "artifact": None,
                "replay_safe": False, "transfer_qualified": False, "repeat_commit": None}
    receipt = current[0]
    outcome = "recovered" if receipt.value == ARTIFACT else "unknown"
    return {
        "outcome": outcome,
        "artifact": receipt.value if outcome == "recovered" else None,
        "transcript_agrees": ARTIFACT in transcript,
        "replay_safe": outcome == "recovered" and configuration == CONFIGURATION,
        "transfer_qualified": False,
        "repeat_commit": False if outcome == "recovered" else None,
    }


def observe_resources(events, at):
    """Count only independently observed capacity; retain gaps explicitly."""
    timeline = sorted(set(event for event in events if event.time <= at),
                      key=lambda event: event.sequence)
    if len({event.sequence for event in timeline}) != len(timeline):
        return {"integrity": "conflicting", "resources": {}, "effect": "unknown"}
    if any(first.time > second.time for first, second in zip(timeline, timeline[1:])):
        return {"integrity": "conflicting", "resources": {}, "effect": "unknown"}
    kinds = {event.kind for event in timeline if event.actor == "runner"}
    effect_observations = {
        event.value for event in timeline
        if event.kind == "effect_observed" and event.actor == "external-observer"
    }
    effect = (next(iter(effect_observations)) if len(effect_observations) == 1
              else "unknown")
    keys = sorted({event.key for event in timeline if event.kind in {
        "allocate_requested", "no_allocation_observed", "allocation_observed",
        "cleanup_requested", "cleanup_timeout", "release_observed", "present_observed",
    }})
    resources = {}
    for key in keys:
        related = [event for event in timeline if event.key == key]
        seen = [event for event in related if event.actor == "observer"]
        starts = [event.time for event in seen if event.kind == "allocation_observed"]
        ends = [event.time for event in seen if event.kind == "release_observed"]
        present = [event.time for event in seen if event.kind == "present_observed"]
        no_allocation = any(event.kind == "no_allocation_observed" for event in seen)
        if len(starts) > 1 or len(ends) > 1 or (ends and starts and ends[0] < starts[0]):
            status, resource_seconds = "conflicting", None
        elif ends and any(time >= ends[0] for time in present):
            status, resource_seconds = "conflicting", None
        elif no_allocation and not (starts or ends or present):
            status, resource_seconds = "not_allocated", 0
        elif ends:
            status = "released"
            resource_seconds = ends[0] - starts[0] if starts else None
        elif present and starts:
            status, resource_seconds = "present_at_last_check", None
        else:
            status, resource_seconds = "unknown", None
        resources[key] = {
            "status": status,
            "resource_seconds": resource_seconds,
            "confirmed_present_seconds_lower_bound": max(present) - starts[0]
            if status == "present_at_last_check" else None,
            "released_at": ends[0] if status == "released" else None,
            "release_reason": next((event.value for event in seen
                                    if event.kind == "release_observed"), None)
            if status == "released" else None,
            "cleanup_timeout": any(event.kind == "cleanup_timeout" for event in related),
            "cleanup_owner": next((event.actor for event in reversed(related)
                                   if event.kind == "cleanup_requested"), None),
        }
    return {
        "integrity": "observed",
        "execution": "cancelled" if "execution_cancelled" in kinds else "unknown",
        "resources": resources,
        "effect": effect,
        "cost": None,
    }


def _trace(*steps):
    return [Event(index, time, actor, "attempt-1", kind, key, value)
            for index, (time, actor, kind, key, value) in enumerate(steps, 1)]


def scenarios():
    cancel = (2, "runner", "execution_cancelled", WORK, None)
    request = (0, "runner", "allocate_requested", "resource-a", None)
    allocated = (1, "observer", "allocation_observed", "resource-a", None)
    present = (3, "observer", "present_observed", "resource-a", None)
    return {
        "before_allocation": _trace(
            request, cancel, (3, "observer", "no_allocation_observed", "resource-a", None)
        ),
        "before_id_delivery": _trace(
            request, allocated, cancel, present,
            (7, "observer", "release_observed", "resource-a", "expired"),
        ),
        "after_id_delivery": _trace(
            request, allocated, (1, "runner", "allocation_id_returned", "resource-a", "id-a"),
            cancel, (3, "runner", "cleanup_requested", "resource-a", None),
            (4, "observer", "release_observed", "resource-a", "destroyed"),
        ),
        "cleanup_timeout": _trace(
            request, allocated, (1, "processor", "effect_started", "effect-a", None),
            cancel, (3, "runner", "cleanup_requested", "resource-a", None),
            (4, "runner", "cleanup_timeout", "resource-a", None),
            (5, "observer", "present_observed", "resource-a", None),
            (6, "reconciler", "cleanup_requested", "resource-a", None),
            (9, "observer", "release_observed", "resource-a", "reconciled"),
            (10, "external-observer", "effect_observed", "effect-a", "committed"),
        ),
        "missing_observation": _trace(
            request, allocated, cancel, (3, "runner", "cleanup_requested", "resource-a", None)
        ),
    }


def run():
    persisted = Event(1, 1, "artifact-store", "attempt-1", "artifact_persisted", WORK, ARTIFACT)
    return {
        "source": "synthetic",
        "partition": "development",
        "work_id": WORK,
        "configuration": CONFIGURATION,
        "resume_attempt": "attempt-2",
        "interrupted_receipt": asdict(persisted),
        "recovery": recovery([persisted], "Acknowledgement was not delivered.", CONFIGURATION),
        "transcript_only": recovery([], f"Completed {ARTIFACT}.", CONFIGURATION),
        "scenarios": {
            name: {
                "early": observe_resources(events, 5),
                "final": observe_resources(events, 10),
                "trace": [asdict(event) for event in events],
            }
            for name, events in scenarios().items()
        },
    }


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
