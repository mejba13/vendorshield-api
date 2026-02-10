"""Monitoring schemas for continuous surveillance."""
from datetime import datetime
from typing import Optional, List, Any, Dict
from uuid import UUID
from pydantic import BaseModel, Field

from app.models.monitoring import MonitoringType, EventSeverity, EventStatus


class MonitoringEventBase(BaseModel):
    """Base monitoring event schema."""
    event_type: MonitoringType
    title: str = Field(..., min_length=1, max_length=255)
    description: str
    severity: EventSeverity = EventSeverity.MEDIUM


class MonitoringEventCreate(MonitoringEventBase):
    """Schema for creating a monitoring event."""
    vendor_id: UUID
    scan_id: Optional[UUID] = None
    source_url: Optional[str] = Field(None, max_length=500)
    affected_asset: Optional[str] = Field(None, max_length=255)
    technical_details: Optional[Dict[str, Any]] = None


class MonitoringEventUpdate(BaseModel):
    """Schema for updating a monitoring event."""
    status: Optional[EventStatus] = None
    resolution_notes: Optional[str] = None


class MonitoringEventResponse(MonitoringEventBase):
    """Schema for monitoring event response."""
    id: UUID
    vendor_id: UUID
    organization_id: UUID
    scan_id: Optional[UUID] = None
    status: EventStatus
    source_url: Optional[str] = None
    affected_asset: Optional[str] = None
    technical_details: Optional[Dict[str, Any]] = None
    ai_analysis: Optional[Dict[str, Any]] = None
    ai_recommendations: Optional[str] = None
    risk_contribution: Optional[float] = None
    acknowledged_by: Optional[UUID] = None
    acknowledged_at: Optional[datetime] = None
    resolved_by: Optional[UUID] = None
    resolved_at: Optional[datetime] = None
    resolution_notes: Optional[str] = None
    notification_sent: bool
    notification_sent_at: Optional[datetime] = None
    detected_at: datetime
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class MonitoringEventListResponse(BaseModel):
    """Schema for paginated monitoring event list response."""
    items: List[MonitoringEventResponse]
    total: int
    page: int
    page_size: int
    total_pages: int


class MonitoringScanBase(BaseModel):
    """Base monitoring scan schema."""
    scan_type: MonitoringType
    target: str = Field(..., min_length=1, max_length=500)


class MonitoringScanCreate(MonitoringScanBase):
    """Schema for creating a monitoring scan."""
    vendor_id: UUID
    scheduled_at: Optional[datetime] = None
    is_scheduled: bool = False
    schedule_cron: Optional[str] = Field(None, max_length=100)


class MonitoringScanResponse(MonitoringScanBase):
    """Schema for monitoring scan response."""
    id: UUID
    vendor_id: UUID
    organization_id: UUID
    status: str
    findings_count: int
    critical_count: int
    high_count: int
    medium_count: int
    low_count: int
    scan_results: Optional[Dict[str, Any]] = None
    error_message: Optional[str] = None
    scheduled_at: Optional[datetime] = None
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    duration_seconds: Optional[int] = None
    is_scheduled: bool
    schedule_cron: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class MonitoringScanListResponse(BaseModel):
    """Schema for paginated monitoring scan list response."""
    items: List[MonitoringScanResponse]
    total: int
    page: int
    page_size: int
    total_pages: int


class TriggerScanRequest(BaseModel):
    """Schema for triggering a scan."""
    vendor_id: UUID
    scan_types: List[MonitoringType]
