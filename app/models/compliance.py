"""Compliance models for certification and control tracking."""
import uuid
from datetime import datetime
from sqlalchemy import Column, String, DateTime, Boolean, Text, Integer, ForeignKey, Enum as SQLEnum, JSON
from sqlalchemy.orm import relationship
import enum

from app.database import Base, GUID


class ComplianceFramework(str, enum.Enum):
    """Compliance framework types."""
    SOC2_TYPE1 = "soc2_type1"
    SOC2_TYPE2 = "soc2_type2"
    ISO_27001 = "iso_27001"
    HIPAA = "hipaa"
    PCI_DSS = "pci_dss"
    GDPR = "gdpr"
    CCPA = "ccpa"
    NIST_CSF = "nist_csf"
    FedRAMP = "fedramp"
    OTHER = "other"


class CertificationStatus(str, enum.Enum):
    """Certification validity status."""
    VALID = "valid"
    EXPIRING_SOON = "expiring_soon"  # Within 90 days
    EXPIRED = "expired"
    PENDING = "pending"
    NOT_APPLICABLE = "not_applicable"


class ComplianceRecord(Base):
    """Vendor compliance certification records."""
    __tablename__ = "compliance_records"

    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    vendor_id = Column(GUID(), ForeignKey("vendors.id"), nullable=False)
    organization_id = Column(GUID(), ForeignKey("organizations.id"), nullable=False)

    # Framework
    framework = Column(SQLEnum(ComplianceFramework), nullable=False)
    framework_version = Column(String(50), nullable=True)

    # Status
    status = Column(SQLEnum(CertificationStatus), default=CertificationStatus.PENDING, nullable=False)

    # Certification Details
    certificate_number = Column(String(100), nullable=True)
    certifying_body = Column(String(255), nullable=True)
    scope = Column(Text, nullable=True)  # What's covered

    # Dates
    issue_date = Column(DateTime, nullable=True)
    expiration_date = Column(DateTime, nullable=True)
    last_audit_date = Column(DateTime, nullable=True)
    next_audit_date = Column(DateTime, nullable=True)

    # Documents
    certificate_url = Column(String(500), nullable=True)
    report_url = Column(String(500), nullable=True)

    # Additional Info
    notes = Column(Text, nullable=True)
    exceptions = Column(JSON, nullable=True)  # Any exceptions or findings

    # Alerts
    expiration_alert_sent = Column(Boolean, default=False, nullable=False)
    expiration_alert_90_days = Column(Boolean, default=False, nullable=False)
    expiration_alert_60_days = Column(Boolean, default=False, nullable=False)
    expiration_alert_30_days = Column(Boolean, default=False, nullable=False)

    # Verification
    verified_by = Column(GUID(), nullable=True)
    verified_at = Column(DateTime, nullable=True)

    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    # Relationships
    vendor = relationship("Vendor", back_populates="compliance_records")
    certifications = relationship("ComplianceCertification", back_populates="compliance_record", cascade="all, delete-orphan")

    def __repr__(self):
        return f"<ComplianceRecord {self.framework.value}>"


class ComplianceCertification(Base):
    """Control-level compliance mapping."""
    __tablename__ = "compliance_certifications"

    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    compliance_record_id = Column(GUID(), ForeignKey("compliance_records.id"), nullable=False)

    # Control Details
    control_id = Column(String(100), nullable=False)  # e.g., CC1.1, A.5.1
    control_name = Column(String(255), nullable=False)
    control_description = Column(Text, nullable=True)

    # Status
    is_compliant = Column(Boolean, default=False, nullable=False)
    evidence_provided = Column(Boolean, default=False, nullable=False)

    # Evidence
    evidence_description = Column(Text, nullable=True)
    evidence_urls = Column(JSON, nullable=True)

    # Assessment
    assessment_notes = Column(Text, nullable=True)
    gaps_identified = Column(Text, nullable=True)

    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    compliance_record = relationship("ComplianceRecord", back_populates="certifications")

    def __repr__(self):
        return f"<ComplianceCertification {self.control_id}>"
