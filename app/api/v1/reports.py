"""Report generation API routes for VendorShield AI platform."""
import csv
import io
from datetime import datetime, timedelta
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.database import get_db
from app.models.user import User
from app.models.vendor import Vendor, VendorStatus, CriticalityLevel
from app.models.assessment import (
    Assessment, AssessmentStatus, AssessmentQuestion,
    AssessmentResponse as AssessmentResponseModel,
)
from app.models.risk import Risk, RiskSeverity, RiskStatus, RiskCategory
from app.models.compliance import ComplianceRecord, CertificationStatus, ComplianceFramework
from app.models.monitoring import MonitoringEvent, EventSeverity, EventStatus
from app.api.deps import get_current_active_user, Pagination
from app.services.ai_risk_scoring import AIRiskScoringService

router = APIRouter()


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _risk_level_label(score: float) -> str:
    """Return a human-readable risk level for a numeric score (0-100)."""
    if score >= 76:
        return "critical"
    elif score >= 51:
        return "high"
    elif score >= 26:
        return "medium"
    return "low"


def _csv_streaming_response(output: io.StringIO, filename: str) -> StreamingResponse:
    """Wrap a StringIO CSV buffer in a StreamingResponse."""
    output.seek(0)
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


# ---------------------------------------------------------------------------
# 1. GET /reports/vendor/{vendor_id} - Full vendor risk report
# ---------------------------------------------------------------------------

@router.get("/vendor/{vendor_id}")
async def get_vendor_report(
    vendor_id: UUID,
    format: Optional[str] = Query("json", description="Response format: json or csv"),
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Generate a comprehensive risk report for a single vendor.

    Returns vendor information, risk score with contributing factors,
    compliance status, recent assessments, monitoring events, and
    AI-generated recommendations.
    """
    # Fetch vendor with all relationships eagerly loaded
    result = await db.execute(
        select(Vendor)
        .options(
            selectinload(Vendor.assessments),
            selectinload(Vendor.risks),
            selectinload(Vendor.compliance_records),
            selectinload(Vendor.monitoring_events),
        )
        .where(
            Vendor.id == vendor_id,
            Vendor.organization_id == current_user.organization_id,
        )
    )
    vendor = result.scalar_one_or_none()

    if not vendor:
        raise HTTPException(status_code=404, detail="Vendor not found")

    # --- Risk score & factors ---
    risk_service = AIRiskScoringService(db)
    try:
        score_result = await risk_service.calculate_risk_score(vendor_id)
    except Exception:
        score_result = {
            "risk_score": vendor.risk_score,
            "severity": _risk_level_label(vendor.risk_score),
            "factors": [],
            "recommendations": [],
        }

    # --- Compliance records ---
    compliance_items = [
        {
            "id": str(cr.id),
            "framework": cr.framework.value,
            "status": cr.status.value,
            "expiration_date": cr.expiration_date.isoformat() if cr.expiration_date else None,
            "certifying_body": cr.certifying_body,
        }
        for cr in vendor.compliance_records
    ]

    # --- Recent assessments ---
    recent_assessments = sorted(
        vendor.assessments, key=lambda a: a.created_at, reverse=True
    )[:5]
    assessment_items = [
        {
            "id": str(a.id),
            "name": a.name,
            "status": a.status.value,
            "score": a.score,
            "completion_percentage": a.completion_percentage,
            "created_at": a.created_at.isoformat(),
        }
        for a in recent_assessments
    ]

    # --- Monitoring events (last 90 days) ---
    ninety_days_ago = datetime.utcnow() - timedelta(days=90)
    recent_events = [
        e for e in vendor.monitoring_events if e.detected_at >= ninety_days_ago
    ]
    recent_events.sort(key=lambda e: e.detected_at, reverse=True)
    event_items = [
        {
            "id": str(e.id),
            "title": e.title,
            "severity": e.severity.value,
            "status": e.status.value,
            "detected_at": e.detected_at.isoformat(),
        }
        for e in recent_events[:10]
    ]

    # --- Open risks ---
    open_risks = [
        r for r in vendor.risks
        if r.status in (RiskStatus.OPEN, RiskStatus.IN_PROGRESS)
    ]
    open_risks.sort(
        key=lambda r: {"critical": 0, "high": 1, "medium": 2, "low": 3, "info": 4}.get(
            r.severity.value, 5
        )
    )
    risk_items = [
        {
            "id": str(r.id),
            "title": r.title,
            "severity": r.severity.value,
            "category": r.category.value,
            "status": r.status.value,
            "identified_at": r.identified_at.isoformat(),
        }
        for r in open_risks
    ]

    report = {
        "report_type": "vendor_risk_report",
        "generated_at": datetime.utcnow().isoformat(),
        "vendor": {
            "id": str(vendor.id),
            "name": vendor.name,
            "legal_name": vendor.legal_name,
            "category": vendor.category.value if vendor.category else None,
            "criticality": vendor.criticality.value if vendor.criticality else None,
            "status": vendor.status.value if vendor.status else None,
            "website": vendor.website,
            "headquarters_country": vendor.headquarters_country,
            "industry": vendor.industry,
        },
        "risk_score": {
            "score": score_result.get("risk_score", vendor.risk_score),
            "severity": score_result.get("severity", _risk_level_label(vendor.risk_score)),
            "factors": score_result.get("factors", []),
        },
        "compliance": compliance_items,
        "recent_assessments": assessment_items,
        "monitoring_events": event_items,
        "open_risks": risk_items,
        "recommendations": score_result.get("recommendations", []),
    }

    # Optional CSV rendering
    if format and format.lower() == "csv":
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow([
            "Field", "Value",
        ])
        writer.writerow(["Vendor Name", vendor.name])
        writer.writerow(["Risk Score", score_result.get("risk_score", vendor.risk_score)])
        writer.writerow(["Severity", score_result.get("severity", "")])
        writer.writerow(["Status", vendor.status.value if vendor.status else ""])
        writer.writerow(["Criticality", vendor.criticality.value if vendor.criticality else ""])
        writer.writerow(["Open Risks", len(open_risks)])
        writer.writerow(["Compliance Records", len(compliance_items)])
        writer.writerow(["Recent Assessments", len(assessment_items)])
        writer.writerow(["Monitoring Events (90d)", len(event_items)])

        for rec in score_result.get("recommendations", []):
            writer.writerow(["Recommendation", rec])

        return _csv_streaming_response(output, f"vendor_report_{vendor_id}.csv")

    return report


# ---------------------------------------------------------------------------
# 2. GET /reports/compliance-summary - Organization-wide compliance report
# ---------------------------------------------------------------------------

@router.get("/compliance-summary")
async def get_compliance_summary_report(
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Organization-wide compliance summary report.

    Returns per-framework compliance status, expiring certifications,
    and coverage gaps across all vendors.
    """
    org_id = current_user.organization_id

    # All compliance records
    result = await db.execute(
        select(ComplianceRecord)
        .where(ComplianceRecord.organization_id == org_id)
    )
    records = result.scalars().all()

    # --- Per-framework breakdown ---
    framework_map: dict = {}
    for rec in records:
        fw = rec.framework.value
        if fw not in framework_map:
            framework_map[fw] = {"valid": 0, "expiring_soon": 0, "expired": 0, "pending": 0, "total": 0}
        framework_map[fw]["total"] += 1
        if rec.status == CertificationStatus.VALID:
            framework_map[fw]["valid"] += 1
        elif rec.status == CertificationStatus.EXPIRING_SOON:
            framework_map[fw]["expiring_soon"] += 1
        elif rec.status == CertificationStatus.EXPIRED:
            framework_map[fw]["expired"] += 1
        elif rec.status == CertificationStatus.PENDING:
            framework_map[fw]["pending"] += 1

    # --- Expiring certifications (next 90 days) ---
    expiry_threshold = datetime.utcnow() + timedelta(days=90)
    expiring_certs = [
        {
            "id": str(r.id),
            "vendor_id": str(r.vendor_id),
            "framework": r.framework.value,
            "expiration_date": r.expiration_date.isoformat() if r.expiration_date else None,
            "status": r.status.value,
        }
        for r in records
        if r.expiration_date and r.expiration_date <= expiry_threshold and r.expiration_date >= datetime.utcnow()
    ]
    expiring_certs.sort(key=lambda c: c["expiration_date"] or "")

    # --- Coverage gaps: active vendors with no compliance records ---
    result = await db.execute(
        select(Vendor)
        .where(
            Vendor.organization_id == org_id,
            Vendor.status == VendorStatus.ACTIVE,
        )
    )
    active_vendors = result.scalars().all()
    vendor_ids_with_compliance = {r.vendor_id for r in records}
    coverage_gaps = [
        {
            "vendor_id": str(v.id),
            "vendor_name": v.name,
            "criticality": v.criticality.value if v.criticality else None,
        }
        for v in active_vendors
        if v.id not in vendor_ids_with_compliance
    ]

    # Overall compliance rate
    total_records = len(records)
    valid_count = sum(1 for r in records if r.status == CertificationStatus.VALID)
    compliance_rate = (valid_count / total_records * 100) if total_records > 0 else 0.0

    return {
        "report_type": "compliance_summary",
        "generated_at": datetime.utcnow().isoformat(),
        "overall_compliance_rate": round(compliance_rate, 1),
        "total_records": total_records,
        "per_framework": framework_map,
        "expiring_certifications": expiring_certs,
        "coverage_gaps": coverage_gaps,
    }


# ---------------------------------------------------------------------------
# 3. GET /reports/risk-summary - Organization risk posture report
# ---------------------------------------------------------------------------

@router.get("/risk-summary")
async def get_risk_summary_report(
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Organization-level risk posture report.

    Returns risk score distribution across vendors, top risk vendors,
    and risk trends broken down by category.
    """
    org_id = current_user.organization_id

    # --- Risk distribution (vendor risk scores) ---
    result = await db.execute(
        select(Vendor.risk_score).where(Vendor.organization_id == org_id)
    )
    scores = [row[0] for row in result.all() if row[0] is not None]

    distribution = {"low": 0, "medium": 0, "high": 0, "critical": 0}
    for s in scores:
        distribution[_risk_level_label(s)] += 1

    avg_risk_score = round(sum(scores) / len(scores), 1) if scores else 0.0

    # --- Top risk vendors ---
    result = await db.execute(
        select(Vendor)
        .where(Vendor.organization_id == org_id)
        .order_by(Vendor.risk_score.desc())
        .limit(10)
    )
    top_vendors = [
        {
            "id": str(v.id),
            "name": v.name,
            "risk_score": v.risk_score,
            "criticality": v.criticality.value if v.criticality else None,
            "status": v.status.value if v.status else None,
        }
        for v in result.scalars().all()
    ]

    # --- Risk counts by category ---
    result = await db.execute(
        select(Risk.category, func.count(Risk.id))
        .where(
            Risk.organization_id == org_id,
            Risk.status.in_([RiskStatus.OPEN, RiskStatus.IN_PROGRESS]),
        )
        .group_by(Risk.category)
    )
    risks_by_category = {}
    for category, count in result.all():
        risks_by_category[category.value] = count

    # --- Risk counts by severity ---
    result = await db.execute(
        select(Risk.severity, func.count(Risk.id))
        .where(
            Risk.organization_id == org_id,
            Risk.status.in_([RiskStatus.OPEN, RiskStatus.IN_PROGRESS]),
        )
        .group_by(Risk.severity)
    )
    risks_by_severity = {}
    for severity, count in result.all():
        risks_by_severity[severity.value] = count

    # --- Recent risk trend (last 6 months, grouped by month) ---
    six_months_ago = datetime.utcnow() - timedelta(days=180)
    result = await db.execute(
        select(Risk)
        .where(
            Risk.organization_id == org_id,
            Risk.identified_at >= six_months_ago,
        )
        .order_by(Risk.identified_at.asc())
    )
    all_recent_risks = result.scalars().all()

    monthly_trend: dict = {}
    for r in all_recent_risks:
        month_key = r.identified_at.strftime("%Y-%m")
        if month_key not in monthly_trend:
            monthly_trend[month_key] = {"total": 0, "critical": 0, "high": 0, "medium": 0, "low": 0}
        monthly_trend[month_key]["total"] += 1
        sev = r.severity.value if r.severity.value in monthly_trend[month_key] else "low"
        monthly_trend[month_key][sev] += 1

    risk_trend = [
        {"month": month, **counts}
        for month, counts in sorted(monthly_trend.items())
    ]

    return {
        "report_type": "risk_summary",
        "generated_at": datetime.utcnow().isoformat(),
        "average_risk_score": avg_risk_score,
        "risk_distribution": distribution,
        "top_risk_vendors": top_vendors,
        "risks_by_category": risks_by_category,
        "risks_by_severity": risks_by_severity,
        "risk_trend": risk_trend,
    }


# ---------------------------------------------------------------------------
# 4. GET /reports/assessment/{assessment_id} - Single assessment report
# ---------------------------------------------------------------------------

@router.get("/assessment/{assessment_id}")
async def get_assessment_report(
    assessment_id: UUID,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Detailed report for a single assessment including all questions and
    vendor responses.
    """
    result = await db.execute(
        select(Assessment)
        .options(
            selectinload(Assessment.questions).selectinload(AssessmentQuestion.response),
            selectinload(Assessment.vendor),
        )
        .where(
            Assessment.id == assessment_id,
            Assessment.organization_id == current_user.organization_id,
        )
    )
    assessment = result.scalar_one_or_none()

    if not assessment:
        raise HTTPException(status_code=404, detail="Assessment not found")

    # Build question/response pairs ordered by question number
    questions_sorted = sorted(assessment.questions, key=lambda q: q.question_number)
    qa_items = []
    for q in questions_sorted:
        resp = q.response
        qa_items.append({
            "question_number": q.question_number,
            "section": q.section,
            "category": q.category,
            "question_text": q.question_text,
            "question_type": q.question_type,
            "is_required": q.is_required,
            "requires_evidence": q.requires_evidence,
            "weight": q.weight,
            "max_score": q.max_score,
            "response": {
                "response_text": resp.response_text if resp else None,
                "response_value": resp.response_value if resp else None,
                "score": resp.score if resp else None,
                "evidence_files": resp.evidence_files if resp else None,
                "ai_suggested_response": resp.ai_suggested_response if resp else None,
                "ai_confidence_score": resp.ai_confidence_score if resp else None,
                "responded_at": resp.responded_at.isoformat() if resp and resp.responded_at else None,
                "reviewer_notes": resp.reviewer_notes if resp else None,
            } if resp else None,
        })

    return {
        "report_type": "assessment_report",
        "generated_at": datetime.utcnow().isoformat(),
        "assessment": {
            "id": str(assessment.id),
            "name": assessment.name,
            "description": assessment.description,
            "assessment_type": assessment.assessment_type.value,
            "template": assessment.template.value,
            "status": assessment.status.value,
            "score": assessment.score,
            "ai_score": assessment.ai_score,
            "total_questions": assessment.total_questions,
            "answered_questions": assessment.answered_questions,
            "completion_percentage": assessment.completion_percentage,
            "due_date": assessment.due_date.isoformat() if assessment.due_date else None,
            "submitted_at": assessment.submitted_at.isoformat() if assessment.submitted_at else None,
            "reviewed_at": assessment.reviewed_at.isoformat() if assessment.reviewed_at else None,
            "created_at": assessment.created_at.isoformat(),
        },
        "vendor": {
            "id": str(assessment.vendor.id),
            "name": assessment.vendor.name,
        } if assessment.vendor else None,
        "questions_and_responses": qa_items,
    }


# ---------------------------------------------------------------------------
# 5. GET /reports/executive-summary - Executive dashboard data
# ---------------------------------------------------------------------------

@router.get("/executive-summary")
async def get_executive_summary(
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
):
    """
    High-level executive summary suitable for dashboards and leadership
    reports.

    Returns: total vendors, average risk score, compliance rate, open risk
    count, and recent activity highlights.
    """
    org_id = current_user.organization_id

    # Total vendors
    result = await db.execute(
        select(func.count(Vendor.id)).where(Vendor.organization_id == org_id)
    )
    total_vendors = result.scalar() or 0

    # Active vendors
    result = await db.execute(
        select(func.count(Vendor.id)).where(
            Vendor.organization_id == org_id,
            Vendor.status == VendorStatus.ACTIVE,
        )
    )
    active_vendors = result.scalar() or 0

    # Average risk score
    result = await db.execute(
        select(func.avg(Vendor.risk_score)).where(Vendor.organization_id == org_id)
    )
    avg_risk_score = round(result.scalar() or 0.0, 1)

    # Open risks
    result = await db.execute(
        select(func.count(Risk.id)).where(
            Risk.organization_id == org_id,
            Risk.status.in_([RiskStatus.OPEN, RiskStatus.IN_PROGRESS]),
        )
    )
    open_risks = result.scalar() or 0

    # Critical open risks
    result = await db.execute(
        select(func.count(Risk.id)).where(
            Risk.organization_id == org_id,
            Risk.severity == RiskSeverity.CRITICAL,
            Risk.status.in_([RiskStatus.OPEN, RiskStatus.IN_PROGRESS]),
        )
    )
    critical_open_risks = result.scalar() or 0

    # Compliance rate
    result = await db.execute(
        select(func.count(ComplianceRecord.id)).where(
            ComplianceRecord.organization_id == org_id,
        )
    )
    total_compliance = result.scalar() or 0

    result = await db.execute(
        select(func.count(ComplianceRecord.id)).where(
            ComplianceRecord.organization_id == org_id,
            ComplianceRecord.status == CertificationStatus.VALID,
        )
    )
    valid_compliance = result.scalar() or 0
    compliance_rate = round(
        (valid_compliance / total_compliance * 100) if total_compliance > 0 else 0.0, 1
    )

    # Pending assessments
    result = await db.execute(
        select(func.count(Assessment.id)).where(
            Assessment.organization_id == org_id,
            Assessment.status.in_([
                AssessmentStatus.DRAFT,
                AssessmentStatus.SENT,
                AssessmentStatus.IN_PROGRESS,
            ]),
        )
    )
    pending_assessments = result.scalar() or 0

    # Unresolved monitoring events
    result = await db.execute(
        select(func.count(MonitoringEvent.id)).where(
            MonitoringEvent.organization_id == org_id,
            MonitoringEvent.status.not_in([EventStatus.RESOLVED, EventStatus.DISMISSED]),
        )
    )
    unresolved_events = result.scalar() or 0

    # Recent activity (last 7 days)
    seven_days_ago = datetime.utcnow() - timedelta(days=7)

    result = await db.execute(
        select(func.count(Vendor.id)).where(
            Vendor.organization_id == org_id,
            Vendor.created_at >= seven_days_ago,
        )
    )
    new_vendors_7d = result.scalar() or 0

    result = await db.execute(
        select(func.count(Risk.id)).where(
            Risk.organization_id == org_id,
            Risk.identified_at >= seven_days_ago,
        )
    )
    new_risks_7d = result.scalar() or 0

    result = await db.execute(
        select(func.count(MonitoringEvent.id)).where(
            MonitoringEvent.organization_id == org_id,
            MonitoringEvent.detected_at >= seven_days_ago,
        )
    )
    new_events_7d = result.scalar() or 0

    return {
        "report_type": "executive_summary",
        "generated_at": datetime.utcnow().isoformat(),
        "total_vendors": total_vendors,
        "active_vendors": active_vendors,
        "average_risk_score": avg_risk_score,
        "compliance_rate": compliance_rate,
        "open_risks": open_risks,
        "critical_open_risks": critical_open_risks,
        "pending_assessments": pending_assessments,
        "unresolved_monitoring_events": unresolved_events,
        "recent_activity": {
            "new_vendors_7d": new_vendors_7d,
            "new_risks_7d": new_risks_7d,
            "new_monitoring_events_7d": new_events_7d,
        },
    }


# ---------------------------------------------------------------------------
# 6. GET /reports/export/vendors - Export all vendors as CSV
# ---------------------------------------------------------------------------

@router.get("/export/vendors")
async def export_vendors_csv(
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Export all vendors for the organization as a CSV file.
    """
    org_id = current_user.organization_id

    result = await db.execute(
        select(Vendor)
        .where(Vendor.organization_id == org_id)
        .order_by(Vendor.name.asc())
    )
    vendors = result.scalars().all()

    output = io.StringIO()
    writer = csv.writer(output)

    # Header row
    writer.writerow([
        "ID",
        "Name",
        "Legal Name",
        "Category",
        "Criticality",
        "Status",
        "Risk Score",
        "Industry",
        "Website",
        "Headquarters Country",
        "Headquarters City",
        "Employee Count",
        "Annual Revenue",
        "Contract Start Date",
        "Contract End Date",
        "Contract Value",
        "SSO Enabled",
        "API Access",
        "Data Classification",
        "Discovered Via",
        "Created At",
        "Updated At",
    ])

    for v in vendors:
        writer.writerow([
            str(v.id),
            v.name,
            v.legal_name or "",
            v.category.value if v.category else "",
            v.criticality.value if v.criticality else "",
            v.status.value if v.status else "",
            v.risk_score,
            v.industry or "",
            v.website or "",
            v.headquarters_country or "",
            v.headquarters_city or "",
            v.employee_count or "",
            v.annual_revenue or "",
            v.contract_start_date.isoformat() if v.contract_start_date else "",
            v.contract_end_date.isoformat() if v.contract_end_date else "",
            v.contract_value or "",
            v.sso_enabled,
            v.api_access,
            v.data_classification.value if v.data_classification else "",
            v.discovered_via or "",
            v.created_at.isoformat() if v.created_at else "",
            v.updated_at.isoformat() if v.updated_at else "",
        ])

    return _csv_streaming_response(output, "vendors_export.csv")


# ---------------------------------------------------------------------------
# 7. GET /reports/export/risks - Export all open risks as CSV
# ---------------------------------------------------------------------------

@router.get("/export/risks")
async def export_risks_csv(
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Export all open risks for the organization as a CSV file.
    """
    org_id = current_user.organization_id

    result = await db.execute(
        select(Risk)
        .options(selectinload(Risk.vendor))
        .where(
            Risk.organization_id == org_id,
            Risk.status.in_([RiskStatus.OPEN, RiskStatus.IN_PROGRESS]),
        )
        .order_by(Risk.severity.asc(), Risk.identified_at.desc())
    )
    risks = result.scalars().all()

    output = io.StringIO()
    writer = csv.writer(output)

    # Header row
    writer.writerow([
        "ID",
        "Title",
        "Description",
        "Severity",
        "Category",
        "Status",
        "Source",
        "Likelihood",
        "Impact",
        "Risk Score",
        "Vendor ID",
        "Vendor Name",
        "Remediation Plan",
        "Remediation Due Date",
        "Identified At",
        "Created At",
    ])

    for r in risks:
        writer.writerow([
            str(r.id),
            r.title,
            r.description or "",
            r.severity.value if r.severity else "",
            r.category.value if r.category else "",
            r.status.value if r.status else "",
            r.source.value if r.source else "",
            r.likelihood or "",
            r.impact or "",
            r.risk_score or "",
            str(r.vendor_id),
            r.vendor.name if r.vendor else "",
            r.remediation_plan or "",
            r.remediation_due_date.isoformat() if r.remediation_due_date else "",
            r.identified_at.isoformat() if r.identified_at else "",
            r.created_at.isoformat() if r.created_at else "",
        ])

    return _csv_streaming_response(output, "open_risks_export.csv")
