# System One offline comparison

This development experiment tests decision output contracts, escalation,
accounting and provider replay. The fixture generator produces 576 synthetic
cases across verifier selection, retry, risk, escalation, test selection,
and evidence sufficiency. Each includes an authored expected result. Missing
facts, irrelevant text, and an untrusted instruction exercise escalation and
robustness. These are related variations of six decision families. Agreement
with the deterministic policy establishes fixture consistency and does not
estimate real-world model accuracy.

```sh
python experiments/system-one/benchmark.py --repetitions 2
python experiments/system-one/benchmark.py --questions > questions.jsonl
python experiments/system-one/benchmark.py --replay recorded-provider-results.jsonl
python -m pytest -q tests/test_system_one_benchmark.py
```

A provider receives the question, without its expected label. To compare an
authorized small or frontier generative model, or a Jev endpoint, request one
of the allowed choices and record each outcome as a JSON line under the same
frozen question ID and repetition. Here is an illustrative response row.

```json
{"id":"risk-000","repetition":1,"elapsed_ms":23,"result":{"choice":"low","charge_usd":0.0003,"probabilities":{"low":0.7,"high":0.2,"escalate":0.1}}}
```

Known rejected calls still count toward cost and latency. Absent charges,
latencies and probabilities remain unknown. Multiclass Brier and ten-bin ECE
use the subset with valid normalized probability vectors, whose count is
reported. Timing measures the whole synchronous call after the model is
loaded. A local checkpoint's inference charge and hosted model billing are
different measures. Energy, hardware and provisioning cost require separate
observations.

## Local Laya

Use a separately provisioned environment with the official `laya` package,
`jsonschema`, and a pinned local checkpoint containing the model and required
tokenizer assets. This command sets Hugging Face offline mode before loading.

```sh
python experiments/system-one/benchmark.py --checkpoint /path/to/local/checkpoint --limit 8
```

See the [Laya repository](https://github.com/NandhaKishorM/laya) and
[model card](https://huggingface.co/convaiinnovations/laya).
The deterministic policy scored all 576 cases per repetition with perfect
repeat agreement across two repetitions. It is the reference for checking
the fixture design, not independent adjudication. Hosted Jev and generative
results are pending. The replay mode makes no external requests.

## Decision boundary

Use deterministic checks for enforceable rules such as permissions, retry
limits, and required evidence. Consider a typed model for a bounded judgment
with independently adjudicated labels, calibrated confidence and a measured
escalation policy. Escalate missing facts or unsupported responses. A richer
model can interpret ambiguous context, but its response does not grant
authority, satisfy an independent verifier, or establish qualification.

### Verification in this change

The adapter also ran three local interface cases through Laya 0.5.12 and
PyTorch 2.15.0 using a deliberately zero-weight checkpoint. All three responses
validated against the task choices. This verifies the API, not learned
accuracy or calibration. The full public checkpoint download repeatedly
timed out before it could be verified. A comparable report still needs the
trained local checkpoint and independently recorded small and frontier
generative-model outcomes. Preserve pinned provider/model IDs and charges
with those replay records. The optional Jev baseline needs separate access.

## Trained Laya run

A later run used the official English checkpoint from
[ed6524f](https://huggingface.co/convaiinnovations/laya/tree/ed6524f5ce8961e6b8dbd25004fa9b8ac8e80ec5)
after verifying the complete weight file against its published SHA-256.
The [run record](reports/laya-cpu-run.json) pins the device and package versions.
Two passes through 576 synthetic cases produced 1,152 valid decisions. Laya
matched 542 labels (47.0%), correctly escalated 304 of the 600 cases that
required it, and escalated unnecessarily 146 times. Repeat agreement was
576/576. Per-call CPU latency was 125.2 ms p50 and 136.7 ms p95 on this host;
model loading and provisioning are outside those times. No provider billing
was observed. Multiclass Brier was 0.6594 and the ten-bin ECE was 0.1543 on
this fixture distribution. The package clamped an out-of-range temperature
for choices with at least 11 options. Every case in this run had three.

The deterministic policy's 1,152/1,152 result is expected on a suite authored
from that policy. It shows that the fixture can distinguish policy rules
from model decisions, and supplies no external validity. The learned model
missed many evidence-sufficiency and escalation labels even though every
response was shaped correctly. Those results do not generalize to other
states, prompts or model families.

```sh
OMP_NUM_THREADS=4 python experiments/system-one/benchmark.py \
  --checkpoint /path/to/verified/checkpoint --repetitions 2 \
  --observations local-observations.jsonl
python experiments/system-one/benchmark.py --repetitions 2 \
  --replay experiments/system-one/reports/laya-cpu-observations.jsonl
```

The [summary](reports/laya-cpu-summary.json) preserves exact counts by
decision family. The recorded samples allow scoring without loading a
checkpoint or contacting a provider. The small and frontier generative
baselines still need pinned recorded responses and observed usage. Hosted
Jev remains optional.

## Offline generative baseline handoff

Generate one request stream for each exact model snapshot selected in the
experiment plan. The same fixtures and allowed choices feed both adapters.
The stream contains the request body, question ID and repetition. Keep those
fields with the original provider response body and measured request time.
[OpenAI Responses structured outputs](https://developers.openai.com/api/docs/guides/structured-outputs)
 · [Anthropic Messages structured outputs](https://platform.claude.com/docs/en/build-with-claude/structured-outputs)

```sh
python experiments/system-one/provider.py requests --provider openai \
  --model "$OPENAI_MODEL_ID" --repetitions 2 > requests.jsonl
python experiments/system-one/provider.py normalize --provider openai \
  --model "$OPENAI_MODEL_ID" --repetitions 2 --responses recorded.jsonl > replay.jsonl
python experiments/system-one/benchmark.py --repetitions 2 --replay replay.jsonl
```

Use `--provider anthropic` with the corresponding pinned snapshot for an
Anthropic baseline. Keep `--limit` and `--repetitions` consistent across
export, import and scoring. Each recorded line supplies `id`, `repetition`,
`provider`, `requested_model`, `elapsed_ms`, and the raw JSON `response`.
A measured `charge_usd` is optional. Preserve refusals, errors and incomplete
responses in the record. The importer rejects duplicate slots and model
drift. The scorer tracks missing slots, and calibration remains unavailable
for choice-only responses. Both commands work entirely with local files.
