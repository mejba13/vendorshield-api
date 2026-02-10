"""AI-powered questionnaire auto-fill service.

Implements FR-QM-003: AI auto-fill questionnaire responses.
Uses vendor data, compliance records, and historical responses to suggest answers.
"""
from datetime import datetime
from typing import Dict, List, Any, Optional
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.vendor import Vendor
from app.models.assessment import (
    Assessment, AssessmentQuestion, AssessmentResponse as AssessmentResponseModel
)
from app.models.compliance import ComplianceRecord, CertificationStatus


class AIAutoFillService:
    """AI-powered service for auto-filling questionnaire responses."""

    def __init__(self, db: AsyncSession):
        self.db = db

    async def auto_fill_assessment(
        self,
        assessment_id: UUID,
        question_ids: Optional[List[UUID]] = None
    ) -> Dict[str, Any]:
        """
        Auto-fill questionnaire responses using vendor data and AI analysis.

        Args:
            assessment_id: The assessment to auto-fill
            question_ids: Optional list of specific questions to fill (None = all)

        Returns:
            Dict with filled count, suggestions list, and confidence scores
        """
        # Load assessment with questions and vendor data
        result = await self.db.execute(
            select(Assessment)
            .options(
                selectinload(Assessment.questions),
                selectinload(Assessment.responses),
            )
            .where(Assessment.id == assessment_id)
        )
        assessment = result.scalar_one_or_none()
        if not assessment:
            raise ValueError(f"Assessment {assessment_id} not found")

        # Load vendor with compliance records
        result = await self.db.execute(
            select(Vendor)
            .options(selectinload(Vendor.compliance_records))
            .where(Vendor.id == assessment.vendor_id)
        )
        vendor = result.scalar_one_or_none()
        if not vendor:
            raise ValueError("Vendor not found")

        # Get existing responses to avoid overwriting
        existing_response_question_ids = {
            r.question_id for r in assessment.responses
        }

        # Get historical responses from same vendor's previous assessments
        historical_data = await self._get_historical_responses(
            vendor.id, assessment.id
        )

        # Build vendor context for AI analysis
        vendor_context = self._build_vendor_context(vendor)

        # Process each question
        suggestions = []
        filled_count = 0

        questions = assessment.questions
        if question_ids:
            questions = [q for q in questions if q.id in question_ids]

        for question in questions:
            # Skip if already answered
            if question.id in existing_response_question_ids:
                continue

            suggestion = self._generate_suggestion(
                question, vendor_context, historical_data
            )

            if suggestion:
                # Create AI-suggested response
                response = AssessmentResponseModel(
                    assessment_id=assessment_id,
                    question_id=question.id,
                    response_text=suggestion["response_text"],
                    response_value=suggestion.get("response_value"),
                    ai_suggested_response=suggestion["response_text"],
                    ai_confidence_score=suggestion["confidence"],
                    used_ai_suggestion=False,
                    responded_at=datetime.utcnow(),
                    responded_by="ai-autofill",
                )
                self.db.add(response)
                filled_count += 1

                suggestions.append({
                    "question_id": str(question.id),
                    "question_text": question.question_text,
                    "suggested_response": suggestion["response_text"],
                    "confidence_score": suggestion["confidence"],
                    "source": suggestion["source"],
                })

        # Update assessment progress
        if filled_count > 0:
            assessment.answered_questions += filled_count
            if assessment.total_questions > 0:
                assessment.completion_percentage = int(
                    (assessment.answered_questions / assessment.total_questions) * 100
                )
            await self.db.commit()

        return {
            "assessment_id": str(assessment_id),
            "total_questions": len(questions),
            "already_answered": len(existing_response_question_ids),
            "auto_filled": filled_count,
            "suggestions": suggestions,
            "completion_percentage": assessment.completion_percentage,
        }

    async def _get_historical_responses(
        self, vendor_id: UUID, exclude_assessment_id: UUID
    ) -> Dict[str, str]:
        """Get responses from previous assessments for this vendor."""
        result = await self.db.execute(
            select(AssessmentResponseModel, AssessmentQuestion)
            .join(
                AssessmentQuestion,
                AssessmentResponseModel.question_id == AssessmentQuestion.id
            )
            .join(
                Assessment,
                AssessmentResponseModel.assessment_id == Assessment.id
            )
            .where(
                Assessment.vendor_id == vendor_id,
                Assessment.id != exclude_assessment_id,
                AssessmentResponseModel.response_text.isnot(None),
            )
        )

        historical = {}
        for response, question in result.all():
            # Index by question text for fuzzy matching
            key = question.question_text.lower().strip()
            historical[key] = response.response_text

        return historical

    def _build_vendor_context(self, vendor: Vendor) -> Dict[str, Any]:
        """Build context from vendor data for AI analysis."""
        context = {
            "name": vendor.name,
            "category": vendor.category.value if vendor.category else None,
            "criticality": vendor.criticality.value if vendor.criticality else None,
            "data_classification": vendor.data_classification.value if vendor.data_classification else None,
            "sso_enabled": vendor.sso_enabled,
            "api_access": vendor.api_access,
            "employee_count": vendor.employee_count,
            "industry": vendor.industry,
            "certifications": [],
        }

        if vendor.compliance_records:
            for record in vendor.compliance_records:
                if record.status == CertificationStatus.VALID:
                    context["certifications"].append({
                        "framework": record.framework.value,
                        "status": record.status.value,
                        "expiration": record.expiration_date.isoformat() if record.expiration_date else None,
                    })

        return context

    def _generate_suggestion(
        self,
        question: AssessmentQuestion,
        vendor_context: Dict[str, Any],
        historical_data: Dict[str, str],
    ) -> Optional[Dict[str, Any]]:
        """Generate an AI suggestion for a question based on available data."""
        question_lower = question.question_text.lower().strip()

        # 1. Check historical responses first (highest confidence)
        if question_lower in historical_data:
            return {
                "response_text": historical_data[question_lower],
                "confidence": 90,
                "source": "historical_response",
            }

        # 2. Check for partial matches in history
        for hist_q, hist_r in historical_data.items():
            if self._questions_similar(question_lower, hist_q):
                return {
                    "response_text": hist_r,
                    "confidence": 70,
                    "source": "similar_historical_response",
                }

        # 3. Infer from vendor context
        inferred = self._infer_from_context(question, vendor_context)
        if inferred:
            return inferred

        return None

    def _questions_similar(self, q1: str, q2: str) -> bool:
        """Check if two questions are semantically similar (keyword overlap)."""
        words1 = set(q1.split()) - {"do", "you", "is", "are", "the", "a", "an", "your", "does", "have"}
        words2 = set(q2.split()) - {"do", "you", "is", "are", "the", "a", "an", "your", "does", "have"}
        if not words1 or not words2:
            return False
        overlap = len(words1 & words2) / max(len(words1), len(words2))
        return overlap >= 0.6

    def _infer_from_context(
        self,
        question: AssessmentQuestion,
        context: Dict[str, Any],
    ) -> Optional[Dict[str, Any]]:
        """Infer answers from vendor context data."""
        q_lower = question.question_text.lower()
        certs = [c["framework"] for c in context.get("certifications", [])]

        # Certification-based inferences
        if "certification" in q_lower or "certifications" in q_lower:
            if certs:
                cert_names = {
                    "SOC2_TYPE1": "SOC 2 Type I",
                    "SOC2_TYPE2": "SOC 2 Type II",
                    "ISO_27001": "ISO 27001",
                    "HIPAA": "HIPAA",
                    "PCI_DSS": "PCI DSS",
                }
                cert_list = [cert_names.get(c, c) for c in certs]
                return {
                    "response_text": ", ".join(cert_list),
                    "response_value": {"certifications": cert_list},
                    "confidence": 95,
                    "source": "compliance_records",
                }

        # SOC 2 implies many controls
        has_soc2 = any("SOC2" in c for c in certs)
        has_iso = "ISO_27001" in certs

        if has_soc2 or has_iso:
            # SOC2/ISO vendors likely have these
            positive_keywords = [
                "information security policy", "risk assessment", "incident response plan",
                "business continuity", "disaster recovery", "data classification",
                "access control", "background check", "security awareness training",
                "change management", "security audit", "vulnerability",
                "encrypted at rest", "encrypted in transit", "multi-factor",
                "logging", "monitored",
            ]
            for keyword in positive_keywords:
                if keyword in q_lower:
                    framework = "SOC 2" if has_soc2 else "ISO 27001"
                    if question.question_type == "boolean":
                        return {
                            "response_text": "Yes",
                            "response_value": {"answer": True},
                            "confidence": 75,
                            "source": f"inferred_from_{framework.lower().replace(' ', '_')}_certification",
                        }

        # MFA question + SSO enabled
        if ("multi-factor" in q_lower or "mfa" in q_lower) and context.get("sso_enabled"):
            if question.question_type == "boolean":
                return {
                    "response_text": "Yes",
                    "response_value": {"answer": True},
                    "confidence": 70,
                    "source": "inferred_from_sso_enabled",
                }

        # Encryption questions for larger companies with certs
        if ("encrypt" in q_lower) and (has_soc2 or has_iso):
            if question.question_type == "boolean":
                return {
                    "response_text": "Yes",
                    "response_value": {"answer": True},
                    "confidence": 70,
                    "source": "inferred_from_certification",
                }

        return None
