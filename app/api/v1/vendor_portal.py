"""Vendor Portal API routes.

Public endpoints (no JWT auth required) that allow vendors to complete
assessments via a unique access token. The token is generated when an
assessment is "sent" to a vendor.
"""
from datetime import datetime
from typing import List, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.database import get_db
from app.models.assessment import (
    Assessment,
    AssessmentQuestion,
    AssessmentResponse as AssessmentResponseModel,
    AssessmentStatus,
)
from app.models.vendor import Vendor
from app.schemas.assessment import (
    AssessmentQuestionResponse,
    AssessmentResponseResponse,
)

router = APIRouter()


# ---------------------------------------------------------------------------
# Schemas specific to the vendor portal
# ---------------------------------------------------------------------------

class VendorPortalAssessmentInfo(BaseModel):
    """Assessment overview returned to the vendor."""
    id: UUID
    name: str
    description: Optional[str] = None
    vendor_name: str
    due_date: Optional[datetime] = None
    completion_percentage: int
    total_questions: int
    answered_questions: int
    status: AssessmentStatus

    class Config:
        from_attributes = True


class VendorResponseSubmit(BaseModel):
    """Payload for submitting a single response to a question."""
    question_id: UUID
    response_text: Optional[str] = None
    response_value: Optional[dict] = None
    evidence_files: Optional[List[str]] = None
    responded_by: Optional[str] = Field(
        None,
        description="Email address of the person submitting the response",
    )


class VendorSubmitResult(BaseModel):
    """Result returned after final submission of the assessment."""
    message: str
    status: AssessmentStatus
    submitted_at: datetime


# ---------------------------------------------------------------------------
# Helper dependency -- validate the vendor access token
# ---------------------------------------------------------------------------

async def get_assessment_by_token(
    access_token: str,
    db: AsyncSession = Depends(get_db),
) -> Assessment:
    """Look up an assessment by its vendor access token.

    Validates that:
    - The token exists and maps to an assessment.
    - The token has not expired.
    - The assessment is not in EXPIRED status.

    Returns the assessment (with vendor eagerly loaded) or raises an
    appropriate HTTP error.
    """
    result = await db.execute(
        select(Assessment)
        .options(selectinload(Assessment.vendor))
        .where(Assessment.vendor_access_token == access_token)
    )
    assessment = result.scalar_one_or_none()

    if assessment is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Assessment not found. The access token is invalid.",
        )

    # Check expiry timestamp
    if (
        assessment.vendor_access_expires_at is not None
        and assessment.vendor_access_expires_at < datetime.utcnow()
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="The access token has expired. Please contact the requesting organization for a new link.",
        )

    # Check status
    if assessment.status == AssessmentStatus.EXPIRED:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="This assessment has expired and is no longer accepting responses.",
        )

    return assessment


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

@router.get(
    "/{access_token}",
    response_model=VendorPortalAssessmentInfo,
    summary="Get assessment info for vendor",
)
async def get_assessment_info(
    assessment: Assessment = Depends(get_assessment_by_token),
):
    """Return high-level information about the assessment so the vendor
    knows what they are filling out, the deadline, and their progress."""
    vendor_name = assessment.vendor.name if assessment.vendor else "Unknown"

    return VendorPortalAssessmentInfo(
        id=assessment.id,
        name=assessment.name,
        description=assessment.description,
        vendor_name=vendor_name,
        due_date=assessment.due_date,
        completion_percentage=assessment.completion_percentage,
        total_questions=assessment.total_questions,
        answered_questions=assessment.answered_questions,
        status=assessment.status,
    )


@router.get(
    "/{access_token}/questions",
    response_model=List[AssessmentQuestionResponse],
    summary="List assessment questions",
)
async def list_questions(
    assessment: Assessment = Depends(get_assessment_by_token),
    db: AsyncSession = Depends(get_db),
):
    """Return every question associated with this assessment, ordered by
    question number."""
    result = await db.execute(
        select(AssessmentQuestion)
        .where(AssessmentQuestion.assessment_id == assessment.id)
        .order_by(AssessmentQuestion.question_number)
    )
    questions = result.scalars().all()
    return questions


@router.post(
    "/{access_token}/responses",
    response_model=AssessmentResponseResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Submit a response to a question",
)
async def submit_response(
    payload: VendorResponseSubmit,
    assessment: Assessment = Depends(get_assessment_by_token),
    db: AsyncSession = Depends(get_db),
):
    """Submit (or update) a vendor's response to a single question.

    Business rules:
    - The question must belong to this assessment.
    - If a response already exists for the question it is updated (upsert).
    - On the first response the assessment status moves to IN_PROGRESS.
    - The completion_percentage and answered_questions counters are
      recalculated after every response.
    """
    # Ensure the assessment is still in an editable state
    non_editable = {
        AssessmentStatus.SUBMITTED,
        AssessmentStatus.UNDER_REVIEW,
        AssessmentStatus.APPROVED,
        AssessmentStatus.REJECTED,
    }
    if assessment.status in non_editable:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Assessment is in '{assessment.status.value}' status and cannot accept new responses.",
        )

    # Validate that the question belongs to this assessment
    question_result = await db.execute(
        select(AssessmentQuestion).where(
            AssessmentQuestion.id == payload.question_id,
            AssessmentQuestion.assessment_id == assessment.id,
        )
    )
    question = question_result.scalar_one_or_none()
    if question is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Question not found in this assessment.",
        )

    # Check for existing response (upsert semantics)
    existing_result = await db.execute(
        select(AssessmentResponseModel).where(
            AssessmentResponseModel.assessment_id == assessment.id,
            AssessmentResponseModel.question_id == payload.question_id,
        )
    )
    existing_response = existing_result.scalar_one_or_none()

    now = datetime.utcnow()

    if existing_response:
        # Update existing response
        existing_response.response_text = payload.response_text
        existing_response.response_value = payload.response_value
        existing_response.evidence_files = payload.evidence_files
        existing_response.responded_by = payload.responded_by
        existing_response.responded_at = now
        response_obj = existing_response
    else:
        # Create new response
        response_obj = AssessmentResponseModel(
            assessment_id=assessment.id,
            question_id=payload.question_id,
            response_text=payload.response_text,
            response_value=payload.response_value,
            evidence_files=payload.evidence_files,
            responded_by=payload.responded_by,
            responded_at=now,
        )
        db.add(response_obj)

    # If this is the first response, move status to IN_PROGRESS
    if assessment.status == AssessmentStatus.SENT:
        assessment.status = AssessmentStatus.IN_PROGRESS

    # Flush so the new response gets an id and is visible in counts
    await db.flush()

    # Recalculate completion metrics
    count_result = await db.execute(
        select(func.count(AssessmentResponseModel.id)).where(
            AssessmentResponseModel.assessment_id == assessment.id,
        )
    )
    answered = count_result.scalar() or 0

    assessment.answered_questions = answered
    if assessment.total_questions > 0:
        assessment.completion_percentage = int(
            (answered / assessment.total_questions) * 100
        )
    else:
        assessment.completion_percentage = 0

    await db.commit()
    await db.refresh(response_obj)

    return response_obj


@router.post(
    "/{access_token}/submit",
    response_model=VendorSubmitResult,
    summary="Submit the completed assessment",
)
async def submit_assessment(
    assessment: Assessment = Depends(get_assessment_by_token),
    db: AsyncSession = Depends(get_db),
):
    """Mark the assessment as submitted by the vendor.

    This sets the status to SUBMITTED and records the submission timestamp.
    The assessment must be in SENT or IN_PROGRESS status.
    """
    allowed_statuses = {AssessmentStatus.SENT, AssessmentStatus.IN_PROGRESS}
    if assessment.status not in allowed_statuses:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"Assessment cannot be submitted from '{assessment.status.value}' status. "
                "Only assessments in 'sent' or 'in_progress' status can be submitted."
            ),
        )

    now = datetime.utcnow()
    assessment.status = AssessmentStatus.SUBMITTED
    assessment.submitted_at = now

    await db.commit()
    await db.refresh(assessment)

    return VendorSubmitResult(
        message="Assessment submitted successfully. Thank you for completing the assessment.",
        status=assessment.status,
        submitted_at=assessment.submitted_at,
    )
