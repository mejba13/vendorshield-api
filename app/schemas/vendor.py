"""Vendor schemas for third-party management."""
from datetime import datetime
from typing import Optional, List, Any, Dict
from uuid import UUID
from pydantic import BaseModel, Field, HttpUrl

from app.models.vendor import VendorStatus, VendorCategory, CriticalityLevel, DataClassification


class VendorContactBase(BaseModel):
    """Base vendor contact schema."""
    name: str = Field(..., min_length=1, max_length=200)
    email: str = Field(..., max_length=255)
    phone: Optional[str] = Field(None, max_length=50)
    job_title: Optional[str] = Field(None, max_length=100)
    is_primary: bool = False
    contact_type: Optional[str] = Field(None, max_length=50)


class VendorContactCreate(VendorContactBase):
    """Schema for creating a vendor contact."""
    pass


class VendorContactResponse(VendorContactBase):
    """Schema for vendor contact response."""
    id: UUID
    vendor_id: UUID
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class VendorDocumentBase(BaseModel):
    """Base vendor document schema."""
    name: str = Field(..., min_length=1, max_length=255)
    description: Optional[str] = None
    document_type: str = Field(..., max_length=100)


class VendorDocumentCreate(VendorDocumentBase):
    """Schema for creating a vendor document."""
    file_url: str = Field(..., max_length=500)
    file_size: Optional[int] = None
    mime_type: Optional[str] = Field(None, max_length=100)
    expires_at: Optional[datetime] = None


class VendorDocumentResponse(VendorDocumentBase):
    """Schema for vendor document response."""
    id: UUID
    vendor_id: UUID
    file_url: str
    file_size: Optional[int] = None
    mime_type: Optional[str] = None
    expires_at: Optional[datetime] = None
    uploaded_by: Optional[UUID] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class VendorBase(BaseModel):
    """Base vendor schema."""
    name: str = Field(..., min_length=1, max_length=255)
    legal_name: Optional[str] = Field(None, max_length=255)
    description: Optional[str] = None
    website: Optional[str] = Field(None, max_length=500)
    category: VendorCategory = VendorCategory.OTHER
    criticality: CriticalityLevel = CriticalityLevel.MEDIUM
    data_classification: DataClassification = DataClassification.INTERNAL


class VendorCreate(VendorBase):
    """Schema for creating a new vendor."""
    logo_url: Optional[str] = Field(None, max_length=500)
    status: VendorStatus = VendorStatus.PENDING
    industry: Optional[str] = Field(None, max_length=100)
    headquarters_country: Optional[str] = Field(None, max_length=100)
    headquarters_city: Optional[str] = Field(None, max_length=100)
    employee_count: Optional[int] = None
    annual_revenue: Optional[str] = Field(None, max_length=50)
    founded_year: Optional[int] = None
    contract_start_date: Optional[datetime] = None
    contract_end_date: Optional[datetime] = None
    contract_value: Optional[float] = None
    sso_enabled: bool = False
    api_access: bool = False
    data_access_scope: Optional[List[str]] = None
    discovered_via: Optional[str] = Field(None, max_length=100)


class VendorUpdate(BaseModel):
    """Schema for updating a vendor."""
    name: Optional[str] = Field(None, max_length=255)
    legal_name: Optional[str] = Field(None, max_length=255)
    description: Optional[str] = None
    website: Optional[str] = Field(None, max_length=500)
    logo_url: Optional[str] = Field(None, max_length=500)
    category: Optional[VendorCategory] = None
    criticality: Optional[CriticalityLevel] = None
    data_classification: Optional[DataClassification] = None
    status: Optional[VendorStatus] = None
    industry: Optional[str] = Field(None, max_length=100)
    headquarters_country: Optional[str] = Field(None, max_length=100)
    headquarters_city: Optional[str] = Field(None, max_length=100)
    employee_count: Optional[int] = None
    annual_revenue: Optional[str] = Field(None, max_length=50)
    founded_year: Optional[int] = None
    contract_start_date: Optional[datetime] = None
    contract_end_date: Optional[datetime] = None
    contract_value: Optional[float] = None
    sso_enabled: Optional[bool] = None
    api_access: Optional[bool] = None
    data_access_scope: Optional[List[str]] = None


class VendorResponse(VendorBase):
    """Schema for vendor response."""
    id: UUID
    organization_id: UUID
    logo_url: Optional[str] = None
    status: VendorStatus
    risk_score: float
    risk_score_updated_at: Optional[datetime] = None
    industry: Optional[str] = None
    headquarters_country: Optional[str] = None
    headquarters_city: Optional[str] = None
    employee_count: Optional[int] = None
    annual_revenue: Optional[str] = None
    founded_year: Optional[int] = None
    contract_start_date: Optional[datetime] = None
    contract_end_date: Optional[datetime] = None
    contract_value: Optional[float] = None
    sso_enabled: bool
    api_access: bool
    data_access_scope: Optional[List[str]] = None
    discovered_via: Optional[str] = None
    discovery_date: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class VendorDetailResponse(VendorResponse):
    """Schema for vendor response with nested relationships."""
    contacts: Optional[List[VendorContactResponse]] = None
    documents: Optional[List[VendorDocumentResponse]] = None


class VendorListResponse(BaseModel):
    """Schema for paginated vendor list response."""
    items: List[VendorResponse]
    total: int
    page: int
    page_size: int
    total_pages: int


class VendorImport(BaseModel):
    """Schema for CSV vendor import."""
    name: str
    website: Optional[str] = None
    category: Optional[str] = None
    criticality: Optional[str] = None
    description: Optional[str] = None
    contact_email: Optional[str] = None
    contact_name: Optional[str] = None
