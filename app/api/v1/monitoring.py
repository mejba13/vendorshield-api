"""Monitoring API routes for continuous surveillance."""
from datetime import datetime, timedelta
from typing import List, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.user import User
from app.models.vendor import Vendor
from app.models.monitoring import (
    MonitoringEvent, MonitoringScan,
    MonitoringType, EventSeverity, EventStatus
)
from app.schemas.monitoring import (
    MonitoringEventCreate, MonitoringEventUpdate, MonitoringEventResponse,
    MonitoringEventListResponse, MonitoringScanCreate, MonitoringScanResponse,
    MonitoringScanListResponse, TriggerScanRequest
)
from app.api.deps import get_current_active_user, Pagination
from app.services.risk_events import trigger_risk_recalculation

router = APIRouter()


@router.get("/events", response_model=MonitoringEventListResponse)
async def list_monitoring_events(
    pagination: Pagination = Depends(),
    vendor_id: Optional[UUID] = None,
    event_type: Optional[MonitoringType] = None,
    severity: Optional[EventSeverity] = None,
    status: Optional[EventStatus] = None,
    since: Optional[datetime] = Query(None, description="Events detected since this time"),
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """
    List all monitoring events for the organization.
    """
    query = select(MonitoringEvent).where(
        MonitoringEvent.organization_id == current_user.organization_id
    )

    if vendor_id:
        query = query.where(MonitoringEvent.vendor_id == vendor_id)
    if event_type:
        query = query.where(MonitoringEvent.event_type == event_type)
    if severity:
        query = query.where(MonitoringEvent.severity == severity)
    if status:
        query = query.where(MonitoringEvent.status == status)
    if since:
        query = query.where(MonitoringEvent.detected_at >= since)

    # Get total count
    count_query = select(func.count()).select_from(query.subquery())
    total_result = await db.execute(count_query)
    total = total_result.scalar()

    # Get paginated results
    query = query.order_by(MonitoringEvent.detected_at.desc())
    query = query.offset(pagination.offset).limit(pagination.limit)
    result = await db.execute(query)
    events = result.scalars().all()

    return MonitoringEventListResponse(
        items=events,
        total=total,
        page=pagination.page,
        page_size=pagination.page_size,
        total_pages=(total + pagination.page_size - 1) // pagination.page_size
    )


@router.post("/events", response_model=MonitoringEventResponse, status_code=status.HTTP_201_CREATED)
async def create_monitoring_event(
    event_data: MonitoringEventCreate,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Create a new monitoring event manually.
    """
    # Verify vendor exists
    result = await db.execute(
        select(Vendor).where(
            Vendor.id == event_data.vendor_id,
            Vendor.organization_id == current_user.organization_id
        )
    )
    if not result.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="Vendor not found")

    event = MonitoringEvent(
        **event_data.model_dump(),
        organization_id=current_user.organization_id,
        detected_at=datetime.utcnow()
    )

    db.add(event)
    await db.commit()
    await db.refresh(event)

    # Trigger risk score recalculation for the vendor
    await trigger_risk_recalculation(event.vendor_id, db)

    return event


@router.get("/events/{event_id}", response_model=MonitoringEventResponse)
async def get_monitoring_event(
    event_id: UUID,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Get a specific monitoring event by ID.
    """
    result = await db.execute(
        select(MonitoringEvent).where(
            MonitoringEvent.id == event_id,
            MonitoringEvent.organization_id == current_user.organization_id
        )
    )
    event = result.scalar_one_or_none()

    if not event:
        raise HTTPException(status_code=404, detail="Event not found")

    return event


@router.patch("/events/{event_id}", response_model=MonitoringEventResponse)
async def update_monitoring_event(
    event_id: UUID,
    event_data: MonitoringEventUpdate,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Update a monitoring event (status, resolution notes).
    """
    result = await db.execute(
        select(MonitoringEvent).where(
            MonitoringEvent.id == event_id,
            MonitoringEvent.organization_id == current_user.organization_id
        )
    )
    event = result.scalar_one_or_none()

    if not event:
        raise HTTPException(status_code=404, detail="Event not found")

    update_data = event_data.model_dump(exclude_unset=True)

    # Handle status transitions
    if "status" in update_data:
        new_status = update_data["status"]
        if new_status == EventStatus.ACKNOWLEDGED and not event.acknowledged_at:
            event.acknowledged_by = current_user.id
            event.acknowledged_at = datetime.utcnow()
        elif new_status == EventStatus.RESOLVED:
            event.resolved_by = current_user.id
            event.resolved_at = datetime.utcnow()

    for field, value in update_data.items():
        setattr(event, field, value)

    await db.commit()
    await db.refresh(event)

    return event


@router.post("/events/{event_id}/acknowledge")
async def acknowledge_event(
    event_id: UUID,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Acknowledge a monitoring event.
    """
    result = await db.execute(
        select(MonitoringEvent).where(
            MonitoringEvent.id == event_id,
            MonitoringEvent.organization_id == current_user.organization_id
        )
    )
    event = result.scalar_one_or_none()

    if not event:
        raise HTTPException(status_code=404, detail="Event not found")

    event.status = EventStatus.ACKNOWLEDGED
    event.acknowledged_by = current_user.id
    event.acknowledged_at = datetime.utcnow()

    await db.commit()

    return {"message": "Event acknowledged", "acknowledged_at": event.acknowledged_at}


@router.post("/events/{event_id}/resolve")
async def resolve_event(
    event_id: UUID,
    resolution_notes: Optional[str] = None,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Resolve a monitoring event.
    """
    result = await db.execute(
        select(MonitoringEvent).where(
            MonitoringEvent.id == event_id,
            MonitoringEvent.organization_id == current_user.organization_id
        )
    )
    event = result.scalar_one_or_none()

    if not event:
        raise HTTPException(status_code=404, detail="Event not found")

    event.status = EventStatus.RESOLVED
    event.resolved_by = current_user.id
    event.resolved_at = datetime.utcnow()
    if resolution_notes:
        event.resolution_notes = resolution_notes

    await db.commit()

    return {"message": "Event resolved", "resolved_at": event.resolved_at}


# Scans endpoints
@router.get("/scans", response_model=MonitoringScanListResponse)
async def list_monitoring_scans(
    pagination: Pagination = Depends(),
    vendor_id: Optional[UUID] = None,
    scan_type: Optional[MonitoringType] = None,
    status: Optional[str] = None,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """
    List all monitoring scans for the organization.
    """
    query = select(MonitoringScan).where(
        MonitoringScan.organization_id == current_user.organization_id
    )

    if vendor_id:
        query = query.where(MonitoringScan.vendor_id == vendor_id)
    if scan_type:
        query = query.where(MonitoringScan.scan_type == scan_type)
    if status:
        query = query.where(MonitoringScan.status == status)

    # Get total count
    count_query = select(func.count()).select_from(query.subquery())
    total_result = await db.execute(count_query)
    total = total_result.scalar()

    # Get paginated results
    query = query.order_by(MonitoringScan.created_at.desc())
    query = query.offset(pagination.offset).limit(pagination.limit)
    result = await db.execute(query)
    scans = result.scalars().all()

    return MonitoringScanListResponse(
        items=scans,
        total=total,
        page=pagination.page,
        page_size=pagination.page_size,
        total_pages=(total + pagination.page_size - 1) // pagination.page_size
    )


@router.post("/scans/trigger")
async def trigger_scan(
    scan_request: TriggerScanRequest,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Trigger monitoring scans for a vendor.

    Creates scan records and queues them for processing.
    """
    # Verify vendor exists
    result = await db.execute(
        select(Vendor).where(
            Vendor.id == scan_request.vendor_id,
            Vendor.organization_id == current_user.organization_id
        )
    )
    vendor = result.scalar_one_or_none()

    if not vendor:
        raise HTTPException(status_code=404, detail="Vendor not found")

    created_scans = []
    for scan_type in scan_request.scan_types:
        # Determine target based on scan type
        target = vendor.website or vendor.name

        scan = MonitoringScan(
            vendor_id=vendor.id,
            organization_id=current_user.organization_id,
            scan_type=scan_type,
            target=target,
            status="pending",
            scheduled_at=datetime.utcnow()
        )
        db.add(scan)
        created_scans.append({
            "scan_type": scan_type.value,
            "target": target,
            "status": "pending"
        })

    await db.commit()

    # In production, this would queue scans to Celery
    return {
        "message": f"Triggered {len(created_scans)} scan(s)",
        "vendor_id": str(vendor.id),
        "scans": created_scans
    }


@router.get("/scans/{scan_id}", response_model=MonitoringScanResponse)
async def get_monitoring_scan(
    scan_id: UUID,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Get a specific monitoring scan by ID.
    """
    result = await db.execute(
        select(MonitoringScan).where(
            MonitoringScan.id == scan_id,
            MonitoringScan.organization_id == current_user.organization_id
        )
    )
    scan = result.scalar_one_or_none()

    if not scan:
        raise HTTPException(status_code=404, detail="Scan not found")

    return scan


@router.get("/summary/alerts")
async def get_alert_summary(
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Get summary of active alerts/events.
    """
    # New events (unacknowledged)
    result = await db.execute(
        select(func.count(MonitoringEvent.id))
        .where(
            MonitoringEvent.organization_id == current_user.organization_id,
            MonitoringEvent.status == EventStatus.NEW
        )
    )
    new_count = result.scalar() or 0

    # Critical events
    result = await db.execute(
        select(func.count(MonitoringEvent.id))
        .where(
            MonitoringEvent.organization_id == current_user.organization_id,
            MonitoringEvent.severity == EventSeverity.CRITICAL,
            MonitoringEvent.status.not_in([EventStatus.RESOLVED, EventStatus.DISMISSED])
        )
    )
    critical_count = result.scalar() or 0

    # Events in last 24 hours
    yesterday = datetime.utcnow() - timedelta(hours=24)
    result = await db.execute(
        select(func.count(MonitoringEvent.id))
        .where(
            MonitoringEvent.organization_id == current_user.organization_id,
            MonitoringEvent.detected_at >= yesterday
        )
    )
    last_24h_count = result.scalar() or 0

    # Events in last 7 days
    last_week = datetime.utcnow() - timedelta(days=7)
    result = await db.execute(
        select(func.count(MonitoringEvent.id))
        .where(
            MonitoringEvent.organization_id == current_user.organization_id,
            MonitoringEvent.detected_at >= last_week
        )
    )
    last_7d_count = result.scalar() or 0

    # By severity
    result = await db.execute(
        select(MonitoringEvent.severity, func.count(MonitoringEvent.id))
        .where(
            MonitoringEvent.organization_id == current_user.organization_id,
            MonitoringEvent.status.not_in([EventStatus.RESOLVED, EventStatus.DISMISSED])
        )
        .group_by(MonitoringEvent.severity)
    )

    by_severity = {s.value: 0 for s in EventSeverity}
    for severity, count in result.all():
        by_severity[severity.value] = count

    return {
        "new_events": new_count,
        "critical_events": critical_count,
        "events_last_24h": last_24h_count,
        "events_last_7d": last_7d_count,
        "by_severity": by_severity
    }
