"""Notification models for user alerts and system notifications."""
import uuid
from datetime import datetime
from sqlalchemy import Column, String, DateTime, Boolean, Text, ForeignKey, Enum as SQLEnum
from sqlalchemy.orm import relationship
import enum

from app.database import Base, GUID


class NotificationType(str, enum.Enum):
    """Type of notification."""
    ASSESSMENT_SENT = "assessment_sent"
    ASSESSMENT_COMPLETED = "assessment_completed"
    RISK_IDENTIFIED = "risk_identified"
    RISK_RESOLVED = "risk_resolved"
    COMPLIANCE_EXPIRING = "compliance_expiring"
    COMPLIANCE_EXPIRED = "compliance_expired"
    MONITORING_ALERT = "monitoring_alert"
    SYSTEM = "system"


class NotificationPriority(str, enum.Enum):
    """Notification priority level."""
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class Notification(Base):
    """User and organization notifications."""
    __tablename__ = "notifications"

    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    organization_id = Column(GUID(), ForeignKey("organizations.id"), nullable=False)
    user_id = Column(GUID(), ForeignKey("users.id"), nullable=True)  # null = all org users

    # Notification Details
    notification_type = Column(SQLEnum(NotificationType), nullable=False)
    priority = Column(SQLEnum(NotificationPriority), default=NotificationPriority.MEDIUM, nullable=False)
    title = Column(String(255), nullable=False)
    message = Column(Text, nullable=False)

    # Related Entity
    entity_type = Column(String(100), nullable=True)  # vendor, assessment, risk, etc.
    entity_id = Column(GUID(), nullable=True)  # ID of related entity

    # Read Status
    is_read = Column(Boolean, default=False, nullable=False)
    read_at = Column(DateTime, nullable=True)

    # Email Delivery
    email_sent = Column(Boolean, default=False, nullable=False)
    email_sent_at = Column(DateTime, nullable=True)

    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    # Relationships
    organization = relationship("Organization")
    user = relationship("User")

    def __repr__(self):
        return f"<Notification {self.title}>"
