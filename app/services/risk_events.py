"""Event-driven risk score recalculation triggers.

When vendor-related data changes (risks, compliance, monitoring, assessments),
this module dispatches a risk score recalculation via Celery if available,
or falls back to direct async recalculation.
"""
import logging
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.services.ai_risk_scoring import AIRiskScoringService

logger = logging.getLogger(__name__)


async def trigger_risk_recalculation(vendor_id: UUID, db: AsyncSession) -> None:
    """Trigger a vendor risk score recalculation.

    Attempts to dispatch via Celery for background processing.
    Falls back to direct async calculation if Celery/Redis is unavailable.
    """
    try:
        from app.worker import calculate_vendor_risk_score
        calculate_vendor_risk_score.delay(str(vendor_id))
        logger.info("Queued risk recalculation for vendor %s via Celery", vendor_id)
    except Exception:
        # Celery/Redis not available — recalculate inline
        try:
            service = AIRiskScoringService(db)
            await service.calculate_risk_score(vendor_id)
            logger.info("Recalculated risk score for vendor %s inline", vendor_id)
        except Exception as e:
            logger.warning("Failed to recalculate risk score for vendor %s: %s", vendor_id, e)
