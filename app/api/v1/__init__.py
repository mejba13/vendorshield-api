"""API v1 routes."""
from fastapi import APIRouter

from app.api.v1 import (
    auth, users, vendors, assessments, risks, compliance,
    monitoring, dashboard, notifications, vendor_portal, reports,
)

api_router = APIRouter()

# Include all routers
api_router.include_router(auth.router, prefix="/auth", tags=["Authentication"])
api_router.include_router(users.router, prefix="/users", tags=["Users"])
api_router.include_router(vendors.router, prefix="/vendors", tags=["Vendors"])
api_router.include_router(assessments.router, prefix="/assessments", tags=["Assessments"])
api_router.include_router(risks.router, prefix="/risks", tags=["Risks"])
api_router.include_router(compliance.router, prefix="/compliance", tags=["Compliance"])
api_router.include_router(monitoring.router, prefix="/monitoring", tags=["Monitoring"])
api_router.include_router(dashboard.router, prefix="/dashboard", tags=["Dashboard"])
api_router.include_router(notifications.router, prefix="/notifications", tags=["Notifications"])
api_router.include_router(vendor_portal.router, prefix="/vendor-portal", tags=["Vendor Portal"])
api_router.include_router(reports.router, prefix="/reports", tags=["Reports"])
