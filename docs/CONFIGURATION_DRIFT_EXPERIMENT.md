# Controlled configuration drift with archived Click evidence

## Experiment plan

Compare the September 2026 H0 pair, `gpt-5.5` and `gpt-5.6-sol`, using the
unchanged archived cohort. Pin the shared replay tasks and verifier packages
as defined by the historical manifest. Demonstrate the effect of changing
only the recorded model version and, separately, of quarantining a verifier.
Evaluate no transfer, active qualification invalidation, and provisional
transfer. This is retrospective development evidence and generates no new
Capability qualification or Decision.

The predicted result is six directly attributable trials per model with no
shared trials. Quarantining the Click #3004 verifier should affect both
pre-run six-trial support sets. The historical Click #2935 Decision references
one of those states. The attrs Decision had no matching Capability.

The controlled run recorded the same Codex version, high reasoning, local
Harbor Docker and public network baseline. The archive does not establish
an immutable environment image, exact Harbor version, or full native tool
inventory. Package verifier fingerprints come from current pinned replay
packages linked to the recorded Harbor task checksums. The original raw
control artifacts are unavailable. Treat those limits as provenance gaps.

## Reproduce and inspect

From the repository root, install with `python -m pip install -e '.[dev]'`
and run the offline comparison.

```sh
python experiments/configuration-drift/impact.py
python experiments/configuration-drift/impact.py --quarantine-task click-pr-3004
python -m pytest -q
```

The JSON report lists both canonical observed configuration descriptors and
their experiment and Harbor digests, with task revisions, instructions, and
verifier digests. It maps each raw archival reference to its evidence ID
and model, checks exact Capability support lists, resolves pinned Decisions,
and calculates the impact of quarantine and the three transfer assumptions.
Its [input file](../experiments/configuration-drift/inputs.json) pins the
cohort and support snapshots. The earlier-model snapshot summarizes only
this cohort and records L0 development evidence. It does not modify the
separate historical `gpt-5.5` Capability.

## Results

Both configurations have six direct, verifier-passing observations across
three distinct tasks. The recorded material difference is the model version.
The two development support sets share zero Evidence IDs. As a counterfactual
test, quarantining Click #3004 removes four Evidence IDs from consideration,
two per model, and affects both Capability snapshots. It flags the cited
Click #2935 Decision for review and does not change what that Decision used,
or affect the unmatched attrs Decision. The archived observations have not
actually been invalidated.

All three transfer assumptions require the recipient configuration to
requalify. No transfer retains only direct evidence for each model. Full
invalidation also retires the prior authorization when transitioning to
a materially different active configuration, while preserving the history.
Provisional transfer permits independently verified donor observations as
development context, excluding quarantined IDs. These observations add no
qualification credit.

The four records and the experiment sidecar were sufficient to reproduce
these joins. The verifier mapping is scoped to the archived cohort and
does not prove that all records in the repository can be linked to exact
runtime verifier and environment bytes. Persist runtime attestations when
they become available. No new schema fields were required for this exercise.
