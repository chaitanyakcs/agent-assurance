# Differential verification experiment

**P0 — Verifier quality.** Run `python -m pytest tests/test_differential_verifier.py` from the repository root. The synthetic payout fixture compares status, error classification, state transitions, postings and sandboxed outbound intents. Generated request IDs and timestamps may differ. Posting order is immaterial in this fixture, and multiplicity still matters. The outbound intent order is part of the expected behavior.

| Control | Expected |
| --- | --- |
| Reference-equivalent behavior with different incidental metadata | Accept |
| Changed response, state, posting amount or duplicated external intent | Reject and identify the affected surface |
| Matching response with the postings and outbound intents skipped | Reject |
| Missing, stale or unavailable verifier output in a real replay | Record infrastructure or incomplete evidence and withhold credit |

Before giving a replay verdict weight, pin the verifier, normalizer, fixture and reference versions outside the candidate’s writable workspace. The scoring job should load those trusted artifacts separately from the candidate output. Use isolated or recorded effects, a held-out replay set and a separate versioned record of intentional legacy divergences. A reviewer should approve each exception with the affected case and expected behavior. Avoid treating match rate as a proxy for engineering hours saved.

**P0 — Hurdle feasibility.** Evaluate [Hurdle](https://github.com/togethercomputer/hurdle) as an execution option alongside Harbor for a small slice of the planned 30-task suite. Pick a bug fix, a refactor and an API integration using an offline fixture. Run a reference and no-op through each verifier before any agent trials. Hold the base revision, prompt, verifier and resource envelope fixed across runners. Run repeated fresh Claude Code and Codex sessions over the same slice. Record the runner, CLI and model version, attempt ID, checks, timing, cost where available, blocked operations and failure phase. Accept an adapter only if raw artifacts can be replayed through the same independent check, infrastructure failures stay separate and the existing Evidence schema can represent the result.

The repository fixture proves the control cases locally. It is a readiness check for the pilot. Runner parity, isolation and live agent outcomes need measured trial results before any qualification change.

**P1 — Workflow handoff.** The workflow owner provides a task ID, immutable repository revision, risk classification and expected checks. The execution adapter returns an attempt ID and artifact references. A separate verification step evaluates those artifacts against pinned checks and supplies a verdict and provenance for Evidence. Decision remains advisory until the relevant evaluation and policy gates support stronger autonomy. Jira, Linear and runner-specific state belong in adapters, with stable task and attempt IDs passed through the handoff.

## Sources

- [Anthropic’s Messages API migration](https://www.anthropic.com/research/migrating-api-to-rust) reports weakened assertions during the port and describes comparing behavior across the existing and replacement implementations.
- [Together AI’s Hurdle technical article](https://www.together.ai/blog/introducing-hurdle-run-agent-evals-on-your-api-skills-and-docs) describes independent checks, run guards and controlled task conditions. The proposed comparison with Harbor is an experiment.
