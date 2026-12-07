"""Все операции контракта /api/v1: доступ и пример корректного запроса.

Таблица должна совпадать с OpenAPI (это проверяет tests/unit/test_openapi_contract.py);
при добавлении эндпоинта сюда добавляется строка. Когда заглушка заменяется реализацией,
операция помечается ``implemented=True``: проверки 501 из test_api_stubs.py её больше не касаются.
"""

from dataclasses import dataclass, field
from typing import Any, Literal

Access = Literal["none", "optional", "required"]

MEETING_IN = {
    "title": "Настолки в «Кубе»",
    "category": "games",
    "starts_at": "2030-10-13T18:30:00+03:00",
    "duration_minutes": 120,
    "address": "Санкт-Петербург, Литейный пр., 12",
    "capacity": 6,
}


@dataclass(frozen=True)
class Operation:
    operation_id: str
    method: str
    path: str
    url: str
    access: Access
    request: dict[str, Any] = field(default_factory=dict)
    implemented: bool = False


OPERATIONS = [
    Operation(
        "create_report",
        "POST",
        "/api/v1/reports",
        "/api/v1/reports",
        "required",
        {"json": {"meeting_id": 1, "reason": "Причина жалобы"}},
        implemented=True,
    ),
    Operation(
        "list_reports",
        "GET",
        "/api/v1/moderation/reports",
        "/api/v1/moderation/reports",
        "required",
        implemented=True,
    ),
    Operation(
        "resolve_report",
        "POST",
        "/api/v1/moderation/reports/{report_id}/resolve",
        "/api/v1/moderation/reports/1/resolve",
        "required",
        {"json": {"status": "resolved", "resolution": "Рассмотрено"}},
        implemented=True,
    ),
    Operation(
        "mark_attendance",
        "PUT",
        "/api/v1/meetings/{meeting_id}/attendance",
        "/api/v1/meetings/1/attendance",
        "required",
        {"json": {"application_id": 1, "present": True}},
        implemented=True,
    ),
    Operation(
        "delete_meeting",
        "DELETE",
        "/api/v1/meetings/{meeting_id}",
        "/api/v1/meetings/1",
        "required",
        implemented=True,
    ),
    Operation(
        "change_password",
        "POST",
        "/api/v1/auth/change-password",
        "/api/v1/auth/change-password",
        "required",
        {"json": {"current_password": "old-password", "new_password": "new-password"}},
        implemented=True,
    ),
    Operation(
        "update_me",
        "PATCH",
        "/api/v1/users/me",
        "/api/v1/users/me",
        "required",
        {"json": {"display_name": "Имя"}},
        implemented=True,
    ),
    Operation(
        "list_chat_messages",
        "GET",
        "/api/v1/meetings/{meeting_id}/messages",
        "/api/v1/meetings/1/messages",
        "required",
        implemented=True,
    ),
    Operation(
        "send_chat_message",
        "POST",
        "/api/v1/meetings/{meeting_id}/messages",
        "/api/v1/meetings/1/messages",
        "required",
        {"json": {"body": "Привет"}},
        implemented=True,
    ),
    Operation(
        "register",
        "POST",
        "/api/v1/auth/register",
        "/api/v1/auth/register",
        "none",
        {
            "json": {
                "email": "anya@edu.spbstu.ru",
                "password": "password-123",
                "display_name": "Аня",
            }
        },
        implemented=True,
    ),
    Operation(
        "login",
        "POST",
        "/api/v1/auth/login",
        "/api/v1/auth/login",
        "none",
        {"json": {"email": "anya@edu.spbstu.ru", "password": "password-123"}},
        implemented=True,
    ),
    Operation(
        "refresh",
        "POST",
        "/api/v1/auth/refresh",
        "/api/v1/auth/refresh",
        "none",
        {"json": {"refresh_token": "token"}},
        implemented=True,
    ),
    Operation(
        "logout",
        "POST",
        "/api/v1/auth/logout",
        "/api/v1/auth/logout",
        "none",
        {"json": {"refresh_token": "token"}},
        implemented=True,
    ),
    Operation(
        "get_me", "GET", "/api/v1/users/me", "/api/v1/users/me", "required", implemented=True
    ),
    Operation(
        "list_my_meetings",
        "GET",
        "/api/v1/users/me/meetings",
        "/api/v1/users/me/meetings",
        "required",
        {"params": {"limit": 10}},
        implemented=True,
    ),
    Operation(
        "list_my_applications",
        "GET",
        "/api/v1/users/me/applications",
        "/api/v1/users/me/applications",
        "required",
        {"params": {"status": "waitlist"}},
        implemented=True,
    ),
    Operation(
        "get_user",
        "GET",
        "/api/v1/users/{user_id}",
        "/api/v1/users/1",
        "optional",
        implemented=True,
    ),
    Operation(
        "list_categories",
        "GET",
        "/api/v1/categories",
        "/api/v1/categories",
        "none",
        implemented=True,
    ),
    Operation(
        "list_meetings",
        "GET",
        "/api/v1/meetings",
        "/api/v1/meetings",
        "optional",
        {
            "params": {
                "category": "games",
                "date": "2030-10-13",
                "lat": 60.0,
                "lon": 30.37,
                "radius_km": 3,
                "has_free_places": "true",
                "q": "настолки",
                "limit": 20,
            }
        },
        implemented=True,
    ),
    Operation(
        "list_meetings_on_map",
        "GET",
        "/api/v1/meetings/map",
        "/api/v1/meetings/map",
        "optional",
        {"params": {"bbox": "30.25,59.90,30.45,60.05", "category": "sport"}},
        implemented=True,
    ),
    Operation(
        "create_meeting",
        "POST",
        "/api/v1/meetings",
        "/api/v1/meetings",
        "required",
        {"json": MEETING_IN},
        implemented=True,
    ),
    Operation(
        "get_meeting",
        "GET",
        "/api/v1/meetings/{meeting_id}",
        "/api/v1/meetings/1",
        "optional",
        implemented=True,
    ),
    Operation(
        "update_meeting",
        "PATCH",
        "/api/v1/meetings/{meeting_id}",
        "/api/v1/meetings/1",
        "required",
        {"json": {"status": "published", "address_hint": None}},
        implemented=True,
    ),
    Operation(
        "set_meeting_location",
        "PUT",
        "/api/v1/meetings/{meeting_id}/location",
        "/api/v1/meetings/1/location",
        "required",
        {"json": {"lat": 60.007, "lon": 30.373}},
        implemented=True,
    ),
    Operation(
        "apply_to_meeting",
        "POST",
        "/api/v1/meetings/{meeting_id}/applications",
        "/api/v1/meetings/1/applications",
        "required",
        implemented=True,
    ),
    Operation(
        "list_meeting_applications",
        "GET",
        "/api/v1/meetings/{meeting_id}/applications",
        "/api/v1/meetings/1/applications",
        "required",
        {"params": {"status": "pending"}},
        implemented=True,
    ),
    Operation(
        "withdraw_my_application",
        "DELETE",
        "/api/v1/meetings/{meeting_id}/applications/me",
        "/api/v1/meetings/1/applications/me",
        "required",
        implemented=True,
    ),
    Operation(
        "decide_application",
        "POST",
        "/api/v1/applications/{application_id}/decision",
        "/api/v1/applications/1/decision",
        "required",
        {"json": {"decision": "accepted"}},
        implemented=True,
    ),
]
