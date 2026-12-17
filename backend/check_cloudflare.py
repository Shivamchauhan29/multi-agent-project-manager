"""Phase 1 diagnostics. The command line always runs against a mock transport."""
import asyncio
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter
from typing import Annotated, Literal

import httpx
from agents import ModelSettings, ModelTracing, OpenAIChatCompletionsModel
from openai import APIError, APITimeoutError, AsyncOpenAI, RateLimitError
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, TypeAdapter, ValidationError, field_validator

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "tests/fixtures"
MODELS = ("@cf/openai/gpt-oss-120b", "@cf/openai/gpt-oss-20b")
TIMEOUT = 30.0
Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class Item(StrictModel):
    title: Text
    outcome: Text
    acceptance: list[Text] = Field(min_length=1)

    @field_validator("acceptance")
    @classmethod
    def check_statements(cls, statements):
        normalized = {" ".join(line.casefold().split()).rstrip(".") for line in statements}
        if len(normalized) != len(statements):
            raise ValueError("Duplicate acceptance check")
        if normalized.intersection({"", "tbd", "n/a", "todo", "observable behavior in a complete sentence"}):
            raise ValueError("Unfilled acceptance check")
        return statements


class Draft(StrictModel):
    kind: Literal["draft"]
    items: list[Item] = Field(min_length=1)

    @field_validator("items")
    @classmethod
    def distinct_items(cls, items):
        if len({item.title.casefold() for item in items}) != len(items):
            raise ValueError("Duplicate requirement title")
        return items


class Clarify(StrictModel):
    kind: Literal["clarify"]
    question: Text = Field(pattern=r"^[^?]+\?$")


RESPONSE = TypeAdapter(Annotated[Draft | Clarify, Field(discriminator="kind")])


def cloudflare_client(settings, transport=None):
    account = settings.get("CLOUDFLARE_ACCOUNT_ID", "").strip()
    token = settings.get("CLOUDFLARE_API_TOKEN", "").strip()
    if not re.fullmatch("[0-9a-fA-F]{32}", account) or not token:
        return None
    return AsyncOpenAI(
        api_key=token,
        base_url=f"https://api.cloudflare.com/client/v4/accounts/{account}/ai/v1",
        max_retries=0,
        timeout=TIMEOUT,
        http_client=httpx.AsyncClient(transport=transport, follow_redirects=False, trust_env=False),
    )


async def request(client, model, instruction, prompt):
    if model not in MODELS:
        raise ValueError("Unsupported diagnostic model")
    adapter = OpenAIChatCompletionsModel(model=model, openai_client=client)
    return await adapter.get_response(
        system_instructions=None, input=f"{prompt}\n\n{instruction}",
        model_settings=ModelSettings(max_tokens=2048, extra_body={"reasoning_effort": "low", "response_format": {"type": "json_object"}}),
        tools=[], handoffs=[], output_schema=None, tracing=ModelTracing.DISABLED,
    )


def daily_limit(error):
    # The SDK unwraps OpenAI-style "error" objects. Workers AI can also send an errors array.
    body = error.body
    if not isinstance(body, dict):
        return False
    errors = body.get("errors")
    details = errors if isinstance(errors, list) else [body]
    return any(isinstance(item, dict) and str(item.get("code")) == "3036" for item in details)


async def check_case(client, instruction, case, *, review=False):
    start = perf_counter()
    row = {"case": case["id"], "model": case["model"], "kind": None, "tokens": None}
    try:
        response = await request(client, case["model"], instruction, case["prompt"])
        row["tokens"] = response.usage.total_tokens or None
        messages = [item for item in response.output if item.type != "reasoning"]
        if len(messages) != 1 or messages[0].type != "message":
            raise ValueError("Expected one message")
        parts = messages[0].content
        if len(parts) != 1 or parts[0].type != "output_text":
            raise ValueError("Expected one text response")
        parsed = RESPONSE.validate_json(parts[0].text)
        if review:
            row["answer"] = parsed.model_dump()
        row["kind"] = parsed.kind
        count = len(parsed.items) if isinstance(parsed, Draft) else 0
        expected = case["expected"]
        matches = parsed.kind == expected["kind"] and count == expected["item_count"]
        row["items"] = count
        row["verdict"] = "match" if matches else "mismatch"
    except APITimeoutError:
        row["verdict"] = "timeout"
        row["guidance"] = "Check connectivity before retrying manually."
    except RateLimitError as error:
        if daily_limit(error):
            row["verdict"] = "daily_quota"
            row["guidance"] = "Resume manually after the daily reset at 00:00 UTC (05:30 IST)."
        else:
            row["verdict"] = "rate_limit"
            delay = error.response.headers.get("retry-after", "")
            row["guidance"] = (f"Retry manually after {delay} seconds."
                               if delay.isdecimal() else "Wait briefly before retrying manually.")
    except APIError as error:
        row["status"] = getattr(error, "status_code", None)
        row["verdict"] = "provider_error"
    except ValidationError as error:
        row["verdict"] = "invalid_output"
        row["errors"] = [item["type"] for item in error.errors(include_input=False)][:6]
    except ValueError:
        row["verdict"] = "invalid_output"
        row["errors"] = ["unexpected_message"]
    row["latency_ms"] = round((perf_counter() - start) * 1000, 2)
    return row


async def check_batch(client, instruction, cases):
    for case in cases:
        row = await check_case(client, instruction, case)
        yield row
        if row["verdict"] == "daily_quota":
            break


def completion(model, content):
    return httpx.Response(200, json={
        "id": "simulated", "object": "chat.completion", "created": 0, "model": model,
        "choices": [{"index": 0, "finish_reason": "stop",
                     "message": {"role": "assistant", "content": content}}],
    })


async def simulate():
    suite = json.loads((FIXTURES / "Phase_1_Prompts.json").read_text())
    replies = json.loads((FIXTURES / "cloudflare_simulated.json").read_text())
    cases = suite["cases"]
    if len(cases) != 10 or len(replies) != 10 or {case["id"] for case in cases} != set(replies):
        raise ValueError("Expected ten distinct cases matching the simulated replies")

    by_prompt = {case["prompt"] + "\n\n" + suite["instruction"]: replies[case["id"]] for case in cases}

    def respond(req):
        payload = json.loads(req.content)
        return completion(payload["model"], json.dumps(by_prompt[payload["messages"][0]["content"]]))

    settings = {"CLOUDFLARE_ACCOUNT_ID": "0" * 32, "CLOUDFLARE_API_TOKEN": "simulation"}
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    path = ROOT / "reports/phase-1" / f"cloudflare-simulated-{stamp}.jsonl"
    failures = 0
    async with cloudflare_client(settings, httpx.MockTransport(respond)) as client:
        with path.open("x") as log:
            async for row in check_batch(client, suite["instruction"], cases):
                print(json.dumps({"mode": "simulated", **row}), file=log, flush=True)
                print(row["case"], row["model"], row["kind"], row["verdict"], row.get("guidance", ""))
                failures += row["verdict"] != "match"
    print("Simulated diagnostics:", path.relative_to(ROOT))
    return int(failures > 0)


if __name__ == "__main__":
    raise SystemExit(asyncio.run(simulate()))
