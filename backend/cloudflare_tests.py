"""Run with the isolated Cloudflare diagnostic environment."""
import json
import unittest

import httpx
from pydantic import ValidationError

from .check_cloudflare import FIXTURES, MODELS, RESPONSE, check_batch, check_case, cloudflare_client, completion, request

SETTINGS = {"CLOUDFLARE_ACCOUNT_ID": "a" * 32, "CLOUDFLARE_API_TOKEN": "fake"}
SUITE = json.loads((FIXTURES / "Phase_1_Prompts.json").read_text())
REPLIES = json.loads((FIXTURES / "cloudflare_simulated.json").read_text())


class DiagnosticTests(unittest.IsolatedAsyncioTestCase):
    def test_reject_invalid_output(self):
        item = REPLIES["C01"]["items"][0]
        for invalid in [
            {"kind": "draft", "items": []},
            {"kind": "draft", "items": [item, item]},
            {"kind": "draft", "items": [dict(item, acceptance=["TBD"])]},
            {"kind": "draft", "items": [dict(item, acceptance=["It works.", "it works"])]},
            {"kind": "draft", "items": [item], "question": "Which?"},
            {"kind": "clarify", "question": "  "},
            {"kind": "clarify", "question": "One? Two?"},
            {"kind": "clarify", "question": "Which?", "items": []},
            {"kind": "other"},
            *[{"kind": "draft", "items": [dict(item, **change)]} for change in
              ({"title": " "}, {"outcome": 1}, {"acceptance": []}, {"acceptance": [" "]}, {"extra": 1})],
        ]:
            with self.subTest(invalid=invalid), self.assertRaises(ValidationError):
                RESPONSE.validate_json(json.dumps(invalid))
        with self.assertRaises(ValidationError):
            RESPONSE.validate_json("{broken")

    async def test_configuration_and_no_fallback(self):
        for key in SETTINGS:
            self.assertIsNone(cloudflare_client({key: SETTINGS[key]}))
        async with cloudflare_client(SETTINGS, httpx.MockTransport(self.fail)) as client:
            with self.assertRaises(ValueError):
                await request(client, "other", "instruction", "prompt")

    async def test_both_models_use_only_the_instruction_and_prompt(self):
        calls = []

        def respond(req):
            case = SUITE["cases"][len(calls)]
            calls.append(case["model"])
            self.assertEqual(str(req.url), "https://api.cloudflare.com/client/v4/accounts/"
                             + "a" * 32 + "/ai/v1/chat/completions")
            self.assertEqual(req.method, "POST")
            self.assertEqual(req.headers["authorization"], "Bearer fake")
            self.assertEqual(set(req.extensions["timeout"].values()), {30.0})
            self.assertEqual(json.loads(req.content), {
                "max_tokens": 2048, "reasoning_effort": "low",
                "response_format": {"type": "json_object"},
                "model": case["model"], "messages": [
                    {"role": "user", "content": case["prompt"] + "\n\n" + SUITE["instruction"]},
                ],
            })
            return completion(case["model"], json.dumps(REPLIES[case["id"]]))

        async with cloudflare_client(SETTINGS, httpx.MockTransport(respond)) as client:
            for case in SUITE["cases"]:
                row = await check_case(client, SUITE["instruction"], case)
                self.assertEqual(row["verdict"], "match")
                self.assertNotIn(case["prompt"], json.dumps(row))
        self.assertEqual([calls.count(model) for model in MODELS], [5, 5])

    async def test_failures_are_single_attempts_and_recovery_is_explicit(self):
        case = SUITE["cases"][0]
        attempts = iter([
            httpx.ReadTimeout("timeout"), httpx.Response(429, json={"error": "limit"}),
            completion(MODELS[0], "{"), completion(MODELS[0], json.dumps(REPLIES["C05"])),
            completion(MODELS[0], json.dumps(REPLIES["C01"])),
        ])

        def respond(req):
            result = next(attempts)
            if isinstance(result, Exception):
                raise result
            return result

        async with cloudflare_client(SETTINGS, httpx.MockTransport(respond)) as client:
            for verdict in ("timeout", "rate_limit", "invalid_output", "mismatch", "match"):
                row = await check_case(client, SUITE["instruction"], case)
                self.assertEqual(row["verdict"], verdict)

    async def test_daily_limit_stops_batch_until_explicit_restart(self):
        case = SUITE["cases"][0]
        for payload in ({"errors": [{"code": 3036}]}, {"error": {"code": "3036"}}):
            calls = []

            def respond(req):
                calls.append(req.url.path)
                if len(calls) == 1:
                    return httpx.Response(429, headers={"Retry-After": "8"},
                                          json={"errors": [{"code": 3040}]})
                if len(calls) == 2:
                    return httpx.Response(429, json=payload)
                return completion(MODELS[0], json.dumps(REPLIES[case["id"]]))

            async with cloudflare_client(SETTINGS, httpx.MockTransport(respond)) as client:
                rows = [row async for row in check_batch(client, SUITE["instruction"], SUITE["cases"])]
                self.assertEqual([row["verdict"] for row in rows], ["rate_limit", "daily_quota"])
                self.assertIn("8 seconds", rows[0]["guidance"])
                self.assertIn("05:30 IST", rows[1]["guidance"])
                self.assertTrue(all(row["kind"] is None and "items" not in row for row in rows))
                self.assertEqual(len(calls), 2)
                recovered = await check_case(client, SUITE["instruction"], case)
                self.assertEqual(recovered["verdict"], "match")
                self.assertEqual(len(calls), 3)
