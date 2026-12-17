"""Run selected synthetic cases once against Workers AI for local review."""
import argparse
import asyncio
import json
from datetime import datetime, timezone

from dotenv import dotenv_values

from .check_cloudflare import FIXTURES, ROOT, check_case, cloudflare_client


async def main():
    suite = json.loads((FIXTURES / "Phase_1_Prompts.json").read_text())
    cases = {case["id"]: case for case in suite["cases"]}
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ids", nargs="+", choices=list(cases))
    args = parser.parse_args()
    if len(set(args.ids)) != len(args.ids):
        parser.error("Specify each case only once.")
    client = cloudflare_client(dotenv_values(ROOT / "backend/.env"))
    if client is None:
        parser.error("Run backend.connect_cloudflare first.")
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    path = ROOT / "reports/phase-1" / f"cloudflare-live-{stamp}.jsonl"
    print(path.name, flush=True)
    failures = 0
    async with client:
        with path.open("x") as log:
            for case_id in args.ids:
                row = await check_case(client, suite["instruction"], cases[case_id], review=True)
                record = json.dumps({"mode": "live", **row}, ensure_ascii=False)
                print(record, file=log, flush=True)
                print(record, flush=True)
                failures += row["verdict"] != "match"
                if row["verdict"] in {"daily_quota", "rate_limit", "provider_error", "timeout"}:
                    break
    return int(failures > 0)


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
