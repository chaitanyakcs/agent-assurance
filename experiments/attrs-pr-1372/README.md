# attrs PR 1372 Replay

This package replays [attrs PR #1372](https://github.com/python-attrs/attrs/pull/1372)
at its pre-change commit. It tests whether `optional()` preserves the instance
and field context required by a wrapped `Converter`.

Fail-before/pass-after validation on 2026-09-09:

- pre-change source: the held-out test failed with missing `instance` and
  `field` arguments;
- historical source fix: the held-out test and existing converter tests passed,
  34 tests total.

Harbor validation lineage for task checksum
`311b55eb8a1586658c5aab4f0cd539fe4ec915d9360268cc52cc4ef2cfb23793`:

- Oracle reward `1.0`: `jobs/2026-09-09__15-43-26`;
- Codex 0.153.4 with `gpt-5.5` reward `1.0`:
  `jobs/2026-09-09__15-59-14`;
- fresh no-op reward `0.0`: `jobs/2026-09-20__08-05-43`.

The `gpt-5.5` result is historical Evidence for its exact configuration. It
does not establish a Capability for `gpt-5.6-sol` or transfer the Click
Capability to attrs.

A prospective `gpt-5.6-sol` Decision was committed before execution as
`053ed5a`. The subsequent trial passed and produced repository-specific
Evidence and an L0 attrs Capability. See
`docs/CROSS_REPOSITORY_PROSPECTIVE_TRIAL.md` for the calibration assessment.

The agent sees the behavioral instruction, not the historical patch or hidden
test.
