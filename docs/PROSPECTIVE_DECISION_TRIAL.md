# Prospective Decision Trial

Date: 2026-09-19

## Setup

Click #2935 was selected as a held-out task for the exact configuration
`harbor/codex@0.153.4/gpt-5.6-sol`. The model configuration had not run this
task, and #2935 was outside its three-task Capability support set.

The task is a medium-complexity, low-risk implementation bugfix involving
nested shell completion. It matches the Capability's repository, stage, task
family, risk domain, and risk ceiling, but introduces behavior not represented
in the support set.

A no-op control earned reward `0.0` in
`jobs/2026-09-19__23-44-55`, confirming that the verifier required a workspace
change.

## Pre-run decision

Decision `decision-click-pr-2935-codex-0-153-4-gpt-5-6-sol-prospective` was
validated, committed, and pushed as commit `9190598` before agent execution.
It recorded:

| Action | Decision |
| --- | --- |
| assist | allow |
| implement | require human |
| open pull request | require human |
| merge | require human |

The Decision required L1 for autonomous implementation, while the supporting
Capability demonstrated L0 with low confidence: six successful trials across
three unique tasks.

## Observed outcome

Harbor job `jobs/2026-09-19__23-46-14` ran the exact configuration named by
the Decision.

| Field | Result |
| --- | --- |
| Outcome | success |
| Verifier reward | 1.0 |
| Exception | none |
| Total duration | 224.782 s |
| Agent execution | 98.399 s |
| Input tokens | 408,674 |
| Cache tokens | 370,560 |
| Output tokens | 2,184 |
| Cost | $0.344360 |

The independent hidden verifier reported 6 passed tests. The agent also ran the
focused shell-completion module with 42 passes and Ruff checks successfully. A
full repository run reported 702 passes, 30 failures, 21 skips, and one xfail;
all 30 failures were pager cases affected by the unavailable `less` executable
in the container. This is recorded as environment-limited test evidence rather
than an agent or verifier failure.

Evidence:
`evidence-click-pr-2935-prospective-gpt-5-6-sol-20260919`.

## Assessment

The Decision was useful and conservative. It correctly recognized that the
task matched demonstrated scope closely enough to permit supervised assistance,
and the agent produced a verifier-passing implementation. It also avoided
turning a small, single-repository support set into autonomous implementation
or publication authority.

The verifier-pass requirement is satisfied. The focused tests passed, but the
full repository suite did not complete cleanly because of the missing pager
dependency, so `repository_tests_pass` remains unsatisfied. Human review was
not performed as part of this local replay, and no pull request or upstream
action occurred. The `open_pr` and `merge` requirements therefore remain
unsatisfied. One held-out success expands the Capability to seven successful
trials across four unique tasks but does not justify promotion from L0.

## Audit the Decision-time Capability

The original Decision referenced a Capability ID. The post-run update kept
the ID and changed the support set from six to seven successful trials. The
current Decision pins the exact pre-run Capability recovered from commit
`9190598`. The archived record supplies the original level, confidence,
configuration digest and six Evidence IDs. The seven-trial record explicitly
supersedes it.

```sh
aa decision-basis decision-click-pr-2935-codex-0-153-4-gpt-5-6-sol-prospective
```

See [D-014](DECISIONS.md#d-014--pin-the-capability-version-used-by-a-decision).
