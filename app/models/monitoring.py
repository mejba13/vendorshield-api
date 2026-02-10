"""Monitoring models for continuous vendor surveillance."""
import uuid
from datetime import datetime
from sqlalchemy import Column, String, DateTime, Boolean, Text, Integer, Float, ForeignKey, Enum as SQLEnum, JSON
from sqlalchemy.orm import relationship
import enum

from app.database import Base, GUID


class MonitoringType(str, enum.Enum):
    """Type of monitoring scan."""
    SSL_CERTIFICATE = "ssl_certificate"
    DNS_CONFIGURATION = "dns_configuration"
    WEB_VULNERABILITY = "web_vulnerability"
    EMAIL_SECURITY = "email_security"
    DATA_BREACH = "data_breach"
    DARK_WEB = "dark_web"
    NEWS_MEDIA = "news_media"
    CVE_MONITORING = "cve_monitoring"
    DOMAIN_EXPIRY = "domain_expiry"


class EventSeverity(str, enum.Enum):
    """Monitoring event severity."""
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    INFO = "info"


class EventStatus(str, enum.Enum):
    """Monitoring event status."""
    NEW = "new"
    ACKNOWLEDGED = "acknowledged"
    INVESTIGATING = "investigating"
    RESOLVED = "resolved"
    DISMISSED = "dismissed"


class MonitoringEvent(Base):
    """Events detected through continuous monitoring."""
    __tablename__ = "monitoring_events"

    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    vendor_id = Column(GUID(), ForeignKey("vendors.id"), nullable=False)
    organization_id = Column(GUID(), ForeignKey("organizations.id"), nullable=False)
    scan_id = Column(GUID(), ForeignKey("monitoring_scans.id"), nullable=True)

    # Event Details
    event_type = Column(SQLEnum(MonitoringType), nullable=False)
    title = Column(String(255), nullable=False)
    description = Column(Text, nullable=False)

    # Classification
    severity = Column(SQLEnum(EventSeverity), default=EventSeverity.MEDIUM, nullable=False)
    status = Column(SQLEnum(EventStatus), default=EventStatus.NEW, nullable=False)

    # Technical Details
    source_url = Column(String(500), nullable=True)
    affected_asset = Column(String(255), nullable=True)  # Domain, IP, etc.
    technical_details = Column(JSON, nullable=True)

    # AI Analysis
    ai_analysis = Column(JSON, nullable=True)
    ai_recommendations = Column(Text, nullable=True)
    risk_contribution = Column(Float, nullable=True)  # Impact on risk score

    # Response
    acknowledged_by = Column(GUID(), nullable=True)
    acknowledged_at = Column(DateTime, nullable=True)
    resolved_by = Column(GUID(), nullable=True)
    resolved_at = Column(DateTime, nullable=True)
    resolution_notes = Column(Text, nullable=True)

    # Notification
    notification_sent = Column(Boolean, default=False, nullable=False)
    notification_sent_at = Column(DateTime, nullable=True)

    detected_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    # Relationships
    vendor = relationship("Vendor", back_populates="monitoring_events")
    scan = relationship("MonitoringScan", back_populates="events")

    def __repr__(self):
        return f"<MonitoringEvent {self.title}>"


class MonitoringScan(Base):
    """Scheduled or on-demand monitoring scans."""
    __tablename__ = "monitoring_scans"

    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    vendor_id = Column(GUID(), ForeignKey("vendors.id"), nullable=False)
    organization_id = Column(GUID(), ForeignKey("organizations.id"), nullable=False)

    # Scan Configuration
    scan_type = Column(SQLEnum(MonitoringType), nullable=False)
    target = Column(String(500), nullable=False)  # URL, domain, IP, etc.

    # Status
    status = Column(String(50), default="pending", nullable=False)  # pending, running, completed, failed

    # Results
    findings_count = Column(Integer, default=0, nullable=False)
    critical_count = Column(Integer, default=0, nullable=False)
    high_count = Column(Integer, default=0, nullable=False)
    medium_count = Column(Integer, default=0, nullable=False)
    low_count = Column(Integer, default=0, nullable=False)

    # Scan Details
    scan_results = Column(JSON, nullable=True)
    error_message = Column(Text, nullable=True)

    # Timing
    scheduled_at = Column(DateTime, nullable=True)
    started_at = Column(DateTime, nullable=True)
    completed_at = Column(DateTime, nullable=True)
    duration_seconds = Column(Integer, nullable=True)

    # Scheduling
    is_scheduled = Column(Boolean, default=False, nullable=False)
    schedule_cron = Column(String(100), nullable=True)

    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    # Relationships
    events = relationship("MonitoringEvent", back_populates="scan")

    def __repr__(self):
        return f"<MonitoringScan {self.scan_type.value}>"
