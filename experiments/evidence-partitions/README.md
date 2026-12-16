# Evidence partition audit

Run from the repository root after installing the package.

```sh
python experiments/evidence-partitions/audit.py
python -m pytest -q tests/test_evidence_partitions.py
```

The index binds 37 archived Evidence records by ID, task and byte digest. The
Click archive and early attrs exploratory run are development records. The
predeclared attrs #1372 prospective run is archived transfer evidence for
that original configuration and scope. The four Click #3152 observations
remain visible but excluded because its no-op control passed. Counts are by
exact configuration digest and partition, with legacy unidentified records
reported separately. Success requires an independent passing verification.
No partition gets a combined score or implicit qualification credit.

The two public Click candidates are the Pyright compatibility and wheel
license-metadata exercises. They are screening candidates only. A curator
still needs to provision private verifier packages, prove fail-before and
pass-after, and freeze the tested task identity and release record outside
agent access. Existing public task identifiers and the retrospective corpus
cannot establish a seal. The index can quarantine a task that leaks into
development. A matching curated seal and control outcomes are trusted
inputs, not a cryptographic claim about curator independence.

attrs remains suitable for a transfer suite. The first package has archived
no-op and Oracle controls. Three further public candidates cover field
transformation, initialization argument propagation, and optional-validator
typing. Their packages and controls are pending. See the candidate URLs in
[index.json](index.json) and the [first attrs trial](../../docs/CROSS_REPOSITORY_PROSPECTIVE_TRIAL.md).

A material change to model, runtime, instructions, context, tool surface,
orchestration, permissions, network policy, or an agent-visible verifier
creates a distinct configuration. Qualification for that configuration must
come from genuinely sealed evidence. Future operational records have a
separate partition. The report shows the pre-existing advisory Decisions
next to partition counts for context. These retrospective totals do not
alter the exact Decision-time basis or permissions.

## Public reference controls

The two public candidates now have pinned before and after revisions and
local screening results in the index. These checks are separate from the
future curator's private verifier.

- **Click #2855.** Isolate the return expressions of `get_buffer` in
  `src/click/_winconsole.py` with a typed buffer-view stub. Check the same
  expression with Pyright 1.1.394 and the Windows platform target. The old
  expression produces two diagnostics and its historical replacement produces
  zero. A whole-project Pyright run on this macOS host reported the same
  unrelated baseline diagnostics in both revisions. It was not a successful
  Windows suite run.
- **Click #3070.** Parse the build-system requirement in each revision and
  attempt local wheel builds with Flit 3.10.1 and 3.11.0. The old release
  accepts 3.10.1 even though that backend fails to parse the license
  metadata. The new release rejects the incompatible backend in its build
  requirements. With 3.11.0 the wheel includes `License-Expression:
  BSD-3-Clause` and the packaged license file. Both revisions build with
  3.11.0. Testing a modern backend alone would miss the declared-minimum
  regression.

No agent saw either verifier during a run. Public screening does not establish
sealed qualification. The private curation and isolation step remains open.

## Private curator handoff

Keep the candidate package and the handoff in access-controlled storage.
From the repository root, run the preflight on the curator's Harbor package.

```sh
python experiments/evidence-partitions/prepare_qualification.py \
  "$PRIVATE_PACKAGE" --after "$AFTER_COMMIT" > "$PRIVATE_HANDOFF"
```

The package must contain `task.toml`, `instruction.md`, `environment/`,
`tests/` and `solution/`. Task metadata records the private task ID,
repository and before revision. The handoff pins both revisions, the
evidence index, and the instruction, environment, verifier, solution and
package bytes. It excludes paths on the curator's machine and file contents.
Known task IDs and publicly screened revisions are rejected.

Review the candidate's upstream exposure and package build context
independently. Before release, the curator must demonstrate that the no-op
fails and the oracle passes on the pinned package, confirm that verifier and
solution assets are isolated from the agent, and retain the acceptance
artifacts. The preflight always emits a pending handoff. The archive's
qualification audit still requires a separate independently curated seal.

## Process requirements

For tasks covered by a process contract, the audit checks independent
receipts, reports process adherence separately from artifact outcome, and
excludes qualification evidence when mandatory checks are unresolved. See
the [process adherence pilot](../process-adherence/README.md) for the
additional seal fields and deterministic fixture commands.
