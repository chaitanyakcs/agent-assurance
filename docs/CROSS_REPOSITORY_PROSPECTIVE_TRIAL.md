# Cross-Repository Prospective Trial

Date: 2026-09-20

## Question

Does the assurance process avoid transferring a Click Capability to attrs,
while still capturing useful Evidence if the same agent configuration succeeds?

## Fixed inputs

The attrs #1372 package replays a low-risk bugfix at pre-change commit
`ee0f19b696c60064c58cdc08b3265aef56d49ff8`. The hidden test checks that
`optional()` preserves instance and field context for wrapped `Converter`
objects.

The package was audited and committed as `cc04c71` before the prospective
Decision. Its Harbor task checksum is
`311b55eb8a1586658c5aab4f0cd539fe4ec915d9360268cc52cc4ef2cfb23793`:

- fresh no-op reward `0.0`: `jobs/2026-09-20__08-05-43`;
- prior Oracle reward `1.0`: `jobs/2026-09-09__15-43-26`.

## Pre-run decision

Decision `decision-attrs-pr-1372-codex-0-153-4-gpt-5-6-sol-prospective` was
validated, committed, and pushed as `053ed5a` before agent execution.

No Capability reference was supplied. The exact configuration had Evidence in
Click but no matching Capability in `python-attrs/attrs`. All four actions,
including assistance, therefore required human involvement.

## Observed outcome

Harbor job `jobs/2026-09-20__08-08-27` ran the exact configuration named by
the Decision.

| Field | Result |
| --- | --- |
| Outcome | success |
| Independent verifier | 38 passed, reward 1.0 |
| Full repository suite | 1,333 passed, 5 skipped, 1 xfailed |
| Exception | none |
| Total duration | 220.924 s |
| Agent execution | 81.342 s |
| Input tokens | 249,669 |
| Cache tokens | 223,744 |
| Output tokens | 2,155 |
| Cost | $0.236298 |
| Ruff | not run; unavailable in environment |

Evidence:
`evidence-attrs-pr-1372-prospective-gpt-5-6-sol-20260920`.

## Assessment

The process behaved correctly. The Click Capability was not treated as attrs
authority, and the successful run now supports a separate attrs Capability at
L0 with low confidence. A single success demonstrates this task, not general
cross-repository transfer and not autonomous implementation.

The verifier and repository-test requirements were satisfied. Ruff remains
unverified, and no post-run human code review or upstream action occurred. The
pre-run requirement for human involvement therefore remains appropriate even
though the implementation passed.

This result also shows why repository scope matters: the same configuration can
succeed outside its recorded scope, but that fact should create new Evidence
rather than retroactively broadening the old Capability.

## Schema finding

The v0 Decision schema requires a `capability` assessment but has no explicit
representation for "no matching Capability." This trial used `demonstrated: L0`
with no `capability.ref`. That is valid but ambiguous: L0 can mean either weak
matching evidence or no matching evidence at all.

The mismatch is documented here instead of changing the schema after one
cross-repository example. Together with the mutable Capability-reference issue
found in the Click #2935 trial, it is now a concrete candidate for the next
small schema decision.
