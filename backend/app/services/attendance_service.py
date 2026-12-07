from datetime import UTC, datetime, timedelta

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import ForbiddenError, InvalidTransitionError, NotFoundError
from app.models.application import Application
from app.models.enums import ApplicationStatus, MeetingStatus
from app.models.user import User
from app.repositories.meeting_repository import MeetingRepository


async def mark_attendance(
    session: AsyncSession, organizer: User, meeting_id: int, application_id: int, present: bool
) -> bool:
    meeting = await MeetingRepository(session).get_for_update(meeting_id)
    if meeting is None or (
        meeting.status == MeetingStatus.DRAFT and meeting.organizer_id != organizer.id
    ):
        raise NotFoundError("Встреча не найдена")
    if meeting.organizer_id != organizer.id:
        raise ForbiddenError()
    ends_at = meeting.starts_at + timedelta(minutes=meeting.duration_minutes)
    if meeting.status not in (
        MeetingStatus.PUBLISHED,
        MeetingStatus.FINISHED,
    ) or ends_at > datetime.now(UTC):
        raise InvalidTransitionError("Явку можно отметить после окончания встречи")

    application = await session.scalar(
        select(Application)
        .where(Application.id == application_id, Application.meeting_id == meeting.id)
        .with_for_update()
    )
    if application is None:
        raise NotFoundError("Заявка не найдена")
    if application.status != ApplicationStatus.ACCEPTED:
        raise InvalidTransitionError("Явку можно отметить только принятым участникам")

    first_mark = application.present is None
    old_present = application.present is True
    application.present = present
    finished_now = meeting.status != MeetingStatus.FINISHED
    meeting.status = MeetingStatus.FINISHED
    if first_mark or old_present != present:
        await session.execute(
            update(User)
            .where(User.id == application.user_id)
            .values(
                marked_count=User.marked_count + int(first_mark),
                attended_count=User.attended_count + int(present) - int(old_present),
            )
        )
    await session.commit()
    return finished_now
