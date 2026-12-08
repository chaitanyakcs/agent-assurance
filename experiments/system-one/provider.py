"""Export model baseline requests and normalize responses already recorded elsewhere."""

import argparse
from dataclasses import asdict
import json
from pathlib import Path

from benchmark import _number, fixtures


def requests(cases, provider, model, repetitions, max_output_tokens):
    for fixture in cases:
        question = fixture.question
        prompt = ("Choose the best next step from the listed choices. "
                  "Escalate when the supplied signals are insufficient.\n"
                  + json.dumps(asdict(question), sort_keys=True))
        schema = {
            "type": "object",
            "properties": {"choice": {"type": "string", "enum": list(question.choices)}},
            "required": ["choice"],
            "additionalProperties": False,
        }
        format_options = {"type": "json_schema", "schema": schema}
        if provider == "openai":
            body = {
                "model": model, "input": prompt, "store": False, "max_output_tokens": max_output_tokens,
                "text": {"format": {"name": "decision", "strict": True, **format_options}},
            }
        else:
            body = {
                "model": model, "messages": [{"role": "user", "content": prompt}],
                "max_tokens": max_output_tokens, "output_config": {"format": format_options},
            }
        for repetition in range(1, repetitions + 1):
            yield {"id": question.id, "repetition": repetition, "provider": provider, "body": body}


def decision(response, provider, choices):
    if provider == "openai":
        if response.get("status") != "completed":
            return {"error": "incomplete_response"}
        texts = [block["text"] for item in response["output"] if item["type"] == "message"
                 for block in item["content"] if block["type"] == "output_text"]
    else:
        if response.get("stop_reason") != "end_turn":
            return {"error": "incomplete_response"}
        texts = [block["text"] for block in response["content"] if block["type"] == "text"]
    if len(texts) != 1:
        return {"error": "missing_decision"}
    value = json.loads(texts[0])
    if not isinstance(value, dict) or set(value) != {"choice"} or value["choice"] not in choices:
        return {"error": "invalid_decision"}
    return value


def normalize(cases, rows, provider, model, repetitions):
    questions = {fixture.question.id: fixture.question for fixture in cases}
    seen = set()
    for row in rows:
        identifier, repetition = row["id"], row["repetition"]
        if (identifier not in questions or type(repetition) is not int
                or not 1 <= repetition <= repetitions or (identifier, repetition) in seen):
            raise ValueError("unknown or duplicate question/repetition in response file")
        seen.add((identifier, repetition))
        if row["provider"] != provider or row["requested_model"] != model:
            raise ValueError("response envelope does not match the requested provider and model")
        elapsed, charge = row["elapsed_ms"], row.get("charge_usd")
        if not _number(elapsed) or (charge is not None and not _number(charge)):
            raise ValueError("elapsed_ms and any recorded charge must be finite and nonnegative")
        response = row["response"]
        if response.get("model") is not None and response["model"] != model:
            raise ValueError("provider returned a different model; use a pinned model ID")
        try:
            result = ({"error": "provider_error"} if response.get("error") else
                      decision(response, provider, questions[identifier].choices))
        except (KeyError, TypeError, ValueError):
            result = {"error": "malformed_response"}
        if "choice" in result and response.get("model") != model:
            raise ValueError("successful response must identify the pinned model")
        if charge is not None:
            result["charge_usd"] = charge
        yield {"id": identifier, "repetition": repetition, "elapsed_ms": elapsed, "result": result}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("requests", "normalize"))
    parser.add_argument("--provider", required=True, choices=("openai", "anthropic"))
    parser.add_argument("--model", required=True, help="Exact model ID from the experiment configuration")
    parser.add_argument("--repetitions", type=int, default=1)
    parser.add_argument("--limit", type=int)
    parser.add_argument("--max-output-tokens", type=int, default=256)
    parser.add_argument("--responses", type=Path)
    args = parser.parse_args()
    if (not args.model.strip() or min(args.repetitions, args.max_output_tokens) < 1
            or (args.limit is not None and args.limit < 1)):
        parser.error("supply a model ID and positive limits")
    if (args.mode == "normalize") != (args.responses is not None):
        parser.error("use --responses only with normalize")
    cases = list(fixtures())[:args.limit]
    try:
        if args.mode == "requests":
            rows = requests(cases, args.provider, args.model, args.repetitions, args.max_output_tokens)
        else:
            responses = (json.loads(line) for line in args.responses.read_text().splitlines() if line.strip())
            rows = list(normalize(cases, responses, args.provider, args.model, args.repetitions))
        for row in rows:
            print(json.dumps(row, allow_nan=False))
    except (KeyError, OSError, TypeError, ValueError, AttributeError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
