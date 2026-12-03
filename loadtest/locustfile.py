import os
import random

import requests
from locust import HttpUser, LoadTestShape, between, events, task

SLA_MS = {
    ("GET", "/equipment"): 200,
    ("GET", "/equipment/{id}"): 100,
    ("GET", "/equipment/{id}/status"): 150,
    ("GET", "/equipment/{id}/history"): 500,
    ("GET", "/equipment/{id}/forecast"): 500,
    ("GET", "/equipment/{id}/physics"): 500,
    ("GET", "/alerts"): 200,
    ("GET", "/alerts/{equipment_id}"): 200,
    ("POST", "/predict"): 2000,
}

MAX_FAIL_RATIO = 0.01

PROFILES = {
    "normal": [(300, 7, 1)],
    "stress": [(120, 7, 1), (240, 20, 2), (360, 40, 2), (480, 60, 2)],
    "spike": [(60, 7, 1), (120, 100, 50), (240, 7, 50)],
}

state = {"token": None, "ids": []}


@events.test_start.add_listener
def prepare(environment, **kwargs):
    host = environment.host.rstrip("/")
    token = os.getenv("LOCUST_TOKEN")
    if not token:
        resp = requests.post(
            f"{host}/auth/login",
            json={"login": os.getenv("LOCUST_LOGIN", ""), "password": os.getenv("LOCUST_PASSWORD", "")},
            timeout=10,
        )
        if resp.status_code != 200:
            print(f"Не удалось войти: {resp.status_code} {resp.text}")
            environment.runner.quit()
            return
        token = resp.json()["access_token"]

    resp = requests.get(f"{host}/equipment", headers={"Authorization": f"Bearer {token}"}, timeout=10)
    ids = [item["id"] for item in resp.json()] if resp.status_code == 200 else []
    if not ids:
        print(f"Нет оборудования для теста: {resp.status_code} {resp.text[:200]}")
        environment.runner.quit()
        return

    state["token"] = token
    state["ids"] = ids


@events.quitting.add_listener
def check_sla(environment, **kwargs):
    entries = [e for e in environment.stats.entries.values() if e.num_requests]
    if not entries:
        return

    failed = False
    print()
    print(f"{'Эндпоинт':<36}{'запросов':>9}{'p95, мс':>9}{'порог':>8}{'ошибки':>9}  итог")
    for entry in sorted(entries, key=lambda e: (e.name, e.method)):
        limit = SLA_MS.get((entry.method, entry.name))
        p95 = entry.get_response_time_percentile(0.95)
        ok = entry.fail_ratio <= MAX_FAIL_RATIO and (limit is None or p95 <= limit)
        failed |= not ok
        print(
            f"{entry.method + ' ' + entry.name:<36}{entry.num_requests:>9}{p95:>9.0f}"
            f"{limit if limit else '-':>8}{entry.fail_ratio:>9.1%}  {'OK' if ok else 'FAIL'}"
        )
    total = environment.stats.total
    print(f"Итого: {total.num_requests} запросов, {total.total_rps:.1f} RPS, ошибок {total.fail_ratio:.1%}")

    if failed:
        environment.process_exit_code = 1


class Engineer(HttpUser):
    wait_time = between(1, 3)

    def on_start(self):
        self.client.headers["Authorization"] = f"Bearer {state['token']}"

    def eq_id(self):
        return random.choice(state["ids"])

    @task(4)
    def equipment_list(self):
        self.client.get("/equipment", name="/equipment")

    @task(2)
    def equipment_detail(self):
        self.client.get(f"/equipment/{self.eq_id()}", name="/equipment/{id}")

    @task(4)
    def equipment_status(self):
        self.client.get(f"/equipment/{self.eq_id()}/status", name="/equipment/{id}/status")

    @task(2)
    def equipment_history(self):
        self.client.get(f"/equipment/{self.eq_id()}/history", params={"limit": 500}, name="/equipment/{id}/history")

    @task(2)
    def equipment_forecast(self):
        self.client.get(f"/equipment/{self.eq_id()}/forecast", name="/equipment/{id}/forecast")

    @task(2)
    def equipment_physics(self):
        self.client.get(f"/equipment/{self.eq_id()}/physics", params={"limit": 500}, name="/equipment/{id}/physics")

    @task(3)
    def alerts(self):
        self.client.get("/alerts", name="/alerts")

    @task(1)
    def alerts_by_equipment(self):
        self.client.get(f"/alerts/{self.eq_id()}", name="/alerts/{equipment_id}")

    @task(1)
    def predict(self):
        self.client.post("/predict", json={"equipment_id": self.eq_id()}, name="/predict")


class Profile(LoadTestShape):
    stages = PROFILES[os.getenv("LOAD_PROFILE", "normal")]

    def tick(self):
        run_time = self.get_run_time()
        for end, users, spawn_rate in self.stages:
            if run_time < end:
                return users, spawn_rate
        return None
