# Harness Evolution Protocol

Status: accepted design direction. The [offline pilot](../experiments/harness-evolution/README.md) provides the planned matrix and reproduction commands.

## Motivation

[The Bitter Lesson Ate Your AI Factory](https://zmievsa.org/posts/the-bitter-lesson-ate-your-ai-factory/) (Stanislav Zmiev, 2026-10-26) argues that frontier model advances can make previously helpful prescribed workflows redundant or harmful. This is a hypothesis to test, not a universal result. Richard Sutton's [Bitter Lesson](http://www.incompleteideas.net/IncIdeas/BitterLesson.html) provides the motivating analogy, not proof about coding harnesses.

Every optional harness component must continuously earn its complexity. Build infrastructure that compounds with model intelligence rather than merely compensating for its absence. The goal is the simplest configuration meeting capability, cost, reliability, security and governance requirements.

## Component classes

| Class | Examples | Treatment |
| --- | --- | --- |
| Capability compensation | Personas, forced plans, decomposition, reviewer loops, custom orchestration | Challenge frequently; simplify or retire when evidence supports it |
| Capability enablement | Domain knowledge, memory, retrieval, enterprise tools and MCP | Measure value and improve access; not presumed immune to depreciation |
| Independent assurance | Hidden tests, invariants, independent verifiers | Keep acceptance contracts fixed; strengthen evidence |
| Mandatory governance | Authorization, isolation, auditability | Never ablate required protections |

Independent acceptance verification is not an optional harness feature. Execution-time feedback or extra review may vary, but hidden qualification oracles remain independent and identical. Better model judgment does not confer permissions or substitute for evidence.

## Controlled experiment design

Compare model generations with pinned configurations, keeping task revision, environment, base tools, permissions, budget and independent acceptance oracle identical unless the explicitly declared intervention is the variable. Model-native means the normal native agent with no *additional* optional workflow; record its built-in harness, not a claim of a bare model.

| Arm | Intervention |
| --- | --- |
| H0 | Native agent, concise task, standard development tools |
| H1 | H0 + task-relevant domain context |
| H2 | H1 + execution-time verification feedback (not hidden oracle) |
| H3 | H2 + optional custom skills |
| H4 | H3 + optional orchestration |

For the first pilot use H0, H1, H2 and a full H3+H4 arm (four arms). Follow up with separated H3/H4 and leave-one-out ablations from the full configuration to isolate components and interactions. Do not infer causal contribution from a bundled arm. Compare no-skill, explicitly invoked and auto-discovered skills as a focused follow-up.

For each arm and model, record success, unique tasks and repetitions, regressions, security violations, verifier quality, human intervention, token/cost (including delegated work), agent and wall time, aborts and missing data. Use paired task-level differences, report uncertainty and coverage; do not mistake repeated trials for independent tasks. Distinguish model uplift (fixed harness), harness uplift (fixed model), and depreciation (change in harness uplift across model generations). For a higher-is-better outcome, depreciation signal = uplift(new) - uplift(old); a negative value is not by itself a retirement decision. For cost and latency report both absolute and per-success values, including failures, and keep units explicit.

## First pilot

Reuse the three Click tasks #3004, #3013 and #3079 from [MODEL_COMPARISON.md](MODEL_COMPARISON.md), two supported pinned model versions, four arms and three repetitions = 72 planned agent executions plus separate verifier controls. All are development/evolution evidence, not sealed qualification. Exclude #3152 until its no-op-pass defect is repaired. Recheck fail-before/pass-after controls, isolate workspaces, interleave arms, freeze manifests and acceptance rules before runs. Record actual model availability and resource ceilings; report unsupported/aborted runs separately, never as model failure. Start with dry-run and one smoke trial before any expensive batch; no real calls without explicit budget authorization.

## Evidence and decision lifecycle

New model or harness release → pin manifests → compare controlled trials → collect independent Evidence → estimate marginal value → retain/simplify/retire advisory recommendation → requalify candidate on genuinely held-out and cross-repository tasks before any autonomy change.

Preserve Task → Evidence → Capability → Decision. No fifth assurance primitive, model router, runner, sandbox, or policy engine. Use Harbor and existing records/adapters. Store experimental manifests/reports outside the primitive ontology unless concrete evidence justifies a schema extension. Bind configuration identity to material instructions, skill versions, context, tools, permissions and environment; preserve task and verifier checksums and trial provenance without credentials. Never reuse a prior configuration's capability solely because a component was removed.

Predeclare risk and non-inferiority thresholds and acceptable cost/latency tradeoffs for each task family; mandatory controls are hard gates. Insufficient/contradictory evidence means investigate or retain, not automatic retirement. Keep historical evidence immutable. This pilot measures whether a comparison is feasible, not whether the Bitter Lesson is true or whether an agent is production-ready.

## Implementation direction

Use a small reproducible manifest validator, comparison/reporting CLI and Harbor evidence adapter enhancements only as needed. Add synthetic fixture tests for comparison validity, fingerprint differences, evidence lineage, incomplete matrices, duplicate trials, aborts, missing metrics and advisory-only outputs. Keep execution in Harbor; no new runtime. Document reproduction commands and actual limitations. See [ROADMAP.md](ROADMAP.md).
