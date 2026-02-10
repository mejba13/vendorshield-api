"""Compliance-to-control mapping service.

Implements FR-CM-001: Map questionnaire responses to SOC 2 controls.
Implements FR-CM-003: Control coverage dashboard.
"""
from datetime import datetime
from typing import Dict, List, Any, Optional
from uuid import UUID

from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.assessment import (
    Assessment, AssessmentQuestion, AssessmentResponse as AssessmentResponseModel,
    AssessmentStatus
)
from app.models.vendor import Vendor


# SOC 2 Trust Services Criteria control definitions
SOC2_CONTROLS = {
    "CC1.1": {"name": "COSO Principle 1", "description": "The entity demonstrates a commitment to integrity and ethical values", "category": "Control Environment"},
    "CC1.2": {"name": "COSO Principle 2", "description": "The board of directors demonstrates independence from management and exercises oversight", "category": "Control Environment"},
    "CC1.4": {"name": "COSO Principle 4", "description": "The entity demonstrates a commitment to attract, develop, and retain competent individuals", "category": "Control Environment"},
    "CC3.1": {"name": "COSO Principle 6", "description": "The entity specifies objectives with sufficient clarity to enable risk identification", "category": "Risk Assessment"},
    "CC3.2": {"name": "COSO Principle 7", "description": "The entity identifies risks to the achievement of its objectives", "category": "Risk Assessment"},
    "CC4.1": {"name": "COSO Principle 16", "description": "The entity selects, develops, and performs ongoing evaluations", "category": "Monitoring Activities"},
    "CC6.1": {"name": "Logical Access Security", "description": "The entity implements logical access security software, infrastructure, and architectures", "category": "Logical and Physical Access Controls"},
    "CC6.2": {"name": "User Provisioning", "description": "Prior to issuing system credentials, the entity registers and authorizes new users", "category": "Logical and Physical Access Controls"},
    "CC6.3": {"name": "Role-Based Access", "description": "The entity authorizes, modifies, or removes access based on roles", "category": "Logical and Physical Access Controls"},
    "CC6.4": {"name": "Physical Access", "description": "The entity restricts physical access to facilities and protected information assets", "category": "Logical and Physical Access Controls"},
    "CC6.5": {"name": "Data Disposal", "description": "The entity discontinues logical and physical protections over physical assets only after safe disposal", "category": "Logical and Physical Access Controls"},
    "CC6.6": {"name": "Security Boundaries", "description": "The entity implements logical access security measures to protect against threats from outside system boundaries", "category": "Logical and Physical Access Controls"},
    "CC6.7": {"name": "Data Transmission", "description": "The entity restricts the transmission, movement, and removal of information", "category": "Logical and Physical Access Controls"},
    "CC6.8": {"name": "Malicious Software", "description": "The entity implements controls to prevent or detect and act upon the introduction of unauthorized or malicious software", "category": "Logical and Physical Access Controls"},
    "CC7.1": {"name": "Detection Mechanisms", "description": "To meet its objectives, the entity uses detection and monitoring procedures", "category": "System Operations"},
    "CC7.2": {"name": "Anomaly Monitoring", "description": "The entity monitors system components for anomalies indicating malicious acts", "category": "System Operations"},
    "CC7.3": {"name": "Security Incidents", "description": "The entity evaluates security events to determine whether they constitute security incidents", "category": "System Operations"},
    "CC7.4": {"name": "Incident Response", "description": "The entity responds to identified security incidents", "category": "System Operations"},
    "CC8.1": {"name": "Change Management", "description": "The entity authorizes, designs, develops or acquires, configures, documents, tests, approves, and implements changes", "category": "Change Management"},
    "CC9.2": {"name": "Vendor Risk", "description": "The entity assesses and manages risks associated with vendors and business partners", "category": "Risk Mitigation"},
    "A1.2": {"name": "Recovery Mechanisms", "description": "The entity authorizes, designs, develops or acquires, implements, operates, approves, maintains, and monitors environmental protections, software, data back-up processes, and recovery infrastructure", "category": "Availability"},
}

# ISO 27001 Annex A controls
ISO27001_CONTROLS = {
    "A.5.1": {"name": "Policies for information security", "description": "Management direction for information security", "category": "Information Security Policies"},
    "A.6.1": {"name": "Internal organization", "description": "Management framework to control implementation", "category": "Organization of Information Security"},
    "A.6.2": {"name": "Mobile devices and teleworking", "description": "Security of mobile devices and teleworking", "category": "Organization of Information Security"},
    "A.7.1": {"name": "Prior to employment", "description": "Ensure employees and contractors understand responsibilities", "category": "Human Resource Security"},
    "A.7.2": {"name": "During employment", "description": "Awareness, education and training on information security", "category": "Human Resource Security"},
    "A.7.3": {"name": "Termination and change", "description": "Protect organizational interests during termination", "category": "Human Resource Security"},
    "A.8.1": {"name": "Responsibility for assets", "description": "Identify organizational assets and define protection responsibilities", "category": "Asset Management"},
    "A.8.2": {"name": "Information classification", "description": "Ensure information receives appropriate level of protection", "category": "Asset Management"},
    "A.8.3": {"name": "Media handling", "description": "Prevent unauthorized disclosure, modification, removal or destruction", "category": "Asset Management"},
    "A.9.1": {"name": "Business requirements of access control", "description": "Limit access to information and information processing facilities", "category": "Access Control"},
    "A.9.2": {"name": "User access management", "description": "Ensure authorized user access and prevent unauthorized access", "category": "Access Control"},
    "A.9.4": {"name": "System and application access control", "description": "Prevent unauthorized access to systems and applications", "category": "Access Control"},
    "A.10.1": {"name": "Cryptographic controls", "description": "Ensure proper and effective use of cryptography", "category": "Cryptography"},
    "A.11.1": {"name": "Secure areas", "description": "Prevent unauthorized physical access, damage and interference", "category": "Physical and Environmental Security"},
    "A.11.2": {"name": "Equipment", "description": "Prevent loss, damage, theft or compromise of assets", "category": "Physical and Environmental Security"},
    "A.12.1": {"name": "Operational procedures", "description": "Ensure correct and secure operations of information processing", "category": "Operations Security"},
    "A.12.2": {"name": "Protection from malware", "description": "Ensure information and facilities are protected against malware", "category": "Operations Security"},
    "A.12.3": {"name": "Backup", "description": "Protect against loss of data", "category": "Operations Security"},
    "A.12.4": {"name": "Logging and monitoring", "description": "Record events and generate evidence", "category": "Operations Security"},
    "A.14.2": {"name": "Security in development", "description": "Ensure security is designed and implemented within the development lifecycle", "category": "System Acquisition, Development and Maintenance"},
    "A.15.1": {"name": "Supplier relationships", "description": "Ensure protection of organizational assets accessible by suppliers", "category": "Supplier Relationships"},
    "A.15.2": {"name": "Supplier service delivery", "description": "Maintain agreed level of information security and service delivery", "category": "Supplier Relationships"},
    "A.16.1": {"name": "Incident management", "description": "Ensure consistent and effective approach to management of incidents", "category": "Information Security Incident Management"},
    "A.17.1": {"name": "Information security continuity", "description": "Information security continuity shall be embedded in BCM systems", "category": "Business Continuity"},
    "A.18.1": {"name": "Compliance with legal requirements", "description": "Avoid breaches of legal, statutory, regulatory or contractual obligations", "category": "Compliance"},
}


class ComplianceMappingService:
    """Service for mapping questionnaire responses to compliance controls."""

    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_control_coverage(
        self,
        vendor_id: UUID,
        framework: str = "soc2"
    ) -> Dict[str, Any]:
        """
        Get control coverage for a vendor based on assessment responses.

        Returns mapping of each control to its coverage status based on
        questionnaire responses that map to that control.
        """
        controls = SOC2_CONTROLS if framework == "soc2" else ISO27001_CONTROLS
        prefix = "soc2:" if framework == "soc2" else "iso27001:"

        # Get all completed assessments for this vendor
        result = await self.db.execute(
            select(Assessment)
            .options(
                selectinload(Assessment.questions),
                selectinload(Assessment.responses),
            )
            .where(
                Assessment.vendor_id == vendor_id,
                Assessment.status.in_([
                    AssessmentStatus.SUBMITTED,
                    AssessmentStatus.APPROVED,
                    AssessmentStatus.UNDER_REVIEW,
                ])
            )
        )
        assessments = result.scalars().all()

        # Build response lookup
        response_map = {}
        for assessment in assessments:
            for resp in assessment.responses:
                response_map[resp.question_id] = resp

        # Map controls to questions and responses
        control_coverage = {}
        for control_id, control_info in controls.items():
            coverage = {
                "control_id": control_id,
                "control_name": control_info["name"],
                "description": control_info["description"],
                "category": control_info["category"],
                "status": "not_assessed",
                "questions": [],
                "compliant_count": 0,
                "total_count": 0,
            }

            # Find questions mapped to this control
            for assessment in assessments:
                for question in assessment.questions:
                    if not question.compliance_frameworks:
                        continue

                    full_control_id = f"{prefix}{control_id}"
                    if full_control_id in question.compliance_frameworks or \
                       framework in question.compliance_frameworks:
                        coverage["total_count"] += 1
                        response = response_map.get(question.id)

                        q_info = {
                            "question_id": str(question.id),
                            "question_text": question.question_text,
                            "answered": response is not None,
                            "response": None,
                            "compliant": False,
                        }

                        if response:
                            q_info["response"] = response.response_text
                            is_compliant = self._evaluate_compliance(
                                question, response
                            )
                            q_info["compliant"] = is_compliant
                            if is_compliant:
                                coverage["compliant_count"] += 1

                        coverage["questions"].append(q_info)

            # Determine overall status
            if coverage["total_count"] == 0:
                coverage["status"] = "not_assessed"
            elif coverage["compliant_count"] == coverage["total_count"]:
                coverage["status"] = "compliant"
            elif coverage["compliant_count"] > 0:
                coverage["status"] = "partial"
            else:
                coverage["status"] = "non_compliant"

            control_coverage[control_id] = coverage

        # Calculate summary
        total_controls = len(controls)
        compliant_controls = sum(
            1 for c in control_coverage.values() if c["status"] == "compliant"
        )
        partial_controls = sum(
            1 for c in control_coverage.values() if c["status"] == "partial"
        )
        not_assessed = sum(
            1 for c in control_coverage.values() if c["status"] == "not_assessed"
        )

        return {
            "vendor_id": str(vendor_id),
            "framework": framework,
            "summary": {
                "total_controls": total_controls,
                "compliant": compliant_controls,
                "partial": partial_controls,
                "non_compliant": total_controls - compliant_controls - partial_controls - not_assessed,
                "not_assessed": not_assessed,
                "coverage_percentage": round(
                    ((compliant_controls + partial_controls * 0.5) / total_controls) * 100, 1
                ) if total_controls > 0 else 0,
            },
            "controls": control_coverage,
            "generated_at": datetime.utcnow().isoformat(),
        }

    async def get_organization_coverage_dashboard(
        self,
        organization_id: UUID,
        framework: str = "soc2"
    ) -> Dict[str, Any]:
        """Get compliance coverage dashboard across all vendors in the org."""
        result = await self.db.execute(
            select(Vendor)
            .where(Vendor.organization_id == organization_id)
        )
        vendors = result.scalars().all()

        vendor_coverages = []
        total_compliant = 0
        total_controls_checked = 0

        for vendor in vendors:
            coverage = await self.get_control_coverage(vendor.id, framework)
            summary = coverage["summary"]
            vendor_coverages.append({
                "vendor_id": str(vendor.id),
                "vendor_name": vendor.name,
                "coverage_percentage": summary["coverage_percentage"],
                "compliant": summary["compliant"],
                "partial": summary["partial"],
                "non_compliant": summary["non_compliant"],
                "not_assessed": summary["not_assessed"],
            })
            total_compliant += summary["compliant"]
            total_controls_checked += summary["total_controls"]

        avg_coverage = (
            sum(v["coverage_percentage"] for v in vendor_coverages) / len(vendor_coverages)
            if vendor_coverages else 0
        )

        return {
            "framework": framework,
            "organization_summary": {
                "total_vendors": len(vendors),
                "average_coverage_percentage": round(avg_coverage, 1),
                "vendors_fully_compliant": sum(
                    1 for v in vendor_coverages
                    if v["coverage_percentage"] == 100
                ),
                "vendors_with_gaps": sum(
                    1 for v in vendor_coverages
                    if 0 < v["coverage_percentage"] < 100
                ),
                "vendors_not_assessed": sum(
                    1 for v in vendor_coverages
                    if v["coverage_percentage"] == 0
                ),
            },
            "vendor_coverages": sorted(
                vendor_coverages,
                key=lambda x: x["coverage_percentage"]
            ),
            "generated_at": datetime.utcnow().isoformat(),
        }

    def _evaluate_compliance(
        self,
        question: AssessmentQuestion,
        response: AssessmentResponseModel
    ) -> bool:
        """Evaluate if a response indicates compliance."""
        if not response.response_text:
            return False

        response_lower = response.response_text.lower().strip()

        if question.question_type == "boolean":
            return response_lower in ("yes", "true", "1")

        if question.question_type == "single_choice":
            # For choice questions, first option is typically the best
            if question.options and len(question.options) > 0:
                return response_lower == question.options[0].lower()

        # For text responses, check if non-empty (basic heuristic)
        return len(response_lower) > 10
