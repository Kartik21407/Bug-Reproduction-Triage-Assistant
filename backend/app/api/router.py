"""Collects the feature routers under a single /api prefix."""

from fastapi import APIRouter

from app.api import (
    admin,
    analysis,
    analytics,
    attachments,
    auth,
    duplicates,
    generated_report,
    github,
    reports,
    triage,
)

api_router = APIRouter(prefix="/api")
api_router.include_router(auth.router)
api_router.include_router(reports.router)
api_router.include_router(attachments.router)
api_router.include_router(analysis.router)
api_router.include_router(triage.router)
api_router.include_router(duplicates.router)
api_router.include_router(generated_report.router)
api_router.include_router(github.router)
api_router.include_router(analytics.router)
api_router.include_router(admin.router)
