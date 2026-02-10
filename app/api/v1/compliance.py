"""Compliance management API routes."""
from datetime import datetime, timedelta
from typing import List, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy import select, func, and_
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.database import get_db
from app.models.user import User
from app.models.vendor import Vendor
from app.models.compliance import (
    ComplianceRecord, ComplianceCertification,
    ComplianceFramework, CertificationStatus
)
from app.schemas.compliance import (
    ComplianceRecordCreate, ComplianceRecordUpdate, ComplianceRecordResponse,
    ComplianceRecordListResponse, ComplianceCertificationCreate,
    ComplianceCertificationResponse, ComplianceSummary
)
from app.api.deps import get_current_active_user, Pagination
from app.services.risk_events import trigger_risk_recalculation

router = APIRouter()


@router.get("", response_model=ComplianceRecordListResponse)
async def list_compliance_records(
    pagination: Pagination = Depends(),
    vendor_id: Optional[UUID] = None,
    framework: Optional[ComplianceFramework] = None,
    status: Optional[CertificationStatus] = None,
    expiring_within_days: Optional[int] = Query(None, description="Filter by expiring within N days"),
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """
    List all compliance records for the organization.
    """
    query = select(ComplianceRecord).where(
        ComplianceRecord.organization_id == current_user.organization_id
    )

    if vendor_id:
        query = query.where(ComplianceRecord.vendor_id == vendor_id)
    if framework:
        query = query.where(ComplianceRecord.framework == framework)
    if status:
        query = query.where(ComplianceRecord.status == status)
    if expiring_within_days:
        expiry_date = datetime.utcnow() + timedelta(days=expiring_within_days)
        query = query.where(
            and_(
                ComplianceRecord.expiration_date != None,
                ComplianceRecord.expiration_date <= expiry_date,
                ComplianceRecord.expiration_date >= datetime.utcnow()
            )
        )

    # Get total count
    count_query = select(func.count()).select_from(query.subquery())
    total_result = await db.execute(count_query)
    total = total_result.scalar()

    # Get paginated results
    query = query.order_by(ComplianceRecord.expiration_date.asc().nullslast())
    query = query.offset(pagination.offset).limit(pagination.limit)
    result = await db.execute(query)
    records = result.scalars().all()

    return ComplianceRecordListResponse(
        items=records,
        total=total,
        page=pagination.page,
        page_size=pagination.page_size,
        total_pages=(total + pagination.page_size - 1) // pagination.page_size
    )


@router.post("", response_model=ComplianceRecordResponse, status_code=status.HTTP_201_CREATED)
async def create_compliance_record(
    record_data: ComplianceRecordCreate,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Create a new compliance record.
    """
    # Verify vendor exists
    result = await db.execute(
        select(Vendor).where(
            Vendor.id == record_data.vendor_id,
            Vendor.organization_id == current_user.organization_id
        )
    )
    if not result.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="Vendor not found")

    # Determine status based on expiration date
    status = record_data.status
    if record_data.expiration_date:
        days_until_expiry = (record_data.expiration_date - datetime.utcnow()).days
        if days_until_expiry < 0:
            status = CertificationStatus.EXPIRED
        elif days_until_expiry <= 90:
            status = CertificationStatus.EXPIRING_SOON

    record = ComplianceRecord(
        **record_data.model_dump(exclude={"status"}),
        organization_id=current_user.organization_id,
        status=status
    )

    db.add(record)
    await db.commit()
    await db.refresh(record)

    # Trigger risk score recalculation for the vendor
    await trigger_risk_recalculation(record.vendor_id, db)

    return record


@router.get("/{record_id}", response_model=ComplianceRecordResponse)
async def get_compliance_record(
    record_id: UUID,
    include_certifications: bool = Query(False, description="Include control-level certifications"),
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Get a specific compliance record by ID.
    """
    query = select(ComplianceRecord).where(
        ComplianceRecord.id == record_id,
        ComplianceRecord.organization_id == current_user.organization_id
    )

    if include_certifications:
        query = query.options(selectinload(ComplianceRecord.certifications))

    result = await db.execute(query)
    record = result.scalar_one_or_none()

    if not record:
        raise HTTPException(status_code=404, detail="Compliance record not found")

    return record


@router.patch("/{record_id}", response_model=ComplianceRecordResponse)
async def update_compliance_record(
    record_id: UUID,
    record_data: ComplianceRecordUpdate,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Update a compliance record.
    """
    result = await db.execute(
        select(ComplianceRecord).where(
            ComplianceRecord.id == record_id,
            ComplianceRecord.organization_id == current_user.organization_id
        )
    )
    record = result.scalar_one_or_none()

    if not record:
        raise HTTPException(status_code=404, detail="Compliance record not found")

    update_data = record_data.model_dump(exclude_unset=True)

    # Update status based on new expiration date
    if "expiration_date" in update_data and update_data["expiration_date"]:
        days_until_expiry = (update_data["expiration_date"] - datetime.utcnow()).days
        if days_until_expiry < 0:
            update_data["status"] = CertificationStatus.EXPIRED
        elif days_until_expiry <= 90:
            update_data["status"] = CertificationStatus.EXPIRING_SOON
        else:
            update_data["status"] = CertificationStatus.VALID

    for field, value in update_data.items():
        setattr(record, field, value)

    await db.commit()
    await db.refresh(record)

    # Trigger risk score recalculation for the vendor
    await trigger_risk_recalculation(record.vendor_id, db)

    return record


@router.delete("/{record_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_compliance_record(
    record_id: UUID,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Delete a compliance record.
    """
    result = await db.execute(
        select(ComplianceRecord).where(
            ComplianceRecord.id == record_id,
            ComplianceRecord.organization_id == current_user.organization_id
        )
    )
    record = result.scalar_one_or_none()

    if not record:
        raise HTTPException(status_code=404, detail="Compliance record not found")

    await db.delete(record)
    await db.commit()


@router.post("/{record_id}/verify")
async def verify_compliance_record(
    record_id: UUID,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Mark a compliance record as verified.
    """
    result = await db.execute(
        select(ComplianceRecord).where(
            ComplianceRecord.id == record_id,
            ComplianceRecord.organization_id == current_user.organization_id
        )
    )
    record = result.scalar_one_or_none()

    if not record:
        raise HTTPException(status_code=404, detail="Compliance record not found")

    record.verified_by = current_user.id
    record.verified_at = datetime.utcnow()
    await db.commit()

    return {"message": "Compliance record verified", "verified_at": record.verified_at}


@router.post("/{record_id}/certifications", response_model=ComplianceCertificationResponse)
async def add_certification(
    record_id: UUID,
    certification_data: ComplianceCertificationCreate,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Add a control-level certification to a compliance record.
    """
    result = await db.execute(
        select(ComplianceRecord).where(
            ComplianceRecord.id == record_id,
            ComplianceRecord.organization_id == current_user.organization_id
        )
    )
    if not result.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="Compliance record not found")

    certification = ComplianceCertification(
        **certification_data.model_dump(),
        compliance_record_id=record_id
    )
    db.add(certification)
    await db.commit()
    await db.refresh(certification)

    return certification


@router.get("/summary/overview", response_model=ComplianceSummary)
async def get_compliance_summary(
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Get compliance summary for the organization.
    """
    # Get total records
    result = await db.execute(
        select(func.count(ComplianceRecord.id))
        .where(ComplianceRecord.organization_id == current_user.organization_id)
    )
    total_records = result.scalar() or 0

    # Get counts by status
    result = await db.execute(
        select(ComplianceRecord.status, func.count(ComplianceRecord.id))
        .where(ComplianceRecord.organization_id == current_user.organization_id)
        .group_by(ComplianceRecord.status)
    )

    status_counts = {s.value: 0 for s in CertificationStatus}
    for status, count in result.all():
        status_counts[status.value] = count

    # Get framework coverage
    result = await db.execute(
        select(ComplianceRecord.framework)
        .where(ComplianceRecord.organization_id == current_user.organization_id)
        .where(ComplianceRecord.status == CertificationStatus.VALID)
        .distinct()
    )
    valid_frameworks = {row[0].value for row in result.all()}
    framework_coverage = {f.value: f.value in valid_frameworks for f in ComplianceFramework}

    return ComplianceSummary(
        total_records=total_records,
        valid_count=status_counts.get("valid", 0),
        expiring_soon_count=status_counts.get("expiring_soon", 0),
        expired_count=status_counts.get("expired", 0),
        pending_count=status_counts.get("pending", 0),
        framework_coverage=framework_coverage
    )


@router.get("/expiring", response_model=List[ComplianceRecordResponse])
async def get_expiring_certifications(
    days: int = Query(90, description="Number of days to look ahead"),
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Get certifications expiring within the specified number of days.
    """
    expiry_date = datetime.utcnow() + timedelta(days=days)

    result = await db.execute(
        select(ComplianceRecord)
        .where(
            ComplianceRecord.organization_id == current_user.organization_id,
            ComplianceRecord.expiration_date != None,
            ComplianceRecord.expiration_date <= expiry_date,
            ComplianceRecord.expiration_date >= datetime.utcnow()
        )
        .order_by(ComplianceRecord.expiration_date.asc())
    )

    return result.scalars().all()
