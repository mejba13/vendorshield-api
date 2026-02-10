"""Risk models for vendor risk tracking."""
import uuid
from datetime import datetime
from sqlalchemy import Column, String, DateTime, Boolean, Text, Integer, Float, ForeignKey, Enum as SQLEnum, JSON
from sqlalchemy.orm import relationship
import enum

from app.database import Base, GUID


class RiskSeverity(str, enum.Enum):
    """Risk severity levels."""
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    INFO = "info"


class RiskStatus(str, enum.Enum):
    """Risk remediation status."""
    OPEN = "open"
    IN_PROGRESS = "in_progress"
    MITIGATED = "mitigated"
    ACCEPTED = "accepted"
    CLOSED = "closed"
    FALSE_POSITIVE = "false_positive"


class RiskCategory(str, enum.Enum):
    """Risk category classification."""
    SECURITY = "security"
    PRIVACY = "privacy"
    COMPLIANCE = "compliance"
    OPERATIONAL = "operational"
    FINANCIAL = "financial"
    REPUTATIONAL = "reputational"
    TECHNICAL = "technical"


class RiskSource(str, enum.Enum):
    """Source of risk identification."""
    ASSESSMENT = "assessment"
    MONITORING = "monitoring"
    THREAT_INTEL = "threat_intel"
    MANUAL = "manual"
    AI_ANALYSIS = "ai_analysis"
    EXTERNAL_SCAN = "external_scan"


class Risk(Base):
    """Risk findings associated with vendors."""
    __tablename__ = "risks"

    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    vendor_id = Column(GUID(), ForeignKey("vendors.id"), nullable=False)
    organization_id = Column(GUID(), ForeignKey("organizations.id"), nullable=False)
    assessment_id = Column(GUID(), ForeignKey("assessments.id"), nullable=True)

    # Risk Details
    title = Column(String(255), nullable=False)
    description = Column(Text, nullable=False)

    # Classification
    severity = Column(SQLEnum(RiskSeverity), default=RiskSeverity.MEDIUM, nullable=False)
    category = Column(SQLEnum(RiskCategory), default=RiskCategory.SECURITY, nullable=False)
    source = Column(SQLEnum(RiskSource), default=RiskSource.MANUAL, nullable=False)
    status = Column(SQLEnum(RiskStatus), default=RiskStatus.OPEN, nullable=False)

    # Scoring
    likelihood = Column(Integer, nullable=True)  # 1-5
    impact = Column(Integer, nullable=True)  # 1-5
    risk_score = Column(Float, nullable=True)  # Calculated score

    # AI Analysis
    ai_analysis = Column(JSON, nullable=True)
    ai_confidence = Column(Integer, nullable=True)  # 0-100
    ai_recommendations = Column(JSON, nullable=True)

    # Remediation
    remediation_plan = Column(Text, nullable=True)
    remediation_due_date = Column(DateTime, nullable=True)
    remediation_owner = Column(GUID(), nullable=True)

    # Evidence
    evidence = Column(JSON, nullable=True)  # Supporting evidence/links

    # Compliance mapping
    compliance_impact = Column(JSON, nullable=True)  # Affected frameworks

    # Tracking
    identified_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    resolved_at = Column(DateTime, nullable=True)

    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    # Relationships
    vendor = relationship("Vendor", back_populates="risks")
    assessment = relationship("Assessment", back_populates="risks")
    factors = relationship("RiskFactor", back_populates="risk", cascade="all, delete-orphan")

    def __repr__(self):
        return f"<Risk {self.title}>"


class RiskFactor(Base):
    """Contributing factors to a risk."""
    __tablename__ = "risk_factors"

    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    risk_id = Column(GUID(), ForeignKey("risks.id"), nullable=False)

    name = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    weight = Column(Float, default=1.0, nullable=False)  # Contribution weight
    score = Column(Float, nullable=True)

    # Source data
    source_type = Column(String(100), nullable=True)
    source_data = Column(JSON, nullable=True)

    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    risk = relationship("Risk", back_populates="factors")

    def __repr__(self):
        return f"<RiskFactor {self.name}>"
