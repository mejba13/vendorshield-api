"""Dashboard API routes for analytics and reporting."""
from datetime import datetime, timedelta
from typing import List, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select, func, and_
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.user import User
from app.models.vendor import Vendor, VendorStatus, CriticalityLevel, VendorCategory
from app.models.assessment import Assessment, AssessmentStatus
from app.models.risk import Risk, RiskSeverity, RiskStatus
from app.models.compliance import ComplianceRecord, CertificationStatus, ComplianceFramework
from app.models.monitoring import MonitoringEvent, EventSeverity, EventStatus, MonitoringType
from app.schemas.dashboard import (
    DashboardStats, RiskOverview, ComplianceOverview,
    AssessmentOverview, MonitoringOverview, RecentActivity,
    VendorStatusBreakdown, RiskSeverityBreakdown, RiskStatusBreakdown,
    ComplianceStatusBreakdown, ActivityItem, VendorRiskDistribution
)
from app.api.deps import get_current_active_user

router = APIRouter()


@router.get("/stats", response_model=DashboardStats)
async def get_dashboard_stats(
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Get comprehensive dashboard statistics.
    """
    org_id = current_user.organization_id

    # === VENDOR STATS ===
    # Total vendors
    result = await db.execute(
        select(func.count(Vendor.id)).where(Vendor.organization_id == org_id)
    )
    total_vendors = result.scalar() or 0

    # Active vendors
    result = await db.execute(
        select(func.count(Vendor.id)).where(
            Vendor.organization_id == org_id,
            Vendor.status == VendorStatus.ACTIVE
        )
    )
    active_vendors = result.scalar() or 0

    # Critical vendors
    result = await db.execute(
        select(func.count(Vendor.id)).where(
            Vendor.organization_id == org_id,
            Vendor.criticality == CriticalityLevel.CRITICAL
        )
    )
    critical_vendors = result.scalar() or 0

    # Vendors by status
    result = await db.execute(
        select(Vendor.status, func.count(Vendor.id))
        .where(Vendor.organization_id == org_id)
        .group_by(Vendor.status)
    )
    status_counts = {s.value: 0 for s in VendorStatus}
    for status, count in result.all():
        status_counts[status.value] = count

    vendors_by_status = VendorStatusBreakdown(
        pending=status_counts.get("pending", 0),
        active=status_counts.get("active", 0),
        under_review=status_counts.get("under_review", 0),
        suspended=status_counts.get("suspended", 0),
        offboarded=status_counts.get("offboarded", 0)
    )

    # Vendors by criticality
    result = await db.execute(
        select(Vendor.criticality, func.count(Vendor.id))
        .where(Vendor.organization_id == org_id)
        .group_by(Vendor.criticality)
    )
    vendors_by_criticality = {c.value: 0 for c in CriticalityLevel}
    for criticality, count in result.all():
        vendors_by_criticality[criticality.value] = count

    # Vendors by category
    result = await db.execute(
        select(Vendor.category, func.count(Vendor.id))
        .where(Vendor.organization_id == org_id)
        .group_by(Vendor.category)
    )
    vendors_by_category = {}
    for category, count in result.all():
        vendors_by_category[category.value] = count

    # === RISK OVERVIEW ===
    risk_overview = await _get_risk_overview(db, org_id)

    # === COMPLIANCE OVERVIEW ===
    compliance_overview = await _get_compliance_overview(db, org_id)

    # === ASSESSMENT OVERVIEW ===
    assessment_overview = await _get_assessment_overview(db, org_id)

    # === MONITORING OVERVIEW ===
    monitoring_overview = await _get_monitoring_overview(db, org_id)

    # === RECENT ACTIVITY ===
    recent_activity = await _get_recent_activity(db, org_id)

    return DashboardStats(
        total_vendors=total_vendors,
        active_vendors=active_vendors,
        critical_vendors=critical_vendors,
        vendors_by_status=vendors_by_status,
        vendors_by_criticality=vendors_by_criticality,
        vendors_by_category=vendors_by_category,
        risk_overview=risk_overview,
        compliance_overview=compliance_overview,
        assessment_overview=assessment_overview,
        monitoring_overview=monitoring_overview,
        recent_activity=recent_activity,
        generated_at=datetime.utcnow()
    )


async def _get_risk_overview(db: AsyncSession, org_id: UUID) -> RiskOverview:
    """Get risk statistics."""
    # Total risks
    result = await db.execute(
        select(func.count(Risk.id)).where(Risk.organization_id == org_id)
    )
    total_risks = result.scalar() or 0

    # Open risks
    result = await db.execute(
        select(func.count(Risk.id)).where(
            Risk.organization_id == org_id,
            Risk.status.in_([RiskStatus.OPEN, RiskStatus.IN_PROGRESS])
        )
    )
    open_risks = result.scalar() or 0

    # Critical risks
    result = await db.execute(
        select(func.count(Risk.id)).where(
            Risk.organization_id == org_id,
            Risk.severity == RiskSeverity.CRITICAL,
            Risk.status.in_([RiskStatus.OPEN, RiskStatus.IN_PROGRESS])
        )
    )
    critical_risks = result.scalar() or 0

    # High risks
    result = await db.execute(
        select(func.count(Risk.id)).where(
            Risk.organization_id == org_id,
            Risk.severity == RiskSeverity.HIGH,
            Risk.status.in_([RiskStatus.OPEN, RiskStatus.IN_PROGRESS])
        )
    )
    high_risks = result.scalar() or 0

    # Average risk score
    result = await db.execute(
        select(func.avg(Vendor.risk_score)).where(Vendor.organization_id == org_id)
    )
    avg_risk_score = result.scalar() or 0.0

    # By severity
    result = await db.execute(
        select(Risk.severity, func.count(Risk.id))
        .where(Risk.organization_id == org_id)
        .group_by(Risk.severity)
    )
    severity_counts = {s.value: 0 for s in RiskSeverity}
    for severity, count in result.all():
        severity_counts[severity.value] = count

    by_severity = RiskSeverityBreakdown(
        critical=severity_counts.get("critical", 0),
        high=severity_counts.get("high", 0),
        medium=severity_counts.get("medium", 0),
        low=severity_counts.get("low", 0),
        info=severity_counts.get("info", 0)
    )

    # By status
    result = await db.execute(
        select(Risk.status, func.count(Risk.id))
        .where(Risk.organization_id == org_id)
        .group_by(Risk.status)
    )
    status_counts = {s.value: 0 for s in RiskStatus}
    for status, count in result.all():
        status_counts[status.value] = count

    by_status = RiskStatusBreakdown(
        open=status_counts.get("open", 0),
        in_progress=status_counts.get("in_progress", 0),
        mitigated=status_counts.get("mitigated", 0),
        accepted=status_counts.get("accepted", 0),
        closed=status_counts.get("closed", 0)
    )

    return RiskOverview(
        total_risks=total_risks,
        open_risks=open_risks,
        critical_risks=critical_risks,
        high_risks=high_risks,
        avg_risk_score=round(avg_risk_score, 1),
        by_severity=by_severity,
        by_status=by_status,
        risk_trend=[]
    )


async def _get_compliance_overview(db: AsyncSession, org_id: UUID) -> ComplianceOverview:
    """Get compliance statistics."""
    # Total records
    result = await db.execute(
        select(func.count(ComplianceRecord.id))
        .where(ComplianceRecord.organization_id == org_id)
    )
    total_records = result.scalar() or 0

    # By status
    result = await db.execute(
        select(ComplianceRecord.status, func.count(ComplianceRecord.id))
        .where(ComplianceRecord.organization_id == org_id)
        .group_by(ComplianceRecord.status)
    )
    status_counts = {s.value: 0 for s in CertificationStatus}
    for status, count in result.all():
        status_counts[status.value] = count

    by_status = ComplianceStatusBreakdown(
        valid=status_counts.get("valid", 0),
        expiring_soon=status_counts.get("expiring_soon", 0),
        expired=status_counts.get("expired", 0),
        pending=status_counts.get("pending", 0)
    )

    # Compliance rate
    valid_count = status_counts.get("valid", 0)
    compliance_rate = (valid_count / total_records * 100) if total_records > 0 else 0.0

    # By framework
    result = await db.execute(
        select(ComplianceRecord.framework, func.count(ComplianceRecord.id))
        .where(ComplianceRecord.organization_id == org_id)
        .group_by(ComplianceRecord.framework)
    )
    by_framework = {}
    for framework, count in result.all():
        by_framework[framework.value] = count

    # Expiring within 30 days
    expiry_date = datetime.utcnow() + timedelta(days=30)
    result = await db.execute(
        select(ComplianceRecord)
        .where(
            ComplianceRecord.organization_id == org_id,
            ComplianceRecord.expiration_date != None,
            ComplianceRecord.expiration_date <= expiry_date,
            ComplianceRecord.expiration_date >= datetime.utcnow()
        )
        .limit(5)
    )
    expiring_records = result.scalars().all()
    expiring_within_30_days = [
        {
            "id": str(r.id),
            "framework": r.framework.value,
            "expiration_date": r.expiration_date.isoformat()
        }
        for r in expiring_records
    ]

    return ComplianceOverview(
        total_records=total_records,
        compliance_rate=round(compliance_rate, 1),
        by_status=by_status,
        by_framework=by_framework,
        expiring_within_30_days=expiring_within_30_days
    )


async def _get_assessment_overview(db: AsyncSession, org_id: UUID) -> AssessmentOverview:
    """Get assessment statistics."""
    # Total assessments
    result = await db.execute(
        select(func.count(Assessment.id))
        .where(Assessment.organization_id == org_id)
    )
    total_assessments = result.scalar() or 0

    # By status
    result = await db.execute(
        select(Assessment.status, func.count(Assessment.id))
        .where(Assessment.organization_id == org_id)
        .group_by(Assessment.status)
    )
    status_counts = {s.value: 0 for s in AssessmentStatus}
    for status, count in result.all():
        status_counts[status.value] = count

    pending = status_counts.get("draft", 0) + status_counts.get("sent", 0)
    in_progress = status_counts.get("in_progress", 0) + status_counts.get("submitted", 0)
    completed = status_counts.get("approved", 0)

    # Average completion rate
    result = await db.execute(
        select(func.avg(Assessment.completion_percentage))
        .where(Assessment.organization_id == org_id)
    )
    avg_completion = result.scalar() or 0.0

    # Average score (for completed assessments)
    result = await db.execute(
        select(func.avg(Assessment.score))
        .where(
            Assessment.organization_id == org_id,
            Assessment.score != None
        )
    )
    avg_score = result.scalar() or 0.0

    # Overdue assessments
    result = await db.execute(
        select(func.count(Assessment.id))
        .where(
            Assessment.organization_id == org_id,
            Assessment.due_date != None,
            Assessment.due_date < datetime.utcnow(),
            Assessment.status.not_in([AssessmentStatus.APPROVED, AssessmentStatus.REJECTED])
        )
    )
    overdue = result.scalar() or 0

    return AssessmentOverview(
        total_assessments=total_assessments,
        pending_assessments=pending,
        in_progress_assessments=in_progress,
        completed_assessments=completed,
        avg_completion_rate=round(avg_completion, 1),
        avg_score=round(avg_score, 1),
        overdue_assessments=overdue
    )


async def _get_monitoring_overview(db: AsyncSession, org_id: UUID) -> MonitoringOverview:
    """Get monitoring statistics."""
    # Total events
    result = await db.execute(
        select(func.count(MonitoringEvent.id))
        .where(MonitoringEvent.organization_id == org_id)
    )
    total_events = result.scalar() or 0

    # New events
    result = await db.execute(
        select(func.count(MonitoringEvent.id))
        .where(
            MonitoringEvent.organization_id == org_id,
            MonitoringEvent.status == EventStatus.NEW
        )
    )
    new_events = result.scalar() or 0

    # Critical events
    result = await db.execute(
        select(func.count(MonitoringEvent.id))
        .where(
            MonitoringEvent.organization_id == org_id,
            MonitoringEvent.severity == EventSeverity.CRITICAL,
            MonitoringEvent.status.not_in([EventStatus.RESOLVED, EventStatus.DISMISSED])
        )
    )
    critical_events = result.scalar() or 0

    # Events in last 24 hours
    yesterday = datetime.utcnow() - timedelta(hours=24)
    result = await db.execute(
        select(func.count(MonitoringEvent.id))
        .where(
            MonitoringEvent.organization_id == org_id,
            MonitoringEvent.detected_at >= yesterday
        )
    )
    events_24h = result.scalar() or 0

    # Events in last 7 days
    last_week = datetime.utcnow() - timedelta(days=7)
    result = await db.execute(
        select(func.count(MonitoringEvent.id))
        .where(
            MonitoringEvent.organization_id == org_id,
            MonitoringEvent.detected_at >= last_week
        )
    )
    events_7d = result.scalar() or 0

    # By type
    result = await db.execute(
        select(MonitoringEvent.event_type, func.count(MonitoringEvent.id))
        .where(MonitoringEvent.organization_id == org_id)
        .group_by(MonitoringEvent.event_type)
    )
    by_type = {}
    for event_type, count in result.all():
        by_type[event_type.value] = count

    return MonitoringOverview(
        total_events=total_events,
        new_events=new_events,
        critical_events=critical_events,
        events_last_24h=events_24h,
        events_last_7d=events_7d,
        by_type=by_type
    )


async def _get_recent_activity(db: AsyncSession, org_id: UUID) -> RecentActivity:
    """Get recent activity feed."""
    activities = []

    # Recent vendors
    result = await db.execute(
        select(Vendor)
        .where(Vendor.organization_id == org_id)
        .order_by(Vendor.created_at.desc())
        .limit(3)
    )
    for vendor in result.scalars():
        activities.append(ActivityItem(
            id=vendor.id,
            type="vendor_created",
            title=f"New vendor added: {vendor.name}",
            description=f"{vendor.name} was added to your vendor inventory",
            entity_type="vendor",
            entity_id=vendor.id,
            created_at=vendor.created_at
        ))

    # Recent assessments
    result = await db.execute(
        select(Assessment)
        .where(Assessment.organization_id == org_id)
        .order_by(Assessment.created_at.desc())
        .limit(3)
    )
    for assessment in result.scalars():
        activities.append(ActivityItem(
            id=assessment.id,
            type="assessment_created",
            title=f"Assessment created: {assessment.name}",
            description=f"New {assessment.assessment_type.value} assessment",
            entity_type="assessment",
            entity_id=assessment.id,
            created_at=assessment.created_at
        ))

    # Recent risks
    result = await db.execute(
        select(Risk)
        .where(Risk.organization_id == org_id)
        .order_by(Risk.identified_at.desc())
        .limit(3)
    )
    for risk in result.scalars():
        activities.append(ActivityItem(
            id=risk.id,
            type="risk_identified",
            title=f"Risk identified: {risk.title}",
            description=f"{risk.severity.value.upper()} severity risk in {risk.category.value}",
            entity_type="risk",
            entity_id=risk.id,
            created_at=risk.identified_at
        ))

    # Sort by time and limit
    activities.sort(key=lambda x: x.created_at, reverse=True)

    return RecentActivity(items=activities[:10])


@router.get("/vendor-risk-distribution", response_model=VendorRiskDistribution)
async def get_vendor_risk_distribution(
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Get vendor distribution by risk score ranges.
    """
    org_id = current_user.organization_id

    # Low risk (0-25)
    result = await db.execute(
        select(func.count(Vendor.id))
        .where(Vendor.organization_id == org_id, Vendor.risk_score <= 25)
    )
    low_risk = result.scalar() or 0

    # Medium risk (26-50)
    result = await db.execute(
        select(func.count(Vendor.id))
        .where(
            Vendor.organization_id == org_id,
            Vendor.risk_score > 25,
            Vendor.risk_score <= 50
        )
    )
    medium_risk = result.scalar() or 0

    # High risk (51-75)
    result = await db.execute(
        select(func.count(Vendor.id))
        .where(
            Vendor.organization_id == org_id,
            Vendor.risk_score > 50,
            Vendor.risk_score <= 75
        )
    )
    high_risk = result.scalar() or 0

    # Critical risk (76-100)
    result = await db.execute(
        select(func.count(Vendor.id))
        .where(Vendor.organization_id == org_id, Vendor.risk_score > 75)
    )
    critical_risk = result.scalar() or 0

    return VendorRiskDistribution(
        low_risk=low_risk,
        medium_risk=medium_risk,
        high_risk=high_risk,
        critical_risk=critical_risk
    )


@router.get("/high-risk-vendors")
async def get_high_risk_vendors(
    limit: int = Query(10, ge=1, le=50),
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Get top vendors by risk score.
    """
    result = await db.execute(
        select(Vendor)
        .where(Vendor.organization_id == current_user.organization_id)
        .order_by(Vendor.risk_score.desc())
        .limit(limit)
    )

    vendors = result.scalars().all()
    return [
        {
            "id": str(v.id),
            "name": v.name,
            "risk_score": v.risk_score,
            "criticality": v.criticality.value,
            "status": v.status.value
        }
        for v in vendors
    ]
