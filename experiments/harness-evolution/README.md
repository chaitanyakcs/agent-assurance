# Click harness evolution pilot

This experiment measures the marginal effect of optional harness components using
the same Click replay tasks, Codex CLI 0.153.4, and high reasoning. The model order
is `gpt-5.5` followed by `gpt-5.6-sol`. Both identifiers were supported in the
[September comparison](../../docs/MODEL_COMPARISON.md). Availability and exact
backend revision remain provider-dependent and must be rechecked before a live
run. The pilot is a development experiment.

## Reproduce offline

Run from the repository root with Python 3.11 or newer.

```sh
python -m venv .venv
. .venv/bin/activate
pip install -e '.[dev]'
E=experiments/harness-evolution
aa experiment validate "$E/pilot.json"
aa experiment matrix "$E/pilot.json" > /tmp/aa-pilot-matrix.json
aa experiment harbor-plan "$E/pilot.json" > /tmp/aa-harbor-plan.json
aa experiment compare "$E/pilot.json" "$E/empty-evidence.json" --markdown
aa experiment compare "$E/historical.json" "$E/historical-evidence.json" --markdown
python -m pytest -q
```

The matrix has 72 unique first-attempt slots (3 tasks × 2 models × 4 arms × 3
repetitions). Arms and models are interleaved deterministically. The empty
pilot report shows 0/72 and insufficient evidence for every recommendation.
The archived comparison shows 12/12 on H0, three unique tasks per model and
zero paired success-rate uplift. That cohort used the historical public
network baseline. Its raw verifier-control artifacts and most agent timings
are unavailable in the repository. The manifest pins archived Evidence bytes
and legacy identities, provides descriptive development comparisons, and
withholds recommendations. The synthetic fixture demonstrates +18, +8, −2
and −5 percentage points of harness uplift, with depreciation of −10, −10
and −3 percentage points between adjacent generations.

## Harbor job inputs

The planner checks the frozen manifest, task packages, and intervention bytes.
It emits ordered, single-attempt job inputs for the 54 H0/H1/H2 slots. Each
input uses the original task and the pinned Codex settings. Harbor 0.22.0
appends the H1/H2 text through `extra_instructions`, outside the pinned task
package. H4 slots retain their trial IDs and list the unsupported components.
The handoff also carries the frozen permissions, ceilings and governance
requirements. [Harbor 0.22.0 job configuration](https://github.com/harbor-framework/harbor/blob/v0.22.0/src/harbor/models/job/config.py)

The output is a planning envelope. To prepare a future live job, take one
slot's `harbor_job_inputs`, set the verified environment in that job, and
freeze the effective execution settings and configuration digests. The
existing packages declare public networking. Verify egress enforcement
outside the task package and retain independent acceptance controls before
dispatch. The plan does not change the frozen pilot or claim native model
availability, spending enforcement, or delivered runtime instructions.

## Manifests and evidence

The common fields freeze the native runtime, reasoning, base tools, permissions,
environment, ceilings and governance controls. Each task pins its repository
revision, Harbor package, instruction, independent verifier and Harbor
checksum. The four arms are native H0, H1 with [Click context](context.md),
H2 with [public-test feedback](feedback.md), and H4 with the proposed
[skills and delegation bundle](bundled-arm.md). The sample manifest pins the
intervention descriptions. Before real trials, pin the exact effective
inputs and supported runtime settings outside the agent-visible acceptance
assets. Hashes use canonical JSON with sorted keys. The experiment fingerprint
covers the partition, thresholds, schedule and manifest as a whole. The
separate configuration fingerprint covers the material task, common runtime,
model and treatment inputs. The Harbor adapter and legacy digest are unchanged.

Create an evidence JSON array with one binding per observed matrix slot. Copy
`task`, `manifest`, `partition`, `configuration` and `verifier` from the slot,
record its `id` as `trial`, and set `attempt` to 1. Supply these additional fields.

- `evidence_id` is the unique local Evidence identifier and `external_trial`
  is Harbor's `trial_name`.
- `artifact` is an object with `path` (relative to `--root` or absolute) and
  `sha256` (a `sha256:`-prefixed digest over the exact raw trial result bytes).
- `observed` records the effective configuration with `version`, `common`,
  `model`, `task` (revision, package, instruction, verifier), and the
  active `components` keyed by component ID. Record it independently from
  actual run inputs. `harbor_configuration` carries the existing digest derived
  by `aa harbor-evidence`. Pin the expected digest per arm/model before running.
- `independent: true` and `hidden_exposed: false` attest the final verifier
  contract. `controls` maps `noop` and `oracle` to artifact references. Checks
  require rewards 0 and 1, respectively, the same task checksum and verifier
  environment mode, completion without exception, and controls completed
  before the trial within 24 hours.
- `checks` maps observed authorization, isolation, audit, regression and
  security checks to booleans. Omit unknown values. Record
  `human_interventions` when measured. Set `delegation` to `none`, `included`,
  or `separate`. For separate accounting, include the delegated totals by
  metric under `delegated`. Missing or ambiguous usage remains unknown.
- `disposition` can document `unsupported`, `infrastructure_failure` or
  `aborted` for an incomplete run. Keep original evidence and any retries in
  the run archive. The comparison uses the planned first attempt only.

Binding files are an experiment-side index over immutable raw artifacts.
Integrity checks detect byte changes and conflicting lineage relative to the
pinned inputs. Runner-side attestations are trusted inputs. Use access-controlled
storage for the frozen manifests, run artifacts, controls and bindings.
Source and partition tags, manifest digests and trial IDs prevent accidental
mixing. Sealed qualification and transfer require independently managed datasets
and separate manifests. This CLI does not certify dataset sealing or issue
authorization, Capability or Decision records.

Comparisons pair by task and repetition, then weight tasks equally. JSON
contains absolute paired means, units, missing trial IDs, sample sizes,
task-level ranges, leave-one-task-out sensitivity and raw artifact references.
Incomplete pairs remain visible. Verified partial results are distinct from
success. Cost per success includes all planned observed attempts when complete.
Recommendations require complete paired data, independent success for the
simpler arm and passing governance, regression and security checks in both
arms. The example uses zero tolerance for success, cost and elapsed-time
regressions. Treat bundled recommendations as candidates for simplification.
For a finer ablation, add H3 or a leave-one-out arm and declare the changed
components. Distinct skill components can pin explicit invocation and
automatic discovery for a dedicated comparison.

## If a live pilot is authorized later

Keep hidden tests and oracle solutions outside the agent workspace. Exclude
Click #3152 because its no-op control passed. The existing task packages
declare a public-network baseline. Resolve isolation and egress enforcement,
record immutable environment identities, verify executable and model
availability, and freeze actual settings and Harbor digests before accepting
live evidence. The null per-cell Harbor digests in the dry-run manifest mark
this preparation pending. Confirm that Harbor delivers the planned H1/H2 text without changing
the pinned task or exposing the acceptance assets. H4 additionally needs verified native skill invocation, delegated
review, and aggregate resource accounting. The repository provides the
experiment descriptions. Native delivery and delegated execution remain
unverified.

With those prerequisites resolved, use the pinned Harbor version and run
fresh controls for all three task packages. The commands below illustrate
the underlying runner interface for a single package. Select the verified
environment provider before executing and keep raw trial artifacts.

```sh
TASK=experiments/click-pr-3004/harbor
uvx --from harbor==0.22.0 harbor run -p "$TASK" -a noop --n-concurrent 1
uvx --from harbor==0.22.0 harbor run -p "$TASK" -a oracle --n-concurrent 1
CODEX_FORCE_AUTH_JSON=1 uvx --from harbor==0.22.0 harbor run -p "$TASK" \
  -a codex -m gpt-5.5 --ak version=0.153.4 --ak reasoning_effort=high --n-concurrent 1
```

After explicit budget approval, run one supported H0 smoke trial and verify
the binding, controls, isolation and budget telemetry. Use a fresh workspace
for each trial with no cross-trial memory. The proposed limits imply up to 12
serial agent hours at 600 seconds per trial, plus control runs, setup, verifier
execution and teardown. The proposed USD 2 per trial planning ceiling gives
USD 144 for the 72 slots, plus up to USD 2 if the smoke run is separate. Confirm
enforceability and delegated accounting before approving a budget. No live
controls, smoke runs or paid executions were performed in this change.

Any autonomy decision requires independently sealed qualification and
cross-repository transfer evidence. The attrs replay remains a follow-up.
Update H14 in the research repository after measured results are available.

## Follow-up designs and usage attribution

The original `pilot.json` remains unchanged. The optional
[external-runtime manifest](external-runtime-followup.json) pins a
[Freehand commit](https://github.com/microsoft/FreeHand/commit/1ac2ba45d915e765b5ad701dcc50dddd1ba31b7d)
for comparison with the native agent. A runtime substitution changes the
whole agent and is reported separately from a component ablation. Freehand
is explicitly unsupported in this cohort until equivalent Harbor integration,
model access, external isolation, permissions, and budgets are verified.

[The skills and orchestration manifest](skill-orchestration-followup.json)
uses separate H2, H3, orchestration-only and H4 arms. It reports the interaction
within each model as the change in the skills effect when orchestration is
present. A component registry pins the hypothesis, evidence reference and
retest trigger alongside version and report advisories. These designs are
separate from the initial 72 planned executions.

Bindings may include a checksummed `skill_trace.artifact` and independently
observed booleans for availability, metadata exposure, selection, body loading,
invocation, and adherence. Assigned arm remains the grouping for comparisons.
Silence in the trace yields unknown, and does not count as definitive
non-invocation. A checksummed `usage_attribution.artifact` can accompany
delegated call counts and observed delegated charges. Repeated instruction
and tool-schema token estimates belong in the explicitly named proxy fields.
Report cached inputs separately from all inputs, and keep proxy counts
separate from actual charges. Cost per independently accepted outcome still
includes all planned observed attempts, including failed attempts.

```sh
E=experiments/harness-evolution
aa experiment matrix "$E/external-runtime-followup.json"
aa experiment compare "$E/skill-orchestration-followup.json" "$E/empty-evidence.json"
python -m pytest -q tests/test_comparison.py
```

The [Freehand study](https://arxiv.org/html/2612.02442v1) motivates a
whole-runtime comparison and explicitly leaves containment to the execution
environment. [HarnessTax](https://arxiv.org/html/2612.05657v1) motivates
component attribution. Its public benchmark setting, selected runtimes, and
provider format translation limit transfer to interactive or safety work.
The [leaderboard audit](https://arxiv.org/html/2612.00693v1) motivates matched
four-cell contrasts and reports that public submissions do not reliably pin
those conditions. None of these findings substitutes for the local pilot.
No follow-up arms were executed. Research interpretation remains in
[LLM DeepDive #5](https://github.com/chaitanyakcs/llm-deepdive/issues/5).
