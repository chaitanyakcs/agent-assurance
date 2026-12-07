# Interrupted execution and cleanup evidence

This is a synthetic development experiment for issue #11. It models exact
work and attempt IDs, an artifact receipt persisted before acknowledgement,
and allocation, cancellation, cleanup, observation, and effect events. It
makes no requests to an agent, provider, sandbox, or external service.

## Reproduce

```sh
python experiments/interrupted-runs/fixture.py
python -m pytest -q tests/test_interrupted_runs.py
python -m pytest -q
```

The simulated second attempt can recover the original persisted artifact without
repeating the commit. A fresh transcript alone is insufficient, including a
transcript that asserts completion. Duplicate delivery of the same receipt is
idempotent. A conflicting, stale, or foreign receipt cannot establish recovery.
A changed agent configuration can recover the artifact as data but does not
inherit replay eligibility or qualification.

In the pre-ID cancellation trace, execution is cancelled at t=2, capacity is
still observed at t=3 and expiry is observed at t=7. The known allocation
began at t=1, so the reconciled interval is six synthetic resource-seconds.
The cleanup-timeout case uses an independent observation at t=9 after
reconciliation. A simulated processor effect is independently confirmed at
t=10. Before that confirmation, the effect remains unknown even after
cancellation. A cleanup request without an independent release observation
leaves release and final resource-time unknown. The fixture records no dollar
cost. Its counters illustrate accounting rather than measure a real allocator.

## Mapping to existing records

Use the Harbor Evidence `outcome.status` and elapsed time for the execution
boundary. Keep append-only lifecycle observations as a separate checksummed
artifact, linked from `verification[].artifact` or the experiment binding.
Each row carries a sequence, elapsed timestamp, actor, attempt and correlation
key. The work ID and artifact digest identify what a new attempt can recover.
A cleanup request, timeout, release observation, or external effect receipt has
a distinct event type. Only independent resource observations contribute to
the cleanup calculation. A conflicting sequence cannot support a claim.

Current recorded Harbor results preserve the execution outcome and phase
timings. They do not establish resource identity when allocation acknowledgement
is lost, the independent release timestamp, retained-resource billing, or the
fate of an external effect. A future adapter experiment needs those signals
from the allocator and external verifier. The fixture leaves those genuine
observations unmeasured and adds no assurance primitive or production runner.

## Sources

[Perdura](https://arxiv.org/html/2612.05288v1) reports recovery under an
interruption in its own runtime. Its result does not establish correctness
for other runtimes or guarantee exactly-once effects at arbitrary boundaries.
[Cancellation Is Not Reclamation](https://arxiv.org/html/2612.04803v1)
compares before-ID cancellation and known-ID cleanup in its OpenSandbox
Docker cohort with pinned versions and lifetime settings. Resource retention
and expiry in that study motivate the observation boundaries in this
fixture. The simulated timings here are separate from either paper's results.
