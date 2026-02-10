"""Risk schemas for vendor risk management."""
from datetime import datetime
from typing import Optional, List, Any, Dict
from uuid import UUID
from pydantic import BaseModel, Field

from app.models.risk import RiskSeverity, RiskStatus, RiskCategory, RiskSource


class RiskFactorBase(BaseModel):
    """Base risk factor schema."""
    name: str = Field(..., min_length=1, max_length=255)
    description: Optional[str] = None
    weight: float = 1.0
    score: Optional[float] = None
    source_type: Optional[str] = Field(None, max_length=100)
    source_data: Optional[Dict[str, Any]] = None


class RiskFactorCreate(RiskFactorBase):
    """Schema for creating a risk factor."""
    pass


class RiskFactorResponse(RiskFactorBase):
    """Schema for risk factor response."""
    id: UUID
    risk_id: UUID
    created_at: datetime

    class Config:
        from_attributes = True


class RiskBase(BaseModel):
    """Base risk schema."""
    title: str = Field(..., min_length=1, max_length=255)
    description: str
    severity: RiskSeverity = RiskSeverity.MEDIUM
    category: RiskCategory = RiskCategory.SECURITY
    source: RiskSource = RiskSource.MANUAL


class RiskCreate(RiskBase):
    """Schema for creating a risk."""
    vendor_id: UUID
    assessment_id: Optional[UUID] = None
    status: RiskStatus = RiskStatus.OPEN
    likelihood: Optional[int] = Field(None, ge=1, le=5)
    impact: Optional[int] = Field(None, ge=1, le=5)
    remediation_plan: Optional[str] = None
    remediation_due_date: Optional[datetime] = None
    remediation_owner: Optional[UUID] = None
    evidence: Optional[Dict[str, Any]] = None
    compliance_impact: Optional[List[str]] = None


class RiskUpdate(BaseModel):
    """Schema for updating a risk."""
    title: Optional[str] = Field(None, max_length=255)
    description: Optional[str] = None
    severity: Optional[RiskSeverity] = None
    category: Optional[RiskCategory] = None
    status: Optional[RiskStatus] = None
    likelihood: Optional[int] = Field(None, ge=1, le=5)
    impact: Optional[int] = Field(None, ge=1, le=5)
    remediation_plan: Optional[str] = None
    remediation_due_date: Optional[datetime] = None
    remediation_owner: Optional[UUID] = None
    evidence: Optional[Dict[str, Any]] = None
    compliance_impact: Optional[List[str]] = None


class RiskResponse(RiskBase):
    """Schema for risk response."""
    id: UUID
    vendor_id: UUID
    organization_id: UUID
    assessment_id: Optional[UUID] = None
    status: RiskStatus
    likelihood: Optional[int] = None
    impact: Optional[int] = None
    risk_score: Optional[float] = None
    ai_analysis: Optional[Dict[str, Any]] = None
    ai_confidence: Optional[int] = None
    ai_recommendations: Optional[List[str]] = None
    remediation_plan: Optional[str] = None
    remediation_due_date: Optional[datetime] = None
    remediation_owner: Optional[UUID] = None
    evidence: Optional[Dict[str, Any]] = None
    compliance_impact: Optional[List[str]] = None
    identified_at: datetime
    resolved_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class RiskDetailResponse(RiskResponse):
    """Schema for risk response with nested factors."""
    factors: Optional[List[RiskFactorResponse]] = None


class RiskListResponse(BaseModel):
    """Schema for paginated risk list response."""
    items: List[RiskResponse]
    total: int
    page: int
    page_size: int
    total_pages: int


class RiskScoreRequest(BaseModel):
    """Schema for AI risk score calculation request."""
    vendor_id: UUID
    recalculate: bool = False


class RiskScoreResponse(BaseModel):
    """Schema for risk score response."""
    vendor_id: UUID
    risk_score: float
    severity: str
    factors: List[Dict[str, Any]]
    explanation: str
    recommendations: List[str]
    calculated_at: datetime
