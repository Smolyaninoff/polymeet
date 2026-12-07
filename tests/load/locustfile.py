"""Realistic PolyMeet API mix: nine read tasks for one write task."""

import os
import random
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import requests
from locust import HttpUser, between, task
from locust.exception import StopUser


timeout_env = os.environ.get("POLYMEET_LOAD_TIMEOUT_SECONDS")
REQUEST_TIMEOUT = float(timeout_env) if timeout_env is not None else None


class PolyMeetUser(HttpUser):
    wait_time = between(1, 3)

    def on_start(self) -> None:
        identity = uuid4().hex[:16]
        # Setup is outside Locust statistics; measured traffic starts after login.
        response = requests.post(
            f"{self.host}/api/v1/auth/register",
            json={
                "email": f"locust-{identity}@polymeet.test",
                "password": "Locust-Testing-2026!",
                "display_name": f"Нагрузочный пользователь {identity[:6]}",
            },
            timeout=10,
        )
        if response.status_code != 201:
            raise RuntimeError(f"Регистрация: HTTP {response.status_code}: {response.text}")
        token = response.json().get("access_token")
        if not isinstance(token, str):
            raise RuntimeError("Регистрация не вернула access_token")
        self.headers = {"Authorization": f"Bearer {token}"}

        response = requests.get(f"{self.host}/api/v1/meetings?limit=20", timeout=10)
        if response.status_code != 200:
            raise RuntimeError(f"Начальная лента: HTTP {response.status_code}: {response.text}")
        self.meeting_ids = [item["id"] for item in response.json().get("items", [])]
        if not self.meeting_ids:
            raise StopUser("В тестовом стенде нет опубликованных встреч")
        random.shuffle(self.meeting_ids)
        self.unused_application_ids = self.meeting_ids.copy()

    @task(4)
    def read_feed(self) -> None:
        with self.client.get(
            "/api/v1/meetings?limit=20",
            name="GET /api/v1/meetings",
            catch_response=True,
            timeout=REQUEST_TIMEOUT,
        ) as response:
            if response.error is not None:
                response.failure(response.error)
                return
            if response.status_code != 200 or not response.json().get("items"):
                response.failure(f"Лента недоступна: HTTP {response.status_code}")

    @task(2)
    def read_meeting(self) -> None:
        meeting_id = random.choice(self.meeting_ids)
        with self.client.get(
            f"/api/v1/meetings/{meeting_id}",
            name="GET /api/v1/meetings/{id}",
            catch_response=True,
            timeout=REQUEST_TIMEOUT,
        ) as response:
            if response.error is not None:
                response.failure(response.error)
                return
            if response.status_code != 200 or response.json().get("id") != meeting_id:
                response.failure(f"Карточка {meeting_id}: HTTP {response.status_code}")

    @task(1)
    def read_categories(self) -> None:
        with self.client.get(
            "/api/v1/categories",
            name="GET /api/v1/categories",
            catch_response=True,
            timeout=REQUEST_TIMEOUT,
        ) as response:
            if response.error is not None:
                response.failure(response.error)
                return
            if response.status_code != 200 or len(response.json()) < 6:
                response.failure(f"Категории: HTTP {response.status_code}")

    @task(1)
    def read_map(self) -> None:
        with self.client.get(
            "/api/v1/meetings/map?bbox=30.20,59.85,30.50,60.05&limit=200",
            name="GET /api/v1/meetings/map",
            catch_response=True,
            timeout=REQUEST_TIMEOUT,
        ) as response:
            if response.error is not None:
                response.failure(response.error)
                return
            if response.status_code != 200 or not response.json():
                response.failure(f"Карта: HTTP {response.status_code}")

    @task(1)
    def read_nearby(self) -> None:
        with self.client.get(
            "/api/v1/meetings?lat=59.92&lon=30.32&radius_km=10&limit=20",
            name="GET /api/v1/meetings (radius)",
            catch_response=True,
            timeout=REQUEST_TIMEOUT,
        ) as response:
            if response.error is not None:
                response.failure(response.error)
                return
            if response.status_code != 200 or not response.json().get("items"):
                response.failure(f"Поиск по радиусу: HTTP {response.status_code}")

    @task(1)
    def write(self) -> None:
        if self.unused_application_ids and random.random() < 0.75:
            meeting_id = self.unused_application_ids.pop()
            with self.client.post(
                f"/api/v1/meetings/{meeting_id}/applications",
                name="POST /api/v1/meetings/{id}/applications",
                headers=self.headers,
                catch_response=True,
                timeout=REQUEST_TIMEOUT,
            ) as response:
                if response.error is not None:
                    response.failure(response.error)
                    return
                if response.status_code != 201 or response.json().get("status") not in (
                    "accepted",
                    "waitlist",
                ):
                    response.failure(f"Заявка на {meeting_id}: HTTP {response.status_code}")
            return

        identity = uuid4().hex[:12]
        with self.client.post(
            "/api/v1/meetings",
            name="POST /api/v1/meetings",
            headers=self.headers,
            json={
                "title": f"Нагрузочная встреча {identity}",
                "category": "games",
                "starts_at": (datetime.now(UTC) + timedelta(days=30)).isoformat(),
                "duration_minutes": 90,
                "address": f"Санкт-Петербург, нагрузочная улица, {identity}",
                "capacity": 20,
                "auto_accept": True,
            },
            catch_response=True,
            timeout=REQUEST_TIMEOUT,
        ) as response:
            if response.error is not None:
                response.failure(response.error)
                return
            if response.status_code != 201 or response.json().get("status") != "draft":
                response.failure(f"Создание встречи: HTTP {response.status_code}")
