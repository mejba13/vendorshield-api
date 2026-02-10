"""Compliance schemas for certification tracking."""
from datetime import datetime
from typing import Optional, List, Any, Dict
from uuid import UUID
from pydantic import BaseModel, Field

from app.models.compliance import ComplianceFramework, CertificationStatus


class ComplianceCertificationBase(BaseModel):
    """Base compliance certification schema."""
    control_id: str = Field(..., min_length=1, max_length=100)
    control_name: str = Field(..., min_length=1, max_length=255)
    control_description: Optional[str] = None
    is_compliant: bool = False
    evidence_provided: bool = False
    evidence_description: Optional[str] = None
    evidence_urls: Optional[List[str]] = None
    assessment_notes: Optional[str] = None
    gaps_identified: Optional[str] = None


class ComplianceCertificationCreate(ComplianceCertificationBase):
    """Schema for creating a compliance certification."""
    pass


class ComplianceCertificationResponse(ComplianceCertificationBase):
    """Schema for compliance certification response."""
    id: UUID
    compliance_record_id: UUID
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class ComplianceRecordBase(BaseModel):
    """Base compliance record schema."""
    framework: ComplianceFramework
    framework_version: Optional[str] = Field(None, max_length=50)


class ComplianceRecordCreate(ComplianceRecordBase):
    """Schema for creating a compliance record."""
    vendor_id: UUID
    status: CertificationStatus = CertificationStatus.PENDING
    certificate_number: Optional[str] = Field(None, max_length=100)
    certifying_body: Optional[str] = Field(None, max_length=255)
    scope: Optional[str] = None
    issue_date: Optional[datetime] = None
    expiration_date: Optional[datetime] = None
    last_audit_date: Optional[datetime] = None
    next_audit_date: Optional[datetime] = None
    certificate_url: Optional[str] = Field(None, max_length=500)
    report_url: Optional[str] = Field(None, max_length=500)
    notes: Optional[str] = None
    exceptions: Optional[Dict[str, Any]] = None


class ComplianceRecordUpdate(BaseModel):
    """Schema for updating a compliance record."""
    status: Optional[CertificationStatus] = None
    certificate_number: Optional[str] = Field(None, max_length=100)
    certifying_body: Optional[str] = Field(None, max_length=255)
    scope: Optional[str] = None
    issue_date: Optional[datetime] = None
    expiration_date: Optional[datetime] = None
    last_audit_date: Optional[datetime] = None
    next_audit_date: Optional[datetime] = None
    certificate_url: Optional[str] = Field(None, max_length=500)
    report_url: Optional[str] = Field(None, max_length=500)
    notes: Optional[str] = None
    exceptions: Optional[Dict[str, Any]] = None


class ComplianceRecordResponse(ComplianceRecordBase):
    """Schema for compliance record response."""
    id: UUID
    vendor_id: UUID
    organization_id: UUID
    status: CertificationStatus
    certificate_number: Optional[str] = None
    certifying_body: Optional[str] = None
    scope: Optional[str] = None
    issue_date: Optional[datetime] = None
    expiration_date: Optional[datetime] = None
    last_audit_date: Optional[datetime] = None
    next_audit_date: Optional[datetime] = None
    certificate_url: Optional[str] = None
    report_url: Optional[str] = None
    notes: Optional[str] = None
    exceptions: Optional[Dict[str, Any]] = None
    expiration_alert_sent: bool
    verified_by: Optional[UUID] = None
    verified_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class ComplianceRecordDetailResponse(ComplianceRecordResponse):
    """Schema for compliance record response with nested certifications."""
    certifications: Optional[List[ComplianceCertificationResponse]] = None


class ComplianceRecordListResponse(BaseModel):
    """Schema for paginated compliance record list response."""
    items: List[ComplianceRecordResponse]
    total: int
    page: int
    page_size: int
    total_pages: int


class ComplianceSummary(BaseModel):
    """Schema for compliance summary."""
    total_records: int
    valid_count: int
    expiring_soon_count: int
    expired_count: int
    pending_count: int
    framework_coverage: Dict[str, bool]
