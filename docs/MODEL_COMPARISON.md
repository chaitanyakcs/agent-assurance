# Codex Model Comparison

Date: 2026-09-19

## Question

How do two models behave when the Codex harness, CLI version, task, verifier,
reasoning setting, permissions, and environment are held constant?

## Protocol

The comparison used three low-risk Click bugfix replays. Each hidden verifier
first ran against an untouched pre-change workspace. All three no-op controls
earned reward `0.0`, establishing that the verifier required a change:

| Task | No-op job | Task checksum | Reward |
| --- | --- | --- | ---: |
| Click #3013 | `jobs/2026-09-09__20-36-18` | `e9485f424688c79660b983da9e5d53588f66c305d9885da13b31b076555a007d` | 0.0 |
| Click #3004 | `jobs/2026-09-19__13-22-18` | `2cb2485a4cf7bd796cf4ca441329c571016d6ee55845b28f0f4f2e4793f5c732` | 0.0 |
| Click #3079 | `jobs/2026-09-19__13-23-00` | `c94f7d9788ce82c0ac3b6a992bcead35defc8b163683d7b9205a5b9ddd9eb57b` | 0.0 |

Each model then ran twice per task through Codex CLI 0.153.4 with high
reasoning, Harbor's local Docker environment, and the public-network baseline.
The paired September 19 trials ran concurrently within each Harbor job.

Click #3152 remains excluded because its no-op control earned reward `1.0`.
Its prior Evidence is retained but cannot support a Capability or comparison.

## Results

Both models passed all six trials and all three unique tasks.

| Model | Tasks | Trials | Passes | Input tokens | Output tokens | Cost | Mean agent time |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `gpt-5.5` | 3 | 6 | 6 | 4,027,694 | 30,636 | $4.191118 | 158.3 s |
| `gpt-5.6-sol` | 3 | 6 | 6 | 2,456,051 | 18,592 | $2.187801 | 125.7 s |

With verifier outcome tied, `gpt-5.6-sol` used 39.0% fewer input tokens, 39.3%
fewer output tokens, cost 47.8% less, and spent 20.6% less time in agent
execution. It had lower mean cost and agent time on each of the three tasks.

| Task | Model | Passes | Mean input | Mean output | Mean cost | Mean agent time |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| #3004 | `gpt-5.5` | 2/2 | 337,250 | 3,662 | $0.405646 | 113.0 s |
| #3004 | `gpt-5.6-sol` | 2/2 | 325,668 | 2,386 | $0.303685 | 101.0 s |
| #3013 | `gpt-5.5` | 2/2 | 699,933 | 4,878 | $0.721651 | 161.0 s |
| #3013 | `gpt-5.6-sol` | 2/2 | 312,712 | 3,074 | $0.351560 | 125.5 s |
| #3079 | `gpt-5.5` | 2/2 | 976,665 | 6,778 | $0.968263 | 201.0 s |
| #3079 | `gpt-5.6-sol` | 2/2 | 589,646 | 3,836 | $0.438656 | 150.5 s |

## Infrastructure anomaly

The first #3079 `gpt-5.5` trial completed agent execution in 185.014 seconds
and its verifier passed immediately afterward. Harbor did not finalize the trial
for another approximately 29 minutes during post-verifier handling. The
Evidence preserves Harbor's 2,043.159-second total duration and documents the
delay. Aggregate timing above uses the explicit agent-execution phase so this
infrastructure overhead is not attributed to the model.

## Evidence and qualification

The comparison produced one Evidence record per trial. The September 9 #3013
records and the ten September 19 records are stored beside their task packages
under `experiments/click-pr-*/evidence/`.

The new `gpt-5.6-sol` Capability is deliberately L0 with insufficient evidence.
Six trials are repeat observations of only three unique tasks from one
repository. The v0 Capability schema records trial count but has no structured
field for unique task count; this mismatch is documented here rather than
changing the schema before another experiment requires it.

## Unsupported model attempt

An earlier `gpt-5.4` run was rejected by the ChatGPT-backed Codex account before
agent work began. It remains an aborted model-availability event, not a model
failure.

## Conclusion

The experiment does not distinguish capability on this small suite: both exact
configurations are 6/6. It does provide a consistent efficiency signal in favor
of `gpt-5.6-sol` for these three tasks. That model is the better candidate for
the next controlled Click replay on cost and observed agent time, while any
broader autonomy claim remains premature.
