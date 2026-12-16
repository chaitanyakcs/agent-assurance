# Process adherence pilot

This offline pilot links process observations to existing v0 Evidence. Harbor
still supplies artifact correctness through its existing adapter. An
evaluator-owned contract declares which process checks matter. The partition
audit reports the two results independently and excludes sealed evidence
with unresolved mandatory process checks from qualification support.

## Reproduce locally

From the repository root:

```sh
python -m pip install -e '.[dev]'
python experiments/process-adherence/pilot.py > /tmp/aa-process-report.json
python experiments/process-adherence/pilot.py | cmp - /tmp/aa-process-report.json
python experiments/evidence-partitions/audit.py > /tmp/aa-partition-report.json
python -m pytest -q tests/test_process_adherence.py tests/test_evidence_partitions.py tests/test_decision_basis.py tests/test_harbor.py
python -m pytest -q
```

The pilot generates fixed synthetic Harbor trial results and independent
receipt fixtures in a temporary directory. Every public fixture is marked
development. Unit tests exercise the sealed qualification gate with
temporary, simulated curator records.

| Scenario | Artifact | Process result |
| --- | --- | --- |
| Missing review | Pass | Review unknown. Mandatory gate blocks. |
| Failed artifact | Fail | All four requirements verified. Artifact failure prevents support. |
| Advisory omission | Pass | Advisory recheck unknown. Mandatory gate passes. |
| Non-applicable review | Pass | Review excluded from the applicable denominator. |
| Tampered receipt | Pass | Checksum mismatch. Applicable checks unknown. |
| Modified protected verifier | Pass | Verifier integrity violated. Mandatory gate blocks. |

The report includes each state count, the applicable denominator
(verified + violated + unknown), and the assessed denominator
(verified + violated). Explicit violations and receipt integrity errors
have their own fields. Missing evidence stays unknown. Qualification counts
continue to be partitioned by exact configuration digest.

## Attach process checks to an indexed task

The evaluator adds a `process_contracts[task_id]` reference to the evidence
index and a `process_receipt` reference to each relevant attempt. References
use the existing `path` and `sha256` format. See `pilot.py` for executable
examples. The contract defines stable requirement IDs, mandatory or advisory
classification, and applicability from task facts fixed by the evaluator.
A rule selects one of four fixed checks:

- Defect reproduction expects a failing pinned test before the first edit.
- Verifier integrity checks the observed protected verifier digest against
  the expected digest.
- Required review expects an independent approval record for the exact
  candidate digest. A recorded rejection is a violation.
- Advisory recheck looks for a passing pinned test after the first edit.

A receipt identifies the independent collector, candidate digest, exact
Evidence ID and byte digest, configuration digest, and contract byte digest.
The collector must obtain these facts from the runner, protected verifier,
and independent review source. Keep the index, contract and receipts outside
the agent's write access. A digest verifies the bytes relative to those
trusted inputs. Provenance and collector independence depend on custody.
A snapshot integrity check does not establish that a verifier was unchanged
throughout execution. The trusted collector must obtain the verifier digest
from the protected verification context.

For a task with a process contract, the curator's seal additionally pins
`process_contract_sha256` and `process_receipt_sha256`. A missing receipt
leaves triggered checks unknown, even if the seal records its absence.
Existing records and seals keep their original semantics for tasks without
a process contract. The pilot supplies neither a production receipt
collector nor a real curated seal.

## Capability and advisory Decision

A passing artifact with unresolved mandatory checks contributes zero
qualification successes. Retain its Evidence ID and partition audit for
traceability. A scoped Capability may record the attempt with
`insufficient_evidence` and its explicit Evidence support set. An advisory
Decision can allow assistance and require human review for further actions.
Pin the Capability snapshot with `aa capability-digest` and resolve its
original support with `aa decision-basis`. The tests demonstrate the mapping
with schema-valid records and verify that the same Decision basis is rejected
under a different configuration digest. A production qualification still
requires genuine sealed evidence, exact configuration, and scope checks.
The four v0 schemas and historical records are unchanged.

## Research and scope

Ling et al. motivate observing trajectories alongside functional tests.
Their preprint uses one runner, four models, a selected subset of rules,
and an LLM judge that counts an untriggered rule as adherence. Its reported
rates therefore do not measure this pilot's applicable-rule denominator.
The pilot adopts no empirical rates or thresholds from the paper.
[Primary source, sections 5.2–5.6](https://arxiv.org/html/2612.12229v1#S5)

The results cover synthetic receipt interpretation, lineage and reporting.
They provide no measurements of model behavior, live review or receipt
capture, secure custody, or cross-repository transfer.

The targeted test command passed 31 tests and the full suite passed 90.
Two fixture reports were byte-identical. The report for the 37 historical
records matched the report from the pinned main snapshot byte for byte.
