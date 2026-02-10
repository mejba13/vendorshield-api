"""Dashboard schemas for analytics and reporting."""
from datetime import datetime
from typing import Optional, List, Any, Dict
from uuid import UUID
from pydantic import BaseModel


class VendorStatusBreakdown(BaseModel):
    """Vendor status distribution."""
    pending: int = 0
    active: int = 0
    under_review: int = 0
    suspended: int = 0
    offboarded: int = 0


class RiskSeverityBreakdown(BaseModel):
    """Risk severity distribution."""
    critical: int = 0
    high: int = 0
    medium: int = 0
    low: int = 0
    info: int = 0


class RiskStatusBreakdown(BaseModel):
    """Risk status distribution."""
    open: int = 0
    in_progress: int = 0
    mitigated: int = 0
    accepted: int = 0
    closed: int = 0


class RiskOverview(BaseModel):
    """Risk overview for dashboard."""
    total_risks: int = 0
    open_risks: int = 0
    critical_risks: int = 0
    high_risks: int = 0
    avg_risk_score: float = 0.0
    by_severity: RiskSeverityBreakdown
    by_status: RiskStatusBreakdown
    risk_trend: List[Dict[str, Any]] = []  # Last 30 days trend


class ComplianceStatusBreakdown(BaseModel):
    """Compliance status distribution."""
    valid: int = 0
    expiring_soon: int = 0
    expired: int = 0
    pending: int = 0


class ComplianceOverview(BaseModel):
    """Compliance overview for dashboard."""
    total_records: int = 0
    compliance_rate: float = 0.0
    by_status: ComplianceStatusBreakdown
    by_framework: Dict[str, int] = {}
    expiring_within_30_days: List[Dict[str, Any]] = []


class AssessmentOverview(BaseModel):
    """Assessment overview for dashboard."""
    total_assessments: int = 0
    pending_assessments: int = 0
    in_progress_assessments: int = 0
    completed_assessments: int = 0
    avg_completion_rate: float = 0.0
    avg_score: float = 0.0
    overdue_assessments: int = 0


class MonitoringOverview(BaseModel):
    """Monitoring overview for dashboard."""
    total_events: int = 0
    new_events: int = 0
    critical_events: int = 0
    events_last_24h: int = 0
    events_last_7d: int = 0
    by_type: Dict[str, int] = {}


class ActivityItem(BaseModel):
    """Single activity item."""
    id: UUID
    type: str  # vendor_created, assessment_completed, risk_identified, etc.
    title: str
    description: str
    entity_type: str  # vendor, assessment, risk, compliance
    entity_id: UUID
    user_id: Optional[UUID] = None
    user_name: Optional[str] = None
    created_at: datetime


class RecentActivity(BaseModel):
    """Recent activity feed."""
    items: List[ActivityItem] = []


class DashboardStats(BaseModel):
    """Complete dashboard statistics."""
    # Vendor stats
    total_vendors: int = 0
    active_vendors: int = 0
    critical_vendors: int = 0
    vendors_by_status: VendorStatusBreakdown
    vendors_by_criticality: Dict[str, int] = {}
    vendors_by_category: Dict[str, int] = {}

    # Risk overview
    risk_overview: RiskOverview

    # Compliance overview
    compliance_overview: ComplianceOverview

    # Assessment overview
    assessment_overview: AssessmentOverview

    # Monitoring overview
    monitoring_overview: MonitoringOverview

    # Recent activity
    recent_activity: RecentActivity

    # Time-based stats
    generated_at: datetime


class VendorRiskDistribution(BaseModel):
    """Vendor risk distribution for charts."""
    low_risk: int = 0  # 0-25
    medium_risk: int = 0  # 26-50
    high_risk: int = 0  # 51-75
    critical_risk: int = 0  # 76-100


class TrendDataPoint(BaseModel):
    """Single data point for trend charts."""
    date: datetime
    value: float
    label: Optional[str] = None


class DashboardTrends(BaseModel):
    """Dashboard trend data for charts."""
    risk_score_trend: List[TrendDataPoint] = []
    vendor_count_trend: List[TrendDataPoint] = []
    compliance_trend: List[TrendDataPoint] = []
    assessment_trend: List[TrendDataPoint] = []
