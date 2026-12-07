from datetime import UTC, datetime, timedelta

import httpx
from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncEngine

from app.models.enums import MeetingStatus, UserRole
from app.models.meeting import Meeting
from tests.integration.helpers import AuthHeaders, CreateMeeting, CreateUser


async def test_attendance_permissions_and_repeated_updates(
    client: httpx.AsyncClient,
    engine: AsyncEngine,
    create_user: CreateUser,
    create_meeting: CreateMeeting,
    auth_headers: AuthHeaders,
) -> None:
    organizer, participant = await create_user(), await create_user()
    meeting = await create_meeting(organizer, auto_accept=True)
    owner_headers, participant_headers = auth_headers(organizer), auth_headers(participant)
    root = f"/api/v1/meetings/{meeting.id}"
    application = await client.post(f"{root}/applications", headers=participant_headers)
    assert application.status_code == 201, application.text
    mark = {"application_id": application.json()["id"], "present": True}
    path = f"{root}/attendance"
    assert (await client.put(path, headers=participant_headers, json=mark)).status_code == 403
    assert (await client.put(path, headers=owner_headers, json=mark)).status_code == 409

    async with engine.begin() as connection:
        await connection.execute(
            update(Meeting)
            .where(Meeting.id == meeting.id)
            .values(starts_at=datetime.now(UTC) - timedelta(days=1))
        )
    for present in (True, True, False):
        response = await client.put(path, headers=owner_headers, json={**mark, "present": present})
        assert response.status_code == 204, response.text
    profile = (await client.get("/api/v1/users/me", headers=participant_headers)).json()
    assert (profile["marked_count"], profile["attended_count"], profile["attendance_rate"]) == (
        1,
        0,
        0,
    )
    applications = (await client.get(f"{root}/applications", headers=owner_headers)).json()
    assert applications["items"][0]["present"] is False
    assert (await client.get(root)).json()["status"] == "finished"
    assert (
        await client.delete(f"{root}/applications/me", headers=participant_headers)
    ).status_code == 409


async def test_report_and_moderator_resolution(
    client: httpx.AsyncClient,
    create_user: CreateUser,
    create_meeting: CreateMeeting,
    auth_headers: AuthHeaders,
) -> None:
    organizer = await create_user()
    reporter = await create_user()
    moderator = await create_user(role=UserRole.MODERATOR)
    meeting = await create_meeting(organizer)
    report_body = {"meeting_id": meeting.id, "reason": "Некорректное описание"}
    response = await client.post(
        "/api/v1/reports", headers=auth_headers(reporter), json=report_body
    )
    assert response.status_code == 201, response.text
    report_id = response.json()["id"]
    response = await client.post(
        "/api/v1/reports", headers=auth_headers(reporter), json=report_body
    )
    assert response.status_code == 409, response.text
    queue = "/api/v1/moderation/reports"
    assert (await client.get(queue, headers=auth_headers(reporter))).status_code == 403
    assert (await client.get(queue, headers=auth_headers(moderator))).json()["items"][0][
        "id"
    ] == report_id
    resolve = f"{queue}/{report_id}/resolve"
    decision = {"status": "dismissed", "resolution": "Описание соответствует встрече"}
    assert (
        await client.post(resolve, headers=auth_headers(reporter), json=decision)
    ).status_code == 403
    response = await client.post(resolve, headers=auth_headers(moderator), json=decision)
    assert response.status_code == 200, response.text
    assert response.json()["resolved_by"] == moderator.id
    assert (
        await client.post(resolve, headers=auth_headers(moderator), json=decision)
    ).status_code == 409
    closed = await client.get(
        queue, params={"status": "dismissed"}, headers=auth_headers(moderator)
    )
    assert [item["id"] for item in closed.json()["items"]] == [report_id]


async def test_only_organizer_can_delete_a_draft(
    client: httpx.AsyncClient,
    create_user: CreateUser,
    create_meeting: CreateMeeting,
    auth_headers: AuthHeaders,
) -> None:
    organizer, stranger = await create_user(), await create_user()
    draft = await create_meeting(organizer, status=MeetingStatus.DRAFT)
    published = await create_meeting(organizer)
    path = f"/api/v1/meetings/{draft.id}"
    assert (await client.delete(path, headers=auth_headers(stranger))).status_code == 404
    assert (
        await client.delete(f"/api/v1/meetings/{published.id}", headers=auth_headers(organizer))
    ).status_code == 409
    assert (await client.delete(path, headers=auth_headers(organizer))).status_code == 204
    assert (await client.get(path, headers=auth_headers(organizer))).status_code == 404
