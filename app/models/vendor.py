"""Vendor models for third-party risk management."""
import uuid
from datetime import datetime
from sqlalchemy import Column, String, DateTime, Boolean, Text, Integer, Float, ForeignKey, Enum as SQLEnum, JSON
from sqlalchemy.orm import relationship
import enum

from app.database import Base, GUID


class VendorStatus(str, enum.Enum):
    """Vendor lifecycle status."""
    PENDING = "pending"
    ACTIVE = "active"
    UNDER_REVIEW = "under_review"
    SUSPENDED = "suspended"
    OFFBOARDED = "offboarded"


class VendorCategory(str, enum.Enum):
    """Vendor categorization by type."""
    SAAS = "saas"
    INFRASTRUCTURE = "infrastructure"
    CONSULTING = "consulting"
    FINANCIAL = "financial"
    HR_PAYROLL = "hr_payroll"
    MARKETING = "marketing"
    LEGAL = "legal"
    IT_SERVICES = "it_services"
    DATA_ANALYTICS = "data_analytics"
    SECURITY = "security"
    OTHER = "other"


class CriticalityLevel(str, enum.Enum):
    """Vendor criticality rating."""
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class DataClassification(str, enum.Enum):
    """Data classification for vendor access."""
    PUBLIC = "public"
    INTERNAL = "internal"
    CONFIDENTIAL = "confidential"
    RESTRICTED = "restricted"


class Vendor(Base):
    """Vendor entity for third-party risk management."""
    __tablename__ = "vendors"

    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    organization_id = Column(GUID(), ForeignKey("organizations.id"), nullable=False)

    # Basic Info
    name = Column(String(255), nullable=False, index=True)
    legal_name = Column(String(255), nullable=True)
    description = Column(Text, nullable=True)
    website = Column(String(500), nullable=True)
    logo_url = Column(String(500), nullable=True)

    # Classification
    category = Column(SQLEnum(VendorCategory), default=VendorCategory.OTHER, nullable=False)
    criticality = Column(SQLEnum(CriticalityLevel), default=CriticalityLevel.MEDIUM, nullable=False)
    data_classification = Column(SQLEnum(DataClassification), default=DataClassification.INTERNAL, nullable=False)
    status = Column(SQLEnum(VendorStatus), default=VendorStatus.PENDING, nullable=False)

    # Risk Score (0-100)
    risk_score = Column(Float, default=50.0, nullable=False)
    risk_score_updated_at = Column(DateTime, nullable=True)

    # Business Details
    industry = Column(String(100), nullable=True)
    headquarters_country = Column(String(100), nullable=True)
    headquarters_city = Column(String(100), nullable=True)
    employee_count = Column(Integer, nullable=True)
    annual_revenue = Column(String(50), nullable=True)
    founded_year = Column(Integer, nullable=True)

    # Contract Details
    contract_start_date = Column(DateTime, nullable=True)
    contract_end_date = Column(DateTime, nullable=True)
    contract_value = Column(Float, nullable=True)

    # Integration Details
    sso_enabled = Column(Boolean, default=False, nullable=False)
    api_access = Column(Boolean, default=False, nullable=False)
    data_access_scope = Column(JSON, nullable=True)  # JSON list of data types accessed

    # Discovery
    discovered_via = Column(String(100), nullable=True)  # manual, okta, azure_ad, etc.
    discovery_date = Column(DateTime, nullable=True)

    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    # Relationships
    organization = relationship("Organization", back_populates="vendors")
    contacts = relationship("VendorContact", back_populates="vendor", cascade="all, delete-orphan")
    documents = relationship("VendorDocument", back_populates="vendor", cascade="all, delete-orphan")
    assessments = relationship("Assessment", back_populates="vendor", cascade="all, delete-orphan")
    risks = relationship("Risk", back_populates="vendor", cascade="all, delete-orphan")
    compliance_records = relationship("ComplianceRecord", back_populates="vendor", cascade="all, delete-orphan")
    monitoring_events = relationship("MonitoringEvent", back_populates="vendor", cascade="all, delete-orphan")

    def __repr__(self):
        return f"<Vendor {self.name}>"


class VendorContact(Base):
    """Contact information for vendor."""
    __tablename__ = "vendor_contacts"

    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    vendor_id = Column(GUID(), ForeignKey("vendors.id"), nullable=False)

    name = Column(String(200), nullable=False)
    email = Column(String(255), nullable=False)
    phone = Column(String(50), nullable=True)
    job_title = Column(String(100), nullable=True)
    is_primary = Column(Boolean, default=False, nullable=False)
    contact_type = Column(String(50), nullable=True)  # security, legal, business, technical

    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    vendor = relationship("Vendor", back_populates="contacts")

    def __repr__(self):
        return f"<VendorContact {self.name}>"


class VendorDocument(Base):
    """Document repository for vendor."""
    __tablename__ = "vendor_documents"

    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    vendor_id = Column(GUID(), ForeignKey("vendors.id"), nullable=False)

    name = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    document_type = Column(String(100), nullable=False)  # contract, soc2_report, iso_cert, etc.
    file_url = Column(String(500), nullable=False)
    file_size = Column(Integer, nullable=True)
    mime_type = Column(String(100), nullable=True)

    # Expiration tracking
    expires_at = Column(DateTime, nullable=True)

    uploaded_by = Column(GUID(), nullable=True)

    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    vendor = relationship("Vendor", back_populates="documents")

    def __repr__(self):
        return f"<VendorDocument {self.name}>"
