"""Measure the API read workload against a populated test instance."""

import argparse
import asyncio
import json
import math
import os
import random
from collections import Counter
from dataclasses import dataclass, field

import httpx

# Thresholds in milliseconds from the API contract in README.md.
ROUTES = (
    ("GET", "/equipment", 200),
    ("GET", "/equipment/{id}", 100),
    ("GET", "/equipment/{id}/status", 150),
    ("GET", "/equipment/{id}/history", 500),
    ("GET", "/equipment/{id}/forecast", 500),
    ("GET", "/equipment/{id}/physics", 500),
    ("GET", "/alerts", 200),
    ("GET", "/alerts/{id}", 200),
    ("POST", "/predict", 2000),
)


@dataclass
class Measurements:
    latencies: list[float] = field(default_factory=list)
    statuses: Counter = field(default_factory=Counter)
    body_bytes: int = 0

    def summary(self, threshold_ms):
        times = sorted(self.latencies)
        p95 = times[math.ceil(0.95 * len(times)) - 1] if times else None
        errors = sum(self.statuses.values()) - len(times)
        return {
            "statuses": dict(self.statuses),
            "errors": errors,
            "p95_ms": round(p95, 2) if p95 is not None else None,
            "threshold_ms": threshold_ms,
            "mean_body_bytes": round(self.body_bytes / len(times)) if times else None,
            "passed": p95 is not None and p95 < threshold_ms and errors == 0,
        }


async def sample(client, method, path, equipment_id, result):
    clock = asyncio.get_running_loop().time
    start = clock()
    try:
        if method == "POST":
            response = await client.post(path, json={"equipment_id": equipment_id})
        else:
            response = await client.get(path.format(id=equipment_id))
    except httpx.RequestError as error:
        result.statuses[type(error).__name__] += 1
        return
    elapsed_ms = (clock() - start) * 1000
    result.statuses[str(response.status_code)] += 1
    if response.status_code == 200:
        result.latencies.append(elapsed_ms)
        result.body_bytes += len(response.content)


async def measure(client, equipment_ids, rate, duration, max_in_flight):
    clock = asyncio.get_running_loop().time
    rng = random.Random(44)
    measurements = [Measurements() for _ in ROUTES]
    pending = set()
    dropped = 0
    scheduled = int(rate * duration)
    start = clock()
    for index in range(scheduled):
        await asyncio.sleep(max(0, start + index / rate - clock()))
        pending = {task for task in pending if not task.done()}
        route_index = index % len(ROUTES)
        if route_index == 0:
            equipment_id = rng.choice(equipment_ids)
        if len(pending) >= max_in_flight or clock() >= start + duration:
            dropped += 1
            continue
        method, path, _ = ROUTES[route_index]
        result = measurements[route_index]
        pending.add(asyncio.create_task(sample(client, method, path, equipment_id, result)))
    await asyncio.sleep(max(0, start + duration - clock()))
    await asyncio.gather(*pending)
    elapsed = clock() - start

    routes = {
        f"{method} {path}": result.summary(threshold)
        for (method, path, threshold), result in zip(ROUTES, measurements)
    }
    successful = sum(len(result.latencies) for result in measurements)
    read_results = measurements[:-1]
    read_count = sum(len(result.latencies) for result in read_results)
    return {
        "equipment_count": len(equipment_ids),
        "target_rps": rate,
        "duration_seconds": round(elapsed, 3),
        "scheduled": scheduled,
        "completed": scheduled - dropped,
        "successful": successful,
        "dropped": dropped,
        "completed_rps": round((scheduled - dropped) / elapsed, 2),
        "mean_read_body_bytes": round(sum(result.body_bytes for result in read_results) / read_count)
        if read_count else None,
        "routes": routes,
        "passed": dropped == 0 and all(route["passed"] for route in routes.values()),
    }


async def run(args, password):
    limits = httpx.Limits(max_connections=args.max_in_flight, max_keepalive_connections=args.max_in_flight)
    async with httpx.AsyncClient(base_url=args.base_url, timeout=5, limits=limits, trust_env=False) as client:
        login = await client.post("/auth/login", json={"login": args.login, "password": password})
        login.raise_for_status()
        client.headers["Authorization"] = f"Bearer {login.json()['access_token']}"
        equipment = await client.get("/equipment")
        equipment.raise_for_status()
        equipment_ids = [item["id"] for item in equipment.json()]
        if not equipment_ids:
            raise SystemExit("В тестовой базе нет оборудования.")
        documented_routes = await probe_documented_routes(client)
        report = await measure(client, equipment_ids, args.rate, args.duration, args.max_in_flight)
        report["documented_route_probes"] = documented_routes
    print(json.dumps(report, indent=2))
    return 0 if report["passed"] else 1


async def probe_documented_routes(client):
    probes = {}
    for path, expected_ms in (("/health", 50), ("/sensors", 100)):
        result = Measurements()
        await sample(client, "GET", path, 0, result)
        probes[f"GET {path}"] = result.summary(expected_ms)
    return probes


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default="http://127.0.0.1:8000")
    parser.add_argument("--login", default="load.test")
    parser.add_argument("--rate", type=float, default=3.5)
    parser.add_argument("--duration", type=int, default=60)
    parser.add_argument("--max-in-flight", type=int, default=20)
    args = parser.parse_args()
    if not math.isfinite(args.rate) or args.rate <= 0 or args.duration < 1 or args.max_in_flight < 1:
        parser.error("Требуются положительные значения rate, duration и max-in-flight.")
    if args.rate * args.duration < len(ROUTES):
        parser.error("За прогон должно планироваться не менее одного запроса на маршрут.")
    password = os.environ.get("LOAD_PASSWORD")
    if not password:
        parser.error("Задайте LOAD_PASSWORD для тестового сотрудника.")
    try:
        return asyncio.run(run(args, password))
    except httpx.HTTPStatusError as error:
        raise SystemExit(f"Подготовка прогона: {error.request.url.path} вернул {error.response.status_code}.") from error
    except httpx.RequestError as error:
        raise SystemExit(f"Подготовка прогона: {type(error).__name__}.") from error


if __name__ == "__main__":
    raise SystemExit(main())
