"""Assessment API routes."""
from datetime import datetime, timedelta
from typing import List, Optional
from uuid import UUID
import secrets

from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.database import get_db
from app.models.user import User
from app.models.vendor import Vendor
from app.models.assessment import (
    Assessment, AssessmentQuestion, AssessmentResponse as AssessmentResponseModel,
    AssessmentStatus, AssessmentType, QuestionnaireTemplate
)
from app.schemas.assessment import (
    AssessmentCreate, AssessmentUpdate, AssessmentResponse,
    AssessmentListResponse, AssessmentQuestionCreate, AssessmentQuestionResponse,
    AssessmentResponseCreate, AssessmentResponseUpdate, AssessmentResponseResponse,
    AssessmentSendRequest
)
from app.api.deps import get_current_active_user, Pagination
from app.services.questionnaire_templates import get_template_questions
from app.services.ai_autofill import AIAutoFillService
from app.services.risk_events import trigger_risk_recalculation
from app.schemas.assessment import AIAutoFillRequest

router = APIRouter()


@router.get("", response_model=AssessmentListResponse)
async def list_assessments(
    pagination: Pagination = Depends(),
    vendor_id: Optional[UUID] = None,
    status: Optional[AssessmentStatus] = None,
    assessment_type: Optional[AssessmentType] = None,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """
    List all assessments for the organization.
    """
    query = select(Assessment).where(Assessment.organization_id == current_user.organization_id)

    if vendor_id:
        query = query.where(Assessment.vendor_id == vendor_id)
    if status:
        query = query.where(Assessment.status == status)
    if assessment_type:
        query = query.where(Assessment.assessment_type == assessment_type)

    # Get total count
    count_query = select(func.count()).select_from(query.subquery())
    total_result = await db.execute(count_query)
    total = total_result.scalar()

    # Get paginated results
    query = query.order_by(Assessment.created_at.desc())
    query = query.offset(pagination.offset).limit(pagination.limit)
    result = await db.execute(query)
    assessments = result.scalars().all()

    return AssessmentListResponse(
        items=assessments,
        total=total,
        page=pagination.page,
        page_size=pagination.page_size,
        total_pages=(total + pagination.page_size - 1) // pagination.page_size
    )


@router.post("", response_model=AssessmentResponse, status_code=status.HTTP_201_CREATED)
async def create_assessment(
    assessment_data: AssessmentCreate,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Create a new assessment for a vendor.
    """
    # Verify vendor exists
    result = await db.execute(
        select(Vendor).where(
            Vendor.id == assessment_data.vendor_id,
            Vendor.organization_id == current_user.organization_id
        )
    )
    if not result.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="Vendor not found")

    # Create assessment
    assessment = Assessment(
        **assessment_data.model_dump(),
        organization_id=current_user.organization_id,
        requested_by=current_user.id
    )
    db.add(assessment)
    await db.flush()

    # Add template questions
    questions = get_template_questions(assessment.template.value)

    for idx, q in enumerate(questions, 1):
        question = AssessmentQuestion(
            assessment_id=assessment.id,
            question_number=idx,
            section=q.get("section"),
            category=q.get("category"),
            question_text=q["question_text"],
            question_type=q.get("question_type", "text"),
            options=q.get("options"),
            weight=q.get("weight", 1),
            is_required=q.get("is_required", True),
            requires_evidence=q.get("requires_evidence", False),
            compliance_frameworks=q.get("compliance_frameworks"),
        )
        db.add(question)

    assessment.total_questions = len(questions)
    await db.commit()
    await db.refresh(assessment)

    return assessment


@router.get("/{assessment_id}", response_model=AssessmentResponse)
async def get_assessment(
    assessment_id: UUID,
    include_questions: bool = Query(True, description="Include assessment questions"),
    include_responses: bool = Query(False, description="Include vendor responses"),
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Get a specific assessment by ID.
    """
    query = select(Assessment).where(
        Assessment.id == assessment_id,
        Assessment.organization_id == current_user.organization_id
    )

    if include_questions:
        query = query.options(selectinload(Assessment.questions))
    if include_responses:
        query = query.options(selectinload(Assessment.responses))

    result = await db.execute(query)
    assessment = result.scalar_one_or_none()

    if not assessment:
        raise HTTPException(status_code=404, detail="Assessment not found")

    return assessment


@router.patch("/{assessment_id}", response_model=AssessmentResponse)
async def update_assessment(
    assessment_id: UUID,
    assessment_data: AssessmentUpdate,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Update an assessment.
    """
    result = await db.execute(
        select(Assessment).where(
            Assessment.id == assessment_id,
            Assessment.organization_id == current_user.organization_id
        )
    )
    assessment = result.scalar_one_or_none()

    if not assessment:
        raise HTTPException(status_code=404, detail="Assessment not found")

    update_data = assessment_data.model_dump(exclude_unset=True)

    # Handle status transitions
    if "status" in update_data:
        new_status = update_data["status"]
        if new_status == AssessmentStatus.SUBMITTED:
            update_data["submitted_at"] = datetime.utcnow()
        elif new_status == AssessmentStatus.APPROVED:
            update_data["reviewed_at"] = datetime.utcnow()

    for field, value in update_data.items():
        setattr(assessment, field, value)

    await db.commit()
    await db.refresh(assessment)

    # Trigger risk recalculation on assessment status changes
    if "status" in update_data and update_data["status"] in (
        AssessmentStatus.SUBMITTED, AssessmentStatus.APPROVED
    ):
        await trigger_risk_recalculation(assessment.vendor_id, db)

    return assessment


@router.delete("/{assessment_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_assessment(
    assessment_id: UUID,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Delete an assessment.
    """
    result = await db.execute(
        select(Assessment).where(
            Assessment.id == assessment_id,
            Assessment.organization_id == current_user.organization_id
        )
    )
    assessment = result.scalar_one_or_none()

    if not assessment:
        raise HTTPException(status_code=404, detail="Assessment not found")

    await db.delete(assessment)
    await db.commit()


@router.post("/{assessment_id}/send")
async def send_assessment_to_vendor(
    assessment_id: UUID,
    send_request: AssessmentSendRequest,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Send assessment to vendor for completion.

    Generates a unique access token for vendor portal access.
    """
    result = await db.execute(
        select(Assessment).where(
            Assessment.id == assessment_id,
            Assessment.organization_id == current_user.organization_id
        )
    )
    assessment = result.scalar_one_or_none()

    if not assessment:
        raise HTTPException(status_code=404, detail="Assessment not found")

    # Generate vendor access token
    access_token = secrets.token_urlsafe(32)
    expires_at = datetime.utcnow() + timedelta(days=send_request.expires_in_days)

    assessment.vendor_access_token = access_token
    assessment.vendor_access_expires_at = expires_at
    assessment.status = AssessmentStatus.SENT
    assessment.sent_at = datetime.utcnow()

    await db.commit()

    # In production, send email to vendor contact
    vendor_portal_url = f"/vendor-portal/assessment/{access_token}"

    return {
        "message": "Assessment sent to vendor",
        "vendor_email": send_request.vendor_contact_email,
        "access_token": access_token,
        "expires_at": expires_at.isoformat(),
        "portal_url": vendor_portal_url
    }


@router.get("/{assessment_id}/questions", response_model=List[AssessmentQuestionResponse])
async def list_assessment_questions(
    assessment_id: UUID,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """
    List all questions for an assessment.
    """
    result = await db.execute(
        select(AssessmentQuestion)
        .where(AssessmentQuestion.assessment_id == assessment_id)
        .order_by(AssessmentQuestion.question_number)
    )
    return result.scalars().all()


@router.post("/{assessment_id}/responses", response_model=AssessmentResponseResponse)
async def submit_assessment_response(
    assessment_id: UUID,
    response_data: AssessmentResponseCreate,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Submit a response to an assessment question.
    """
    # Verify assessment exists
    result = await db.execute(
        select(Assessment).where(
            Assessment.id == assessment_id,
            Assessment.organization_id == current_user.organization_id
        )
    )
    assessment = result.scalar_one_or_none()
    if not assessment:
        raise HTTPException(status_code=404, detail="Assessment not found")

    # Verify question exists
    result = await db.execute(
        select(AssessmentQuestion).where(
            AssessmentQuestion.id == response_data.question_id,
            AssessmentQuestion.assessment_id == assessment_id
        )
    )
    if not result.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="Question not found")

    # Check if response already exists
    result = await db.execute(
        select(AssessmentResponseModel).where(
            AssessmentResponseModel.assessment_id == assessment_id,
            AssessmentResponseModel.question_id == response_data.question_id
        )
    )
    existing_response = result.scalar_one_or_none()

    if existing_response:
        # Update existing response
        for field, value in response_data.model_dump(exclude_unset=True).items():
            if field != "question_id":
                setattr(existing_response, field, value)
        existing_response.responded_at = datetime.utcnow()
        existing_response.responded_by = current_user.email
        response = existing_response
    else:
        # Create new response
        response = AssessmentResponseModel(
            assessment_id=assessment_id,
            question_id=response_data.question_id,
            response_text=response_data.response_text,
            response_value=response_data.response_value,
            evidence_files=response_data.evidence_files,
            responded_by=current_user.email,
            responded_at=datetime.utcnow()
        )
        db.add(response)

        # Update assessment progress
        assessment.answered_questions += 1
        assessment.completion_percentage = int(
            (assessment.answered_questions / assessment.total_questions) * 100
        )

    await db.commit()
    await db.refresh(response)

    return response


@router.post("/{assessment_id}/auto-fill")
async def auto_fill_assessment(
    assessment_id: UUID,
    auto_fill_request: AIAutoFillRequest,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """
    AI auto-fill questionnaire responses.

    Uses vendor data, compliance records, and historical assessment responses
    to automatically suggest answers to questionnaire questions.
    """
    # Verify assessment exists and belongs to org
    result = await db.execute(
        select(Assessment).where(
            Assessment.id == assessment_id,
            Assessment.organization_id == current_user.organization_id
        )
    )
    if not result.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="Assessment not found")

    ai_service = AIAutoFillService(db)
    result = await ai_service.auto_fill_assessment(
        assessment_id=assessment_id,
        question_ids=auto_fill_request.question_ids
    )

    return result
