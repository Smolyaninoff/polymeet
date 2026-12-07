"""Seed the isolated Compose test stand through its public HTTP API."""

import argparse
import json
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

PASSWORD = "PolyMeet-Testing-2026!"
TITLE_PREFIX = "Нагрузка PolyMeet "
SMOKE_TITLE = "Проверка фонового геокодирования"


def request(
    base: str,
    path: str,
    *,
    method: str = "GET",
    payload: dict[str, object] | None = None,
    token: str | None = None,
) -> tuple[int, object]:
    headers = {"Accept": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    body = None
    if payload is not None:
        headers["Content-Type"] = "application/json"
        body = json.dumps(payload).encode("utf-8")
    url = f"{base.rstrip('/')}{path}"
    try:
        with urlopen(Request(url, data=body, headers=headers, method=method), timeout=10) as res:
            raw = res.read()
            return res.status, json.loads(raw) if raw else None
    except HTTPError as exc:
        raw = exc.read()
        try:
            detail = json.loads(raw)
        except ValueError:
            detail = raw.decode("utf-8", errors="replace")
        return exc.code, detail
    except URLError as exc:
        raise RuntimeError(f"Нет соединения с {url}: {exc.reason}") from exc


def expect(status: int, expected: int, data: object, label: str) -> dict[str, object]:
    if status != expected or not isinstance(data, dict):
        raise RuntimeError(f"{label}: ожидался HTTP {expected}, получено {status}: {data}")
    return data


def register_or_login(api: str, email: str, display_name: str) -> str:
    status, data = request(
        api,
        "/api/v1/auth/register",
        method="POST",
        payload={"email": email, "password": PASSWORD, "display_name": display_name},
    )
    if status == 409:
        status, data = request(
            api,
            "/api/v1/auth/login",
            method="POST",
            payload={"email": email, "password": PASSWORD},
        )
        response = expect(status, 200, data, f"вход {email}")
    else:
        response = expect(status, 201, data, f"регистрация {email}")
    token = response.get("access_token")
    if not isinstance(token, str):
        raise RuntimeError(f"В ответе для {email} нет access_token")
    return token


def my_meetings(api: str, token: str) -> list[dict[str, object]]:
    items: list[dict[str, object]] = []
    cursor: str | None = None
    while True:
        query = urlencode({"limit": 20, **({"cursor": cursor} if cursor else {})})
        status, data = request(api, f"/api/v1/users/me/meetings?{query}", token=token)
        page = expect(status, 200, data, "список встреч организатора")
        batch = page.get("items")
        if not isinstance(batch, list):
            raise RuntimeError("Некорректный ответ списка встреч")
        items.extend(batch)
        cursor = page.get("next_cursor") if isinstance(page.get("next_cursor"), str) else None
        if cursor is None:
            return items


def create_meeting(api: str, token: str, title: str, category: str, address: str) -> int:
    status, data = request(
        api,
        "/api/v1/meetings",
        method="POST",
        token=token,
        payload={
            "title": title,
            "description": "Тестовые данные для нагрузочного испытания",
            "category": category,
            "starts_at": (datetime.now(UTC) + timedelta(days=30)).isoformat(),
            "duration_minutes": 120,
            "address": address,
            "capacity": 20,
            "auto_accept": True,
        },
    )
    meeting = expect(status, 201, data, f"создание {title}")
    meeting_id = meeting.get("id")
    if not isinstance(meeting_id, int):
        raise RuntimeError(f"Нет id в ответе: {meeting}")
    return meeting_id


def publish(api: str, token: str, meeting_id: int) -> None:
    status, data = request(
        api,
        f"/api/v1/meetings/{meeting_id}",
        method="PATCH",
        token=token,
        payload={"status": "published"},
    )
    expect(status, 200, data, f"публикация {meeting_id}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--api", default="http://127.0.0.1:18080")
    parser.add_argument("--geo", default="http://127.0.0.1:18081")
    parser.add_argument("--meetings", type=int, default=24)
    parser.add_argument("--participants", type=int, default=12)
    parser.add_argument("--report", type=Path, default=Path("reports/testing/preflight.json"))
    args = parser.parse_args()
    if args.meetings < 1 or args.participants < 1:
        parser.error("--meetings и --participants должны быть положительными")

    status, health_data = request(args.api, "/health/ready")
    health = expect(status, 200, health_data, "готовность API")
    if health != {"status": "ok", "db": "ok", "redis": "ok"}:
        raise RuntimeError(f"Тестовый стенд не полностью готов: {health}")
    status, categories_data = request(args.api, "/api/v1/categories")
    if status != 200 or not isinstance(categories_data, list) or not categories_data:
        raise RuntimeError(f"Нет категорий после миграции: {status} {categories_data}")
    categories = [row["slug"] for row in categories_data]

    owner_token = register_or_login(args.api, "load-organizer@polymeet.test", "Тестовый организатор")
    existing = {str(item["title"]): item for item in my_meetings(args.api, owner_token)}

    # One real queue/worker/geocoder round trip proves that the background path is ready.
    if SMOKE_TITLE in existing:
        smoke_id = int(existing[SMOKE_TITLE]["id"])
    else:
        smoke_id = create_meeting(
            args.api, owner_token, SMOKE_TITLE, "lecture", "Санкт-Петербург, тестовая улица, 1000"
        )
    deadline = time.monotonic() + 45
    while True:
        status, data = request(args.api, f"/api/v1/meetings/{smoke_id}", token=owner_token)
        smoke = expect(status, 200, data, "фоновое геокодирование")
        if smoke.get("geo_status") == "resolved" and smoke.get("lat") is not None:
            break
        if time.monotonic() >= deadline:
            raise RuntimeError(f"Worker не определил координаты за 45 с: {smoke}")
        time.sleep(1)
    if smoke.get("status") == "draft":
        publish(args.api, owner_token, smoke_id)

    for index in range(1, args.meetings + 1):
        title = f"{TITLE_PREFIX}{index:03d}"
        if title in existing:
            continue
        meeting_id = create_meeting(
            args.api,
            owner_token,
            title,
            categories[(index - 1) % len(categories)],
            f"Санкт-Петербург, тестовый проспект, {index}",
        )
        status, data = request(
            args.api,
            f"/api/v1/meetings/{meeting_id}/location",
            method="PUT",
            token=owner_token,
            payload={"lat": 59.90 + index * 0.001, "lon": 30.30 + index * 0.001},
        )
        expect(status, 200, data, f"координаты {meeting_id}")
        publish(args.api, owner_token, meeting_id)

    for index in range(1, args.participants + 1):
        register_or_login(
            args.api,
            f"load-participant-{index:03d}@polymeet.test",
            f"Тестовый участник {index}",
        )

    final_meetings = {str(item["title"]): item for item in my_meetings(args.api, owner_token)}
    expected_titles = {f"{TITLE_PREFIX}{index:03d}" for index in range(1, args.meetings + 1)}
    invalid = [
        title
        for title in sorted(expected_titles)
        if title not in final_meetings
        or final_meetings[title]["status"] != "published"
        or final_meetings[title]["geo_status"] not in ("manual", "resolved")
    ]
    if invalid:
        raise RuntimeError(f"Тестовые встречи отсутствуют или не готовы: {invalid}")

    status, feed_data = request(args.api, "/api/v1/meetings?limit=20")
    feed = expect(status, 200, feed_data, "лента встреч")
    status, geo_data = request(args.geo, "/_stats")
    geo = expect(status, 200, geo_data, "статистика фейкового геокодера")
    report = {
        "checked_at": datetime.now(UTC).isoformat(),
        "api": args.api,
        "health": health,
        "categories": categories,
        "seeded_meetings": len(expected_titles),
        "seeded_participants": args.participants,
        "smoke_meeting_id": smoke_id,
        "smoke_geo_status": smoke["geo_status"],
        "smoke_coordinates": [smoke["lat"], smoke["lon"]],
        "feed_first_page_count": len(feed.get("items", [])),
        "fake_geocoder_requests": geo["count"],
    }
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    print(f"Отчёт сохранён: {args.report}")


if __name__ == "__main__":
    main()
