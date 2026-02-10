"""Notification API routes for user alerts and system notifications."""
from datetime import datetime
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select, func, or_, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.user import User
from app.models.notification import Notification, NotificationType, NotificationPriority
from app.schemas.notification import (
    NotificationCreate, NotificationUpdate, NotificationResponse,
    NotificationListResponse
)
from app.api.deps import get_current_active_user, Pagination

router = APIRouter()


def _user_notification_filter(query, user: User):
    """Apply standard notification filter: user-specific + org-wide (user_id is null)."""
    return query.where(
        Notification.organization_id == user.organization_id,
        or_(
            Notification.user_id == user.id,
            Notification.user_id.is_(None)
        )
    )


@router.get("/unread-count")
async def get_unread_count(
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Get the count of unread notifications for the current user.
    """
    query = select(func.count(Notification.id)).where(
        Notification.organization_id == current_user.organization_id,
        or_(
            Notification.user_id == current_user.id,
            Notification.user_id.is_(None)
        ),
        Notification.is_read == False
    )
    result = await db.execute(query)
    count = result.scalar() or 0

    return {"unread_count": count}


@router.get("", response_model=NotificationListResponse)
async def list_notifications(
    pagination: Pagination = Depends(),
    is_read: Optional[bool] = None,
    notification_type: Optional[NotificationType] = None,
    priority: Optional[NotificationPriority] = None,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """
    List notifications for the current user.

    Returns user-specific notifications and org-wide broadcasts (where user_id is null).
    Supports filtering by read status, notification type, and priority.
    """
    query = select(Notification).where(
        Notification.organization_id == current_user.organization_id,
        or_(
            Notification.user_id == current_user.id,
            Notification.user_id.is_(None)
        )
    )

    if is_read is not None:
        query = query.where(Notification.is_read == is_read)
    if notification_type:
        query = query.where(Notification.notification_type == notification_type)
    if priority:
        query = query.where(Notification.priority == priority)

    # Get total count
    count_query = select(func.count()).select_from(query.subquery())
    total_result = await db.execute(count_query)
    total = total_result.scalar()

    # Get paginated results
    query = query.order_by(Notification.created_at.desc())
    query = query.offset(pagination.offset).limit(pagination.limit)
    result = await db.execute(query)
    notifications = result.scalars().all()

    return NotificationListResponse(
        items=notifications,
        total=total,
        page=pagination.page,
        page_size=pagination.page_size,
        total_pages=(total + pagination.page_size - 1) // pagination.page_size
    )


@router.get("/{notification_id}", response_model=NotificationResponse)
async def get_notification(
    notification_id: UUID,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Get a specific notification by ID.
    """
    query = select(Notification).where(
        Notification.id == notification_id,
        Notification.organization_id == current_user.organization_id,
        or_(
            Notification.user_id == current_user.id,
            Notification.user_id.is_(None)
        )
    )
    result = await db.execute(query)
    notification = result.scalar_one_or_none()

    if not notification:
        raise HTTPException(status_code=404, detail="Notification not found")

    return notification


@router.patch("/{notification_id}/read", response_model=NotificationResponse)
async def mark_as_read(
    notification_id: UUID,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Mark a notification as read.
    """
    query = select(Notification).where(
        Notification.id == notification_id,
        Notification.organization_id == current_user.organization_id,
        or_(
            Notification.user_id == current_user.id,
            Notification.user_id.is_(None)
        )
    )
    result = await db.execute(query)
    notification = result.scalar_one_or_none()

    if not notification:
        raise HTTPException(status_code=404, detail="Notification not found")

    notification.is_read = True
    notification.read_at = datetime.utcnow()

    await db.commit()
    await db.refresh(notification)

    return notification


@router.post("/read-all")
async def mark_all_as_read(
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Mark all unread notifications as read for the current user.
    """
    now = datetime.utcnow()

    stmt = (
        update(Notification)
        .where(
            Notification.organization_id == current_user.organization_id,
            or_(
                Notification.user_id == current_user.id,
                Notification.user_id.is_(None)
            ),
            Notification.is_read == False
        )
        .values(is_read=True, read_at=now)
    )
    result = await db.execute(stmt)
    await db.commit()

    return {
        "message": "All notifications marked as read",
        "updated_count": result.rowcount
    }


@router.delete("/{notification_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_notification(
    notification_id: UUID,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Delete a notification.
    """
    query = select(Notification).where(
        Notification.id == notification_id,
        Notification.organization_id == current_user.organization_id,
        or_(
            Notification.user_id == current_user.id,
            Notification.user_id.is_(None)
        )
    )
    result = await db.execute(query)
    notification = result.scalar_one_or_none()

    if not notification:
        raise HTTPException(status_code=404, detail="Notification not found")

    await db.delete(notification)
    await db.commit()
