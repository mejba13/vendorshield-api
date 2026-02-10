"""AI-powered risk scoring service."""
from datetime import datetime
from typing import Dict, List, Any, Optional
from uuid import UUID
import random

from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.vendor import Vendor, CriticalityLevel, DataClassification, VendorStatus
from app.models.assessment import Assessment, AssessmentStatus
from app.models.risk import Risk, RiskSeverity, RiskStatus
from app.models.compliance import ComplianceRecord, CertificationStatus, ComplianceFramework
from app.models.monitoring import MonitoringEvent, EventSeverity


class AIRiskScoringService:
    """
    AI-powered vendor risk scoring service.

    Uses a weighted algorithm considering multiple factors:
    - Assessment scores
    - Compliance status
    - Monitoring events
    - Vendor attributes (criticality, data classification)
    - Historical risk data
    """

    # Risk factor weights (total = 100)
    WEIGHTS = {
        "assessment_score": 25,
        "compliance_status": 25,
        "monitoring_events": 20,
        "criticality": 15,
        "data_classification": 10,
        "historical_risks": 5,
    }

    def __init__(self, db: AsyncSession):
        self.db = db

    async def calculate_risk_score(self, vendor_id: UUID) -> Dict[str, Any]:
        """
        Calculate comprehensive risk score for a vendor.

        Returns a score from 0-100 where:
        - 0-25: Low risk
        - 26-50: Medium risk
        - 51-75: High risk
        - 76-100: Critical risk
        """
        # Get vendor with related data
        result = await self.db.execute(
            select(Vendor)
            .options(
                selectinload(Vendor.assessments),
                selectinload(Vendor.compliance_records),
                selectinload(Vendor.risks),
                selectinload(Vendor.monitoring_events)
            )
            .where(Vendor.id == vendor_id)
        )
        vendor = result.scalar_one_or_none()

        if not vendor:
            raise ValueError(f"Vendor {vendor_id} not found")

        # Calculate individual factor scores
        factors = []

        # 1. Assessment Score Factor
        assessment_factor = await self._calculate_assessment_factor(vendor)
        factors.append(assessment_factor)

        # 2. Compliance Status Factor
        compliance_factor = await self._calculate_compliance_factor(vendor)
        factors.append(compliance_factor)

        # 3. Monitoring Events Factor
        monitoring_factor = await self._calculate_monitoring_factor(vendor)
        factors.append(monitoring_factor)

        # 4. Criticality Factor
        criticality_factor = self._calculate_criticality_factor(vendor)
        factors.append(criticality_factor)

        # 5. Data Classification Factor
        data_factor = self._calculate_data_classification_factor(vendor)
        factors.append(data_factor)

        # 6. Historical Risks Factor
        historical_factor = await self._calculate_historical_risks_factor(vendor)
        factors.append(historical_factor)

        # Calculate weighted total
        total_score = sum(f["weighted_score"] for f in factors)

        # Ensure score is within bounds
        total_score = max(0, min(100, total_score))

        # Determine severity level
        severity = self._get_severity_level(total_score)

        # Generate recommendations
        recommendations = self._generate_recommendations(factors, vendor)

        # Generate explanation
        explanation = self._generate_explanation(factors, total_score, severity)

        # Update vendor risk score
        vendor.risk_score = total_score
        vendor.risk_score_updated_at = datetime.utcnow()
        await self.db.commit()

        return {
            "vendor_id": str(vendor_id),
            "risk_score": round(total_score, 1),
            "severity": severity,
            "factors": factors,
            "explanation": explanation,
            "recommendations": recommendations,
            "calculated_at": datetime.utcnow().isoformat(),
        }

    async def _calculate_assessment_factor(self, vendor: Vendor) -> Dict[str, Any]:
        """Calculate risk factor based on assessment scores."""
        assessments = [a for a in vendor.assessments if a.status == AssessmentStatus.APPROVED]

        if not assessments:
            # No completed assessments = higher risk
            raw_score = 70
            description = "No completed assessments"
        else:
            # Average of assessment scores (inverted - higher assessment score = lower risk)
            avg_score = sum(a.score or 50 for a in assessments) / len(assessments)
            raw_score = 100 - avg_score  # Invert: high assessment score = low risk score
            description = f"Based on {len(assessments)} completed assessment(s)"

        weighted_score = (raw_score / 100) * self.WEIGHTS["assessment_score"]

        return {
            "name": "Assessment Score",
            "raw_score": round(raw_score, 1),
            "weight": self.WEIGHTS["assessment_score"],
            "weighted_score": round(weighted_score, 2),
            "description": description,
        }

    async def _calculate_compliance_factor(self, vendor: Vendor) -> Dict[str, Any]:
        """Calculate risk factor based on compliance status."""
        records = vendor.compliance_records

        if not records:
            raw_score = 60
            description = "No compliance certifications on record"
        else:
            valid_count = sum(1 for r in records if r.status == CertificationStatus.VALID)
            expired_count = sum(1 for r in records if r.status == CertificationStatus.EXPIRED)
            expiring_count = sum(1 for r in records if r.status == CertificationStatus.EXPIRING_SOON)

            # Score based on certification status
            if len(records) > 0:
                compliance_rate = valid_count / len(records)
                raw_score = (1 - compliance_rate) * 100
                raw_score += expired_count * 10  # Penalty for expired
                raw_score += expiring_count * 5  # Smaller penalty for expiring
            else:
                raw_score = 60

            raw_score = min(100, raw_score)
            description = f"{valid_count} valid, {expiring_count} expiring, {expired_count} expired certifications"

        weighted_score = (raw_score / 100) * self.WEIGHTS["compliance_status"]

        return {
            "name": "Compliance Status",
            "raw_score": round(raw_score, 1),
            "weight": self.WEIGHTS["compliance_status"],
            "weighted_score": round(weighted_score, 2),
            "description": description,
        }

    async def _calculate_monitoring_factor(self, vendor: Vendor) -> Dict[str, Any]:
        """Calculate risk factor based on monitoring events."""
        # Get recent events (last 90 days)
        recent_events = [
            e for e in vendor.monitoring_events
            if e.status not in [EventStatus.RESOLVED, EventStatus.DISMISSED]
        ] if hasattr(vendor, 'monitoring_events') else []

        if not recent_events:
            raw_score = 10
            description = "No active security events"
        else:
            critical_count = sum(1 for e in recent_events if e.severity == EventSeverity.CRITICAL)
            high_count = sum(1 for e in recent_events if e.severity == EventSeverity.HIGH)
            medium_count = sum(1 for e in recent_events if e.severity == EventSeverity.MEDIUM)

            # Weighted event scoring
            raw_score = min(100, (critical_count * 30) + (high_count * 15) + (medium_count * 5))
            description = f"{critical_count} critical, {high_count} high, {medium_count} medium severity events"

        weighted_score = (raw_score / 100) * self.WEIGHTS["monitoring_events"]

        return {
            "name": "Security Monitoring",
            "raw_score": round(raw_score, 1),
            "weight": self.WEIGHTS["monitoring_events"],
            "weighted_score": round(weighted_score, 2),
            "description": description,
        }

    def _calculate_criticality_factor(self, vendor: Vendor) -> Dict[str, Any]:
        """Calculate risk factor based on vendor criticality."""
        criticality_scores = {
            CriticalityLevel.CRITICAL: 90,
            CriticalityLevel.HIGH: 70,
            CriticalityLevel.MEDIUM: 40,
            CriticalityLevel.LOW: 15,
        }

        raw_score = criticality_scores.get(vendor.criticality, 50)
        weighted_score = (raw_score / 100) * self.WEIGHTS["criticality"]

        return {
            "name": "Vendor Criticality",
            "raw_score": raw_score,
            "weight": self.WEIGHTS["criticality"],
            "weighted_score": round(weighted_score, 2),
            "description": f"Vendor classified as {vendor.criticality.value} criticality",
        }

    def _calculate_data_classification_factor(self, vendor: Vendor) -> Dict[str, Any]:
        """Calculate risk factor based on data classification."""
        classification_scores = {
            DataClassification.RESTRICTED: 95,
            DataClassification.CONFIDENTIAL: 70,
            DataClassification.INTERNAL: 40,
            DataClassification.PUBLIC: 10,
        }

        raw_score = classification_scores.get(vendor.data_classification, 50)
        weighted_score = (raw_score / 100) * self.WEIGHTS["data_classification"]

        return {
            "name": "Data Classification",
            "raw_score": raw_score,
            "weight": self.WEIGHTS["data_classification"],
            "weighted_score": round(weighted_score, 2),
            "description": f"Handles {vendor.data_classification.value} data",
        }

    async def _calculate_historical_risks_factor(self, vendor: Vendor) -> Dict[str, Any]:
        """Calculate risk factor based on historical risk findings."""
        risks = vendor.risks

        if not risks:
            raw_score = 20
            description = "No historical risk findings"
        else:
            open_risks = [r for r in risks if r.status in [RiskStatus.OPEN, RiskStatus.IN_PROGRESS]]
            critical_open = sum(1 for r in open_risks if r.severity == RiskSeverity.CRITICAL)
            high_open = sum(1 for r in open_risks if r.severity == RiskSeverity.HIGH)

            raw_score = min(100, 20 + (critical_open * 25) + (high_open * 15) + (len(open_risks) * 3))
            description = f"{len(open_risks)} open risks ({critical_open} critical, {high_open} high)"

        weighted_score = (raw_score / 100) * self.WEIGHTS["historical_risks"]

        return {
            "name": "Historical Risks",
            "raw_score": round(raw_score, 1),
            "weight": self.WEIGHTS["historical_risks"],
            "weighted_score": round(weighted_score, 2),
            "description": description,
        }

    def _get_severity_level(self, score: float) -> str:
        """Determine severity level from risk score."""
        if score >= 76:
            return "critical"
        elif score >= 51:
            return "high"
        elif score >= 26:
            return "medium"
        else:
            return "low"

    def _generate_recommendations(
        self,
        factors: List[Dict[str, Any]],
        vendor: Vendor
    ) -> List[str]:
        """Generate actionable recommendations based on risk factors."""
        recommendations = []

        for factor in factors:
            if factor["name"] == "Assessment Score" and factor["raw_score"] > 50:
                recommendations.append(
                    "Complete a comprehensive security assessment to evaluate vendor controls"
                )

            if factor["name"] == "Compliance Status" and factor["raw_score"] > 40:
                recommendations.append(
                    "Request updated compliance certifications (SOC 2, ISO 27001)"
                )

            if factor["name"] == "Security Monitoring" and factor["raw_score"] > 30:
                recommendations.append(
                    "Address open security findings from monitoring scans"
                )

        if vendor.criticality == CriticalityLevel.CRITICAL and not vendor.sso_enabled:
            recommendations.append(
                "Enable SSO integration for critical vendor access management"
            )

        if not recommendations:
            recommendations.append("Continue regular monitoring and assessment cycles")

        return recommendations[:5]  # Return top 5 recommendations

    def _generate_explanation(
        self,
        factors: List[Dict[str, Any]],
        total_score: float,
        severity: str
    ) -> str:
        """Generate human-readable explanation of risk score."""
        # Find top contributing factors
        sorted_factors = sorted(factors, key=lambda x: x["weighted_score"], reverse=True)
        top_factors = sorted_factors[:3]

        explanation = f"This vendor has a {severity} risk level with a score of {round(total_score, 1)}/100. "
        explanation += "The primary risk contributors are: "

        factor_explanations = []
        for f in top_factors:
            factor_explanations.append(f"{f['name']} ({f['description']})")

        explanation += "; ".join(factor_explanations) + "."

        return explanation

    async def batch_calculate_risk_scores(
        self,
        organization_id: UUID,
        vendor_ids: Optional[List[UUID]] = None
    ) -> List[Dict[str, Any]]:
        """Calculate risk scores for multiple vendors."""
        query = select(Vendor).where(Vendor.organization_id == organization_id)

        if vendor_ids:
            query = query.where(Vendor.id.in_(vendor_ids))

        result = await self.db.execute(query)
        vendors = result.scalars().all()

        scores = []
        for vendor in vendors:
            try:
                score = await self.calculate_risk_score(vendor.id)
                scores.append(score)
            except Exception as e:
                scores.append({
                    "vendor_id": str(vendor.id),
                    "error": str(e)
                })

        return scores


# Import EventStatus for the monitoring factor calculation
from app.models.monitoring import EventStatus
