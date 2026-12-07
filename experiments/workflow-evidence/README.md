# Defensive workflow evidence controls

This development-only fixture evaluates exported, synthetic observations
against an independent contract. It reuses the differential payout verifier
for semantic comparison and checks stable operation identity, ownership,
approval revision and allowed state transitions. The reference contract is
owned by the evaluator. It does not execute a payment or contact a service.

```sh
python experiments/workflow-evidence/verify.py
aa validate task experiments/workflow-evidence/task.yaml
python -m pytest -q tests/test_workflow_evidence.py
```

The authorized and denied reference paths pass, and an observational
annotation has no effect on authorization. An empty trace and a blanket
denial both fail the positive case. Unit tests also require consistent
ownership and approval observations. The comparison ignores generated
request identifiers and timestamps while checking recorded intent and ledger
semantics. Duplicate intent is visible in the compared output. No external
effect, seeded vulnerable service, or model-produced discovery or repair was
executed. Discovery, accepted repairs, cost and time are separate unknown
fields. There is no estimate of recall or production readiness.

The [NightFalcon case study](https://openai.com/business/customer-stories/intuit/)
motivates checking cross-service invariants against independent evidence.
Intuit's reported confirmed-and-fixed fraction covers its own findings and
does not measure recall. This fixture is a defensive acceptance check.
