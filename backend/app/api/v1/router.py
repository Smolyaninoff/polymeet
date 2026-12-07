from fastapi import APIRouter

from app.api.v1 import applications, auth, categories, chat, meetings, reports, users

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(auth.router)
api_router.include_router(users.router)
api_router.include_router(categories.router)
api_router.include_router(meetings.router)
api_router.include_router(applications.router)
api_router.include_router(chat.router)
api_router.include_router(reports.router)
