from datetime import UTC, datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Path, Query
from pydantic import BaseModel, ConfigDict, Field, StringConstraints
from sqlalchemy import select

from app.api.deps import CurrentUser, SessionDep
from app.api.errors import (
    ForbiddenError,
    InvalidTransitionError,
    NotFoundError,
    UnauthorizedError,
    ValidationAppError,
    error_responses,
)
from app.models.enums import MeetingStatus, UserRole
from app.models.report import Report
from app.models.user import User
from app.repositories.meeting_repository import MeetingRepository
from app.schemas.common import Page

router = APIRouter(tags=["moderation"])
ReportStatus = Literal["open", "resolved", "dismissed"]
Note = Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=1000)]


class ReportIn(BaseModel):
    meeting_id: Annotated[int, Field(gt=0)]
    reason: Note


class ResolutionIn(BaseModel):
    status: Literal["resolved", "dismissed"]
    resolution: Note


class ReportOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    reporter_id: int
    meeting_id: int
    reason: str
    status: ReportStatus
    resolution: str | None
    resolved_by: int | None
    created_at: datetime
    resolved_at: datetime | None


class ReportPage(Page[ReportOut]):
    pass


def check_moderator(user: User) -> None:
    if user.role != UserRole.MODERATOR:
        raise ForbiddenError("Требуется роль модератора")


@router.post(
    "/reports",
    status_code=201,
    summary="Подать жалобу на встречу",
    responses=error_responses(
        UnauthorizedError, ForbiddenError, NotFoundError, ValidationAppError, InvalidTransitionError
    ),
)
async def create_report(payload: ReportIn, user: CurrentUser, session: SessionDep) -> ReportOut:
    meeting = await MeetingRepository(session).get_for_update(payload.meeting_id)
    if meeting is None or meeting.status == MeetingStatus.DRAFT:
        raise NotFoundError("Встреча не найдена")
    if meeting.organizer_id == user.id:
        raise ForbiddenError("Нельзя подать жалобу на свою встречу")
    duplicate = await session.scalar(
        select(Report.id).where(Report.meeting_id == meeting.id, Report.reporter_id == user.id)
    )
    if duplicate is not None:
        raise InvalidTransitionError("Жалоба на эту встречу уже подана")
    report = Report(meeting_id=meeting.id, reporter_id=user.id, reason=payload.reason)
    session.add(report)
    await session.commit()
    await session.refresh(report)
    return ReportOut.model_validate(report)


@router.get(
    "/moderation/reports",
    summary="Очередь жалоб",
    responses=error_responses(UnauthorizedError, ForbiddenError, ValidationAppError),
)
async def list_reports(
    user: CurrentUser,
    session: SessionDep,
    status: ReportStatus = "open",
    cursor: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 30,
) -> ReportPage:
    check_moderator(user)
    rows = (
        await session.scalars(
            select(Report)
            .where(Report.status == status, Report.id > cursor)
            .order_by(Report.id)
            .limit(limit + 1)
        )
    ).all()
    return ReportPage(
        items=[ReportOut.model_validate(report) for report in rows[:limit]],
        next_cursor=str(rows[limit - 1].id) if len(rows) > limit else None,
    )


@router.post(
    "/moderation/reports/{report_id}/resolve",
    summary="Рассмотреть жалобу",
    responses=error_responses(
        UnauthorizedError, ForbiddenError, NotFoundError, ValidationAppError, InvalidTransitionError
    ),
)
async def resolve_report(
    report_id: Annotated[int, Path(ge=1)],
    payload: ResolutionIn,
    user: CurrentUser,
    session: SessionDep,
) -> ReportOut:
    check_moderator(user)
    report = await session.scalar(select(Report).where(Report.id == report_id).with_for_update())
    if report is None:
        raise NotFoundError("Жалоба не найдена")
    if report.status != "open":
        raise InvalidTransitionError("Жалоба уже рассмотрена")
    report.status = payload.status
    report.resolution = payload.resolution
    report.resolved_by = user.id
    report.resolved_at = datetime.now(UTC)
    await session.commit()
    return ReportOut.model_validate(report)
