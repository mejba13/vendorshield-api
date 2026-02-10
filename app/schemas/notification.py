"""Notification schemas for alerts and system notifications."""
from datetime import datetime
from typing import Optional, List
from uuid import UUID
from pydantic import BaseModel, Field

from app.models.notification import NotificationType, NotificationPriority


class NotificationCreate(BaseModel):
    """Schema for creating a notification."""
    notification_type: NotificationType
    priority: NotificationPriority = NotificationPriority.MEDIUM
    title: str = Field(..., min_length=1, max_length=255)
    message: str
    entity_type: Optional[str] = Field(None, max_length=100)
    entity_id: Optional[UUID] = None
    user_id: Optional[UUID] = None  # null = broadcast to all org users


class NotificationUpdate(BaseModel):
    """Schema for updating a notification."""
    is_read: Optional[bool] = None


class NotificationResponse(BaseModel):
    """Schema for notification response."""
    id: UUID
    organization_id: UUID
    user_id: Optional[UUID] = None
    notification_type: NotificationType
    priority: NotificationPriority
    title: str
    message: str
    entity_type: Optional[str] = None
    entity_id: Optional[UUID] = None
    is_read: bool
    read_at: Optional[datetime] = None
    email_sent: bool
    email_sent_at: Optional[datetime] = None
    created_at: datetime

    class Config:
        from_attributes = True


class NotificationListResponse(BaseModel):
    """Schema for paginated notification list response."""
    items: List[NotificationResponse]
    total: int
    page: int
    page_size: int
    total_pages: int
