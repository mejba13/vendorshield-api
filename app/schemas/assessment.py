"""Assessment schemas for vendor evaluation."""
from datetime import datetime
from typing import Optional, List, Any, Dict
from uuid import UUID
from pydantic import BaseModel, Field

from app.models.assessment import AssessmentStatus, AssessmentType, QuestionnaireTemplate


class AssessmentQuestionBase(BaseModel):
    """Base assessment question schema."""
    question_number: int
    section: Optional[str] = Field(None, max_length=100)
    category: Optional[str] = Field(None, max_length=100)
    question_text: str
    help_text: Optional[str] = None
    question_type: str = "text"
    options: Optional[List[str]] = None
    weight: int = 1
    max_score: int = 10
    is_required: bool = True
    requires_evidence: bool = False
    compliance_frameworks: Optional[List[str]] = None


class AssessmentQuestionCreate(AssessmentQuestionBase):
    """Schema for creating an assessment question."""
    pass


class AssessmentQuestionResponse(AssessmentQuestionBase):
    """Schema for assessment question response."""
    id: UUID
    assessment_id: UUID
    created_at: datetime

    class Config:
        from_attributes = True


class AssessmentResponseBase(BaseModel):
    """Base assessment response schema."""
    response_text: Optional[str] = None
    response_value: Optional[Dict[str, Any]] = None
    evidence_files: Optional[List[str]] = None


class AssessmentResponseCreate(AssessmentResponseBase):
    """Schema for creating an assessment response."""
    question_id: UUID


class AssessmentResponseUpdate(BaseModel):
    """Schema for updating an assessment response."""
    response_text: Optional[str] = None
    response_value: Optional[Dict[str, Any]] = None
    evidence_files: Optional[List[str]] = None
    score: Optional[int] = None
    reviewer_notes: Optional[str] = None


class AssessmentResponseResponse(AssessmentResponseBase):
    """Schema for assessment response response."""
    id: UUID
    assessment_id: UUID
    question_id: UUID
    ai_suggested_response: Optional[str] = None
    ai_confidence_score: Optional[int] = None
    used_ai_suggestion: bool
    score: Optional[int] = None
    reviewer_notes: Optional[str] = None
    responded_by: Optional[str] = None
    responded_at: Optional[datetime] = None
    reviewed_by: Optional[UUID] = None
    reviewed_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class AssessmentBase(BaseModel):
    """Base assessment schema."""
    name: str = Field(..., min_length=1, max_length=255)
    description: Optional[str] = None
    assessment_type: AssessmentType = AssessmentType.INITIAL
    template: QuestionnaireTemplate = QuestionnaireTemplate.VENDORSHIELD_STANDARD


class AssessmentCreate(AssessmentBase):
    """Schema for creating an assessment."""
    vendor_id: UUID
    due_date: Optional[datetime] = None
    assigned_to: Optional[UUID] = None


class AssessmentUpdate(BaseModel):
    """Schema for updating an assessment."""
    name: Optional[str] = Field(None, max_length=255)
    description: Optional[str] = None
    status: Optional[AssessmentStatus] = None
    due_date: Optional[datetime] = None
    assigned_to: Optional[UUID] = None
    score: Optional[int] = None


class AssessmentResponse(AssessmentBase):
    """Schema for assessment response."""
    id: UUID
    vendor_id: UUID
    organization_id: UUID
    status: AssessmentStatus
    total_questions: int
    answered_questions: int
    completion_percentage: int
    score: Optional[int] = None
    ai_score: Optional[int] = None
    ai_analysis: Optional[Dict[str, Any]] = None
    assigned_to: Optional[UUID] = None
    requested_by: Optional[UUID] = None
    due_date: Optional[datetime] = None
    sent_at: Optional[datetime] = None
    submitted_at: Optional[datetime] = None
    reviewed_at: Optional[datetime] = None
    vendor_access_token: Optional[str] = None
    vendor_access_expires_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class AssessmentDetailResponse(AssessmentResponse):
    """Schema for assessment response with nested questions and responses."""
    questions: Optional[List[AssessmentQuestionResponse]] = None
    responses: Optional[List[AssessmentResponseResponse]] = None


class AssessmentListResponse(BaseModel):
    """Schema for paginated assessment list response."""
    items: List[AssessmentResponse]
    total: int
    page: int
    page_size: int
    total_pages: int


class AssessmentSendRequest(BaseModel):
    """Schema for sending assessment to vendor."""
    vendor_contact_email: str
    message: Optional[str] = None
    expires_in_days: int = 30


class AIAutoFillRequest(BaseModel):
    """Schema for AI auto-fill request."""
    question_ids: Optional[List[UUID]] = None  # If None, auto-fill all
