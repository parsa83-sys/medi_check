"""Measure normal requests and 100 simultaneous authenticated readers."""

import argparse, asyncio, json, time, platform, statistics
from pathlib import Path
import httpx

p = argparse.ArgumentParser()
p.add_argument("--url", default="http://127.0.0.1:8000")
p.add_argument("--password", default="MediCheck-Demo-2026!")
args = p.parse_args()


async def main():
    async with httpx.AsyncClient(
        base_url=args.url,
        trust_env=False,
        timeout=90,
        limits=httpx.Limits(max_connections=110, max_keepalive_connections=110),
    ) as client:
        r = await client.post(
            "/api/login", json={"username": "doctor", "password": args.password}
        )
        r.raise_for_status()
        result_count = len((await client.get("/api/results")).json())
        timings = []
        codes = []

        async def request(i):
            start = time.perf_counter()
            r = await client.get("/api/results" if i % 2 else "/api/dashboard")
            timings.append((time.perf_counter() - start) * 1000)
            codes.append(r.status_code)

        for i in range(10):
            await request(i)
        normal = statistics.mean(timings)
        timings.clear()
        codes.clear()
        await asyncio.gather(*(request(i) for i in range(100)))
        ordered = sorted(timings)
        output = {
            "platform": platform.platform(),
            "python": platform.python_version(),
            "database": "SQLite (local demonstration)",
            "records_visible_to_doctor": result_count,
            "normal_mean_ms": round(normal, 2),
            "concurrent_requests": 100,
            "concurrent_mean_ms": round(statistics.mean(timings), 2),
            "concurrent_p95_ms": round(ordered[94], 2),
            "statuses": {str(c): codes.count(c) for c in set(codes)},
            "workload": "Authenticated GET /api/results and GET /api/dashboard, 50 each, one application worker; audit writes enabled",
        }
        Path("docs/performance.json").write_text(json.dumps(output, indent=2))
        print(json.dumps(output, indent=2))


asyncio.run(main())
