"""Risk management API routes."""
from datetime import datetime
from typing import List, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.database import get_db
from app.models.user import User
from app.models.vendor import Vendor
from app.models.risk import Risk, RiskFactor, RiskSeverity, RiskStatus, RiskCategory
from app.schemas.risk import (
    RiskCreate, RiskUpdate, RiskResponse, RiskListResponse,
    RiskFactorCreate, RiskFactorResponse, RiskScoreResponse
)
from app.api.deps import get_current_active_user, Pagination
from app.services.ai_risk_scoring import AIRiskScoringService
from app.services.risk_events import trigger_risk_recalculation

router = APIRouter()


@router.get("", response_model=RiskListResponse)
async def list_risks(
    pagination: Pagination = Depends(),
    vendor_id: Optional[UUID] = None,
    severity: Optional[RiskSeverity] = None,
    status: Optional[RiskStatus] = None,
    category: Optional[RiskCategory] = None,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """
    List all risks for the organization.

    Supports filtering by vendor, severity, status, and category.
    """
    query = select(Risk).where(Risk.organization_id == current_user.organization_id)

    if vendor_id:
        query = query.where(Risk.vendor_id == vendor_id)
    if severity:
        query = query.where(Risk.severity == severity)
    if status:
        query = query.where(Risk.status == status)
    if category:
        query = query.where(Risk.category == category)

    # Get total count
    count_query = select(func.count()).select_from(query.subquery())
    total_result = await db.execute(count_query)
    total = total_result.scalar()

    # Get paginated results
    query = query.order_by(Risk.identified_at.desc())
    query = query.offset(pagination.offset).limit(pagination.limit)
    result = await db.execute(query)
    risks = result.scalars().all()

    return RiskListResponse(
        items=risks,
        total=total,
        page=pagination.page,
        page_size=pagination.page_size,
        total_pages=(total + pagination.page_size - 1) // pagination.page_size
    )


@router.post("", response_model=RiskResponse, status_code=status.HTTP_201_CREATED)
async def create_risk(
    risk_data: RiskCreate,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Create a new risk finding.
    """
    # Verify vendor exists
    result = await db.execute(
        select(Vendor).where(
            Vendor.id == risk_data.vendor_id,
            Vendor.organization_id == current_user.organization_id
        )
    )
    if not result.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="Vendor not found")

    # Calculate risk score from likelihood and impact
    risk_score = None
    if risk_data.likelihood and risk_data.impact:
        risk_score = (risk_data.likelihood * risk_data.impact) * 4  # Scale to 0-100

    risk = Risk(
        **risk_data.model_dump(exclude={"compliance_impact"}),
        organization_id=current_user.organization_id,
        risk_score=risk_score,
        compliance_impact=risk_data.compliance_impact
    )

    db.add(risk)
    await db.commit()
    await db.refresh(risk)

    # Trigger risk score recalculation for the vendor
    await trigger_risk_recalculation(risk.vendor_id, db)

    return risk


@router.get("/{risk_id}", response_model=RiskResponse)
async def get_risk(
    risk_id: UUID,
    include_factors: bool = Query(False, description="Include risk factors"),
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Get a specific risk by ID.
    """
    query = select(Risk).where(
        Risk.id == risk_id,
        Risk.organization_id == current_user.organization_id
    )

    if include_factors:
        query = query.options(selectinload(Risk.factors))

    result = await db.execute(query)
    risk = result.scalar_one_or_none()

    if not risk:
        raise HTTPException(status_code=404, detail="Risk not found")

    return risk


@router.patch("/{risk_id}", response_model=RiskResponse)
async def update_risk(
    risk_id: UUID,
    risk_data: RiskUpdate,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Update a risk.
    """
    result = await db.execute(
        select(Risk).where(
            Risk.id == risk_id,
            Risk.organization_id == current_user.organization_id
        )
    )
    risk = result.scalar_one_or_none()

    if not risk:
        raise HTTPException(status_code=404, detail="Risk not found")

    update_data = risk_data.model_dump(exclude_unset=True)

    # Recalculate risk score if likelihood or impact changed
    likelihood = update_data.get("likelihood", risk.likelihood)
    impact = update_data.get("impact", risk.impact)
    if likelihood and impact:
        update_data["risk_score"] = (likelihood * impact) * 4

    # Handle status transitions
    if "status" in update_data:
        new_status = update_data["status"]
        if new_status in [RiskStatus.MITIGATED, RiskStatus.CLOSED, RiskStatus.ACCEPTED]:
            update_data["resolved_at"] = datetime.utcnow()

    for field, value in update_data.items():
        setattr(risk, field, value)

    await db.commit()
    await db.refresh(risk)

    # Trigger risk score recalculation for the vendor
    await trigger_risk_recalculation(risk.vendor_id, db)

    return risk


@router.delete("/{risk_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_risk(
    risk_id: UUID,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Delete a risk.
    """
    result = await db.execute(
        select(Risk).where(
            Risk.id == risk_id,
            Risk.organization_id == current_user.organization_id
        )
    )
    risk = result.scalar_one_or_none()

    if not risk:
        raise HTTPException(status_code=404, detail="Risk not found")

    await db.delete(risk)
    await db.commit()


@router.post("/{risk_id}/factors", response_model=RiskFactorResponse, status_code=status.HTTP_201_CREATED)
async def add_risk_factor(
    risk_id: UUID,
    factor_data: RiskFactorCreate,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Add a contributing factor to a risk.
    """
    # Verify risk exists
    result = await db.execute(
        select(Risk).where(
            Risk.id == risk_id,
            Risk.organization_id == current_user.organization_id
        )
    )
    if not result.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="Risk not found")

    factor = RiskFactor(
        **factor_data.model_dump(),
        risk_id=risk_id
    )
    db.add(factor)
    await db.commit()
    await db.refresh(factor)

    return factor


@router.get("/vendor/{vendor_id}/score", response_model=RiskScoreResponse)
async def get_vendor_risk_score(
    vendor_id: UUID,
    recalculate: bool = Query(False, description="Force recalculation of risk score"),
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Get the risk score for a vendor.

    Optionally recalculate the score using AI.
    """
    # Verify vendor exists
    result = await db.execute(
        select(Vendor).where(
            Vendor.id == vendor_id,
            Vendor.organization_id == current_user.organization_id
        )
    )
    vendor = result.scalar_one_or_none()

    if not vendor:
        raise HTTPException(status_code=404, detail="Vendor not found")

    if recalculate or not vendor.risk_score_updated_at:
        risk_service = AIRiskScoringService(db)
        score_result = await risk_service.calculate_risk_score(vendor_id)
        return RiskScoreResponse(
            vendor_id=vendor_id,
            risk_score=score_result["risk_score"],
            severity=score_result["severity"],
            factors=score_result["factors"],
            explanation=score_result["explanation"],
            recommendations=score_result["recommendations"],
            calculated_at=datetime.fromisoformat(score_result["calculated_at"])
        )

    # Return cached score
    severity = "low"
    if vendor.risk_score >= 76:
        severity = "critical"
    elif vendor.risk_score >= 51:
        severity = "high"
    elif vendor.risk_score >= 26:
        severity = "medium"

    return RiskScoreResponse(
        vendor_id=vendor_id,
        risk_score=vendor.risk_score,
        severity=severity,
        factors=[],
        explanation=f"Cached risk score of {vendor.risk_score}. Set recalculate=true for detailed analysis.",
        recommendations=[],
        calculated_at=vendor.risk_score_updated_at or vendor.updated_at
    )


@router.get("/summary/by-severity")
async def get_risks_by_severity(
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Get risk count grouped by severity.
    """
    result = await db.execute(
        select(Risk.severity, func.count(Risk.id))
        .where(Risk.organization_id == current_user.organization_id)
        .where(Risk.status.in_([RiskStatus.OPEN, RiskStatus.IN_PROGRESS]))
        .group_by(Risk.severity)
    )

    severity_counts = {s.value: 0 for s in RiskSeverity}
    for severity, count in result.all():
        severity_counts[severity.value] = count

    return severity_counts


@router.get("/summary/by-category")
async def get_risks_by_category(
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Get risk count grouped by category.
    """
    result = await db.execute(
        select(Risk.category, func.count(Risk.id))
        .where(Risk.organization_id == current_user.organization_id)
        .where(Risk.status.in_([RiskStatus.OPEN, RiskStatus.IN_PROGRESS]))
        .group_by(Risk.category)
    )

    category_counts = {c.value: 0 for c in RiskCategory}
    for category, count in result.all():
        category_counts[category.value] = count

    return category_counts
