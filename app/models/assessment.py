"""Assessment models for vendor risk evaluation."""
import uuid
from datetime import datetime
from sqlalchemy import Column, String, DateTime, Boolean, Text, Integer, ForeignKey, Enum as SQLEnum, JSON
from sqlalchemy.orm import relationship
import enum

from app.database import Base, GUID


class AssessmentStatus(str, enum.Enum):
    """Assessment workflow status."""
    DRAFT = "draft"
    SENT = "sent"
    IN_PROGRESS = "in_progress"
    SUBMITTED = "submitted"
    UNDER_REVIEW = "under_review"
    APPROVED = "approved"
    REJECTED = "rejected"
    EXPIRED = "expired"


class AssessmentType(str, enum.Enum):
    """Type of assessment questionnaire."""
    INITIAL = "initial"
    ANNUAL_REVIEW = "annual_review"
    INCIDENT_RESPONSE = "incident_response"
    CONTRACT_RENEWAL = "contract_renewal"
    AD_HOC = "ad_hoc"


class QuestionnaireTemplate(str, enum.Enum):
    """Pre-built questionnaire templates."""
    SIG_LITE = "sig_lite"
    SIG_CORE = "sig_core"
    CAIQ = "caiq"
    CUSTOM = "custom"
    VENDORSHIELD_STANDARD = "vendorshield_standard"


class Assessment(Base):
    """Assessment questionnaire for vendor evaluation."""
    __tablename__ = "assessments"

    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    vendor_id = Column(GUID(), ForeignKey("vendors.id"), nullable=False)
    organization_id = Column(GUID(), ForeignKey("organizations.id"), nullable=False)

    # Assessment Details
    name = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    assessment_type = Column(SQLEnum(AssessmentType), default=AssessmentType.INITIAL, nullable=False)
    template = Column(SQLEnum(QuestionnaireTemplate), default=QuestionnaireTemplate.VENDORSHIELD_STANDARD, nullable=False)

    # Status
    status = Column(SQLEnum(AssessmentStatus), default=AssessmentStatus.DRAFT, nullable=False)

    # Progress
    total_questions = Column(Integer, default=0, nullable=False)
    answered_questions = Column(Integer, default=0, nullable=False)
    completion_percentage = Column(Integer, default=0, nullable=False)

    # Scoring
    score = Column(Integer, nullable=True)  # 0-100
    ai_score = Column(Integer, nullable=True)  # AI-generated score
    ai_analysis = Column(JSON, nullable=True)  # AI analysis results

    # Workflow
    assigned_to = Column(GUID(), nullable=True)  # Assigned reviewer
    requested_by = Column(GUID(), nullable=True)  # User who initiated

    # Dates
    due_date = Column(DateTime, nullable=True)
    sent_at = Column(DateTime, nullable=True)
    submitted_at = Column(DateTime, nullable=True)
    reviewed_at = Column(DateTime, nullable=True)

    # Vendor portal access
    vendor_access_token = Column(String(255), nullable=True, unique=True)
    vendor_access_expires_at = Column(DateTime, nullable=True)

    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    # Relationships
    vendor = relationship("Vendor", back_populates="assessments")
    questions = relationship("AssessmentQuestion", back_populates="assessment", cascade="all, delete-orphan")
    responses = relationship("AssessmentResponse", back_populates="assessment", cascade="all, delete-orphan")
    risks = relationship("Risk", back_populates="assessment")

    def __repr__(self):
        return f"<Assessment {self.name}>"


class AssessmentQuestion(Base):
    """Individual questions in an assessment."""
    __tablename__ = "assessment_questions"

    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    assessment_id = Column(GUID(), ForeignKey("assessments.id"), nullable=False)

    # Question Details
    question_number = Column(Integer, nullable=False)
    section = Column(String(100), nullable=True)  # Security, Privacy, etc.
    category = Column(String(100), nullable=True)  # Sub-category
    question_text = Column(Text, nullable=False)
    help_text = Column(Text, nullable=True)

    # Question Type
    question_type = Column(String(50), default="text", nullable=False)  # text, boolean, single_choice, multi_choice, file
    options = Column(JSON, nullable=True)  # For choice questions

    # Scoring
    weight = Column(Integer, default=1, nullable=False)  # Importance weight
    max_score = Column(Integer, default=10, nullable=False)

    # Requirements
    is_required = Column(Boolean, default=True, nullable=False)
    requires_evidence = Column(Boolean, default=False, nullable=False)

    # Compliance mapping
    compliance_frameworks = Column(JSON, nullable=True)  # Maps to SOC2, ISO, etc.

    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    assessment = relationship("Assessment", back_populates="questions")
    response = relationship("AssessmentResponse", back_populates="question", uselist=False)

    def __repr__(self):
        return f"<AssessmentQuestion {self.question_number}>"


class AssessmentResponse(Base):
    """Vendor responses to assessment questions."""
    __tablename__ = "assessment_responses"

    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    assessment_id = Column(GUID(), ForeignKey("assessments.id"), nullable=False)
    question_id = Column(GUID(), ForeignKey("assessment_questions.id"), nullable=False)

    # Response
    response_text = Column(Text, nullable=True)
    response_value = Column(JSON, nullable=True)  # For structured responses

    # Evidence
    evidence_files = Column(JSON, nullable=True)  # List of file URLs

    # AI Features
    ai_suggested_response = Column(Text, nullable=True)  # AI auto-fill suggestion
    ai_confidence_score = Column(Integer, nullable=True)  # 0-100
    used_ai_suggestion = Column(Boolean, default=False, nullable=False)

    # Scoring
    score = Column(Integer, nullable=True)
    reviewer_notes = Column(Text, nullable=True)

    # Tracking
    responded_by = Column(String(255), nullable=True)  # Email of responder
    responded_at = Column(DateTime, nullable=True)
    reviewed_by = Column(GUID(), nullable=True)
    reviewed_at = Column(DateTime, nullable=True)

    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    assessment = relationship("Assessment", back_populates="responses")
    question = relationship("AssessmentQuestion", back_populates="response")

    def __repr__(self):
        return f"<AssessmentResponse {self.id}>"
