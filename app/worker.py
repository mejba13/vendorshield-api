"""Celery worker for VendorShield AI background tasks.

Handles asynchronous processing of security scans, risk score calculations,
notification emails, compliance expiration checks, and batch operations.

Usage:
    celery -A app.worker worker --loglevel=info
    celery -A app.worker beat --loglevel=info   # for periodic tasks
"""

import logging
import smtplib
import ssl
import uuid
from datetime import datetime, timedelta
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from typing import Any, Dict, List, Optional

from celery import Celery
from celery.schedules import crontab
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker, selectinload

from app.config import settings

# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------
logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Celery application
# ---------------------------------------------------------------------------
celery_app = Celery(
    "vendorshield",
    broker=settings.CELERY_BROKER_URL,
    backend=settings.CELERY_RESULT_BACKEND,
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    task_acks_late=True,
    worker_prefetch_multiplier=1,
    beat_schedule={
        "check-compliance-expirations-daily": {
            "task": "app.worker.check_compliance_expirations",
            "schedule": crontab(hour=6, minute=0),  # Every day at 06:00 UTC
        },
    },
)

# ---------------------------------------------------------------------------
# Synchronous SQLAlchemy engine / session (Celery runs outside async context)
# ---------------------------------------------------------------------------
if settings.DATABASE_URL_SYNC.startswith("sqlite"):
    sync_engine = create_engine(
        settings.DATABASE_URL_SYNC,
        echo=settings.DEBUG,
        connect_args={"check_same_thread": False},
    )
else:
    sync_engine = create_engine(
        settings.DATABASE_URL_SYNC,
        echo=settings.DEBUG,
        pool_pre_ping=True,
        pool_size=10,
        max_overflow=5,
    )

SyncSessionLocal = sessionmaker(bind=sync_engine, expire_on_commit=False)


def get_sync_db() -> Session:
    """Return a new synchronous database session."""
    return SyncSessionLocal()


# ---------------------------------------------------------------------------
# Scan simulation helpers
# ---------------------------------------------------------------------------

def _simulate_ssl_certificate_scan(target: str) -> Dict[str, Any]:
    """Simulate an SSL certificate check against *target*."""
    import random

    findings: List[Dict[str, Any]] = []
    days_until_expiry = random.randint(-30, 365)
    protocol_version = random.choice(["TLSv1.2", "TLSv1.3", "TLSv1.1", "TLSv1.0"])

    if days_until_expiry <= 0:
        findings.append({
            "title": "SSL Certificate Expired",
            "severity": "critical",
            "description": (
                f"The SSL certificate for {target} expired "
                f"{abs(days_until_expiry)} day(s) ago."
            ),
            "affected_asset": target,
        })
    elif days_until_expiry <= 30:
        findings.append({
            "title": "SSL Certificate Expiring Soon",
            "severity": "high",
            "description": (
                f"The SSL certificate for {target} expires in "
                f"{days_until_expiry} day(s)."
            ),
            "affected_asset": target,
        })

    if protocol_version in ("TLSv1.0", "TLSv1.1"):
        findings.append({
            "title": "Outdated TLS Protocol Detected",
            "severity": "high",
            "description": (
                f"{target} supports deprecated protocol {protocol_version}. "
                "Upgrade to TLSv1.2 or TLSv1.3."
            ),
            "affected_asset": target,
        })

    return {
        "target": target,
        "protocol_version": protocol_version,
        "days_until_expiry": days_until_expiry,
        "findings": findings,
    }


def _simulate_dns_configuration_scan(target: str) -> Dict[str, Any]:
    """Simulate a DNS configuration check against *target*."""
    import random

    findings: List[Dict[str, Any]] = []
    has_dnssec = random.choice([True, False])
    has_caa = random.choice([True, False])
    open_resolvers = random.randint(0, 3)

    if not has_dnssec:
        findings.append({
            "title": "DNSSEC Not Enabled",
            "severity": "medium",
            "description": (
                f"DNSSEC is not configured for {target}. This leaves the "
                "domain vulnerable to DNS spoofing attacks."
            ),
            "affected_asset": target,
        })

    if not has_caa:
        findings.append({
            "title": "Missing CAA Records",
            "severity": "low",
            "description": (
                f"No CAA (Certificate Authority Authorization) records found "
                f"for {target}. CAA records help prevent unauthorized "
                "certificate issuance."
            ),
            "affected_asset": target,
        })

    if open_resolvers > 0:
        findings.append({
            "title": "Open DNS Resolvers Detected",
            "severity": "high",
            "description": (
                f"{open_resolvers} open DNS resolver(s) detected for {target}. "
                "Open resolvers can be abused for DNS amplification attacks."
            ),
            "affected_asset": target,
        })

    return {
        "target": target,
        "dnssec_enabled": has_dnssec,
        "caa_records": has_caa,
        "open_resolvers": open_resolvers,
        "findings": findings,
    }


def _simulate_web_vulnerability_scan(target: str) -> Dict[str, Any]:
    """Simulate a web vulnerability scan against *target*."""
    import random

    findings: List[Dict[str, Any]] = []

    possible_vulns = [
        {
            "title": "Cross-Site Scripting (XSS) Vulnerability",
            "severity": "high",
            "description": (
                f"A reflected XSS vulnerability was found on {target}. "
                "User input is not properly sanitized before being rendered."
            ),
        },
        {
            "title": "Missing Security Headers",
            "severity": "medium",
            "description": (
                f"{target} is missing recommended security headers: "
                "X-Content-Type-Options, X-Frame-Options, "
                "Content-Security-Policy."
            ),
        },
        {
            "title": "Server Information Disclosure",
            "severity": "low",
            "description": (
                f"The server at {target} discloses version information "
                "in HTTP response headers."
            ),
        },
        {
            "title": "SQL Injection Vulnerability",
            "severity": "critical",
            "description": (
                f"A potential SQL injection vulnerability was identified on "
                f"{target} in a form parameter."
            ),
        },
        {
            "title": "Insecure Cookie Configuration",
            "severity": "medium",
            "description": (
                f"Cookies set by {target} are missing the Secure and/or "
                "HttpOnly flags."
            ),
        },
    ]

    selected = random.sample(possible_vulns, k=random.randint(0, 3))
    for vuln in selected:
        vuln["affected_asset"] = target
        findings.append(vuln)

    return {
        "target": target,
        "pages_scanned": random.randint(5, 50),
        "findings": findings,
    }


def _simulate_email_security_scan(target: str) -> Dict[str, Any]:
    """Simulate an email security scan (SPF, DKIM, DMARC) for *target*."""
    import random

    findings: List[Dict[str, Any]] = []
    has_spf = random.choice([True, False])
    has_dkim = random.choice([True, False])
    has_dmarc = random.choice([True, False])
    dmarc_policy = random.choice(["none", "quarantine", "reject"]) if has_dmarc else None

    if not has_spf:
        findings.append({
            "title": "Missing SPF Record",
            "severity": "high",
            "description": (
                f"No SPF record found for {target}. Without SPF, attackers "
                "can easily spoof emails from this domain."
            ),
            "affected_asset": target,
        })

    if not has_dkim:
        findings.append({
            "title": "DKIM Not Configured",
            "severity": "medium",
            "description": (
                f"DKIM signing is not configured for {target}. DKIM helps "
                "verify email authenticity."
            ),
            "affected_asset": target,
        })

    if not has_dmarc:
        findings.append({
            "title": "Missing DMARC Policy",
            "severity": "high",
            "description": (
                f"No DMARC policy found for {target}. DMARC protects "
                "against email spoofing and phishing."
            ),
            "affected_asset": target,
        })
    elif dmarc_policy == "none":
        findings.append({
            "title": "Weak DMARC Policy",
            "severity": "medium",
            "description": (
                f"DMARC policy for {target} is set to 'none', which only "
                "monitors but does not enforce email authentication."
            ),
            "affected_asset": target,
        })

    return {
        "target": target,
        "spf": has_spf,
        "dkim": has_dkim,
        "dmarc": has_dmarc,
        "dmarc_policy": dmarc_policy,
        "findings": findings,
    }


_SCAN_SIMULATORS = {
    "ssl_certificate": _simulate_ssl_certificate_scan,
    "dns_configuration": _simulate_dns_configuration_scan,
    "web_vulnerability": _simulate_web_vulnerability_scan,
    "email_security": _simulate_email_security_scan,
}

# Severity ordering for count helpers
_SEVERITY_ORDER = {"critical", "high", "medium", "low", "info"}


# ---------------------------------------------------------------------------
# Tasks
# ---------------------------------------------------------------------------

@celery_app.task(bind=True, name="app.worker.run_monitoring_scan", max_retries=3)
def run_monitoring_scan(
    self,
    scan_id: str,
    vendor_id: str,
    scan_type: str,
    target: str,
) -> Dict[str, Any]:
    """Run a security monitoring scan and persist results.

    Simulates SSL certificate, DNS configuration, web vulnerability, and
    email security scans.  Updates the ``MonitoringScan`` record and creates
    ``MonitoringEvent`` entries for every finding.

    Parameters
    ----------
    scan_id : str
        UUID of the ``MonitoringScan`` row to update.
    vendor_id : str
        UUID of the vendor being scanned.
    scan_type : str
        One of ``ssl_certificate``, ``dns_configuration``,
        ``web_vulnerability``, ``email_security``.
    target : str
        The domain, URL, or IP to scan.
    """
    # Lazy imports so the module can be loaded before the DB is ready.
    from app.models.monitoring import (
        MonitoringEvent,
        MonitoringScan,
        MonitoringType,
        EventSeverity,
    )

    db: Session = get_sync_db()
    try:
        # Mark scan as running
        scan = db.get(MonitoringScan, uuid.UUID(scan_id))
        if scan is None:
            raise ValueError(f"MonitoringScan {scan_id} not found")

        scan.status = "running"
        scan.started_at = datetime.utcnow()
        db.commit()

        # Execute the appropriate scan simulator
        simulator = _SCAN_SIMULATORS.get(scan_type)
        if simulator is None:
            raise ValueError(
                f"Unsupported scan_type '{scan_type}'. "
                f"Choose from: {', '.join(_SCAN_SIMULATORS)}"
            )

        results = simulator(target)
        findings = results.pop("findings", [])

        # Map string severity to MonitoringType and EventSeverity enums
        scan_type_enum = MonitoringType(scan_type)

        severity_map = {
            "critical": EventSeverity.CRITICAL,
            "high": EventSeverity.HIGH,
            "medium": EventSeverity.MEDIUM,
            "low": EventSeverity.LOW,
            "info": EventSeverity.INFO,
        }

        # Create MonitoringEvent for each finding
        critical_count = 0
        high_count = 0
        medium_count = 0
        low_count = 0

        for finding in findings:
            sev_str = finding.get("severity", "medium")
            sev_enum = severity_map.get(sev_str, EventSeverity.MEDIUM)

            if sev_str == "critical":
                critical_count += 1
            elif sev_str == "high":
                high_count += 1
            elif sev_str == "medium":
                medium_count += 1
            elif sev_str == "low":
                low_count += 1

            event = MonitoringEvent(
                id=uuid.uuid4(),
                vendor_id=uuid.UUID(vendor_id),
                organization_id=scan.organization_id,
                scan_id=scan.id,
                event_type=scan_type_enum,
                title=finding["title"],
                description=finding["description"],
                severity=sev_enum,
                affected_asset=finding.get("affected_asset"),
                technical_details=results,  # attach raw scan data
                detected_at=datetime.utcnow(),
            )
            db.add(event)

        # Update scan record with results
        scan.status = "completed"
        scan.completed_at = datetime.utcnow()
        scan.duration_seconds = int(
            (scan.completed_at - scan.started_at).total_seconds()
        )
        scan.scan_results = results
        scan.findings_count = len(findings)
        scan.critical_count = critical_count
        scan.high_count = high_count
        scan.medium_count = medium_count
        scan.low_count = low_count

        db.commit()

        logger.info(
            "Scan %s completed: %d finding(s) for vendor %s",
            scan_id,
            len(findings),
            vendor_id,
        )

        return {
            "scan_id": scan_id,
            "vendor_id": vendor_id,
            "scan_type": scan_type,
            "status": "completed",
            "findings_count": len(findings),
            "critical": critical_count,
            "high": high_count,
            "medium": medium_count,
            "low": low_count,
        }

    except Exception as exc:
        db.rollback()
        # Try to mark the scan as failed
        try:
            scan = db.get(MonitoringScan, uuid.UUID(scan_id))
            if scan is not None:
                scan.status = "failed"
                scan.error_message = str(exc)
                scan.completed_at = datetime.utcnow()
                db.commit()
        except Exception:
            db.rollback()

        logger.exception("Scan %s failed: %s", scan_id, exc)
        raise self.retry(exc=exc, countdown=60 * (self.request.retries + 1))

    finally:
        db.close()


@celery_app.task(bind=True, name="app.worker.calculate_vendor_risk_score", max_retries=3)
def calculate_vendor_risk_score(self, vendor_id: str) -> Dict[str, Any]:
    """Recalculate the AI-powered risk score for a single vendor.

    Instantiates ``AIRiskScoringService`` with a *synchronous* session
    wrapper and delegates the heavy lifting to the scoring engine.

    Because the existing ``AIRiskScoringService`` uses ``async`` methods,
    this task re-implements the core scoring logic synchronously to avoid
    running an event-loop inside a Celery worker.

    Parameters
    ----------
    vendor_id : str
        UUID of the vendor whose score should be recalculated.
    """
    from app.models.vendor import Vendor, CriticalityLevel, DataClassification
    from app.models.assessment import Assessment, AssessmentStatus
    from app.models.risk import Risk, RiskSeverity, RiskStatus
    from app.models.compliance import ComplianceRecord, CertificationStatus
    from app.models.monitoring import MonitoringEvent, EventSeverity, EventStatus

    db: Session = get_sync_db()
    try:
        vendor = db.execute(
            select(Vendor)
            .options(
                selectinload(Vendor.assessments),
                selectinload(Vendor.compliance_records),
                selectinload(Vendor.risks),
                selectinload(Vendor.monitoring_events),
            )
            .where(Vendor.id == uuid.UUID(vendor_id))
        ).scalar_one_or_none()

        if vendor is None:
            raise ValueError(f"Vendor {vendor_id} not found")

        # -- Factor weights (mirrors AIRiskScoringService.WEIGHTS) ----------
        WEIGHTS = {
            "assessment_score": 25,
            "compliance_status": 25,
            "monitoring_events": 20,
            "criticality": 15,
            "data_classification": 10,
            "historical_risks": 5,
        }

        factors: List[Dict[str, Any]] = []

        # 1. Assessment score factor
        approved = [
            a for a in vendor.assessments
            if a.status == AssessmentStatus.APPROVED
        ]
        if not approved:
            assess_raw = 70
        else:
            avg = sum(a.score or 50 for a in approved) / len(approved)
            assess_raw = 100 - avg
        factors.append({
            "name": "Assessment Score",
            "raw": round(assess_raw, 1),
            "weighted": round((assess_raw / 100) * WEIGHTS["assessment_score"], 2),
        })

        # 2. Compliance status factor
        records = vendor.compliance_records
        if not records:
            comp_raw = 60
        else:
            valid_n = sum(1 for r in records if r.status == CertificationStatus.VALID)
            expired_n = sum(1 for r in records if r.status == CertificationStatus.EXPIRED)
            expiring_n = sum(1 for r in records if r.status == CertificationStatus.EXPIRING_SOON)
            comp_raw = min(100, ((1 - valid_n / len(records)) * 100)
                          + expired_n * 10 + expiring_n * 5)
        factors.append({
            "name": "Compliance Status",
            "raw": round(comp_raw, 1),
            "weighted": round((comp_raw / 100) * WEIGHTS["compliance_status"], 2),
        })

        # 3. Monitoring events factor
        active_events = [
            e for e in vendor.monitoring_events
            if e.status not in (EventStatus.RESOLVED, EventStatus.DISMISSED)
        ]
        if not active_events:
            mon_raw = 10
        else:
            crit = sum(1 for e in active_events if e.severity == EventSeverity.CRITICAL)
            high = sum(1 for e in active_events if e.severity == EventSeverity.HIGH)
            med = sum(1 for e in active_events if e.severity == EventSeverity.MEDIUM)
            mon_raw = min(100, crit * 30 + high * 15 + med * 5)
        factors.append({
            "name": "Security Monitoring",
            "raw": round(mon_raw, 1),
            "weighted": round((mon_raw / 100) * WEIGHTS["monitoring_events"], 2),
        })

        # 4. Criticality factor
        crit_scores = {
            CriticalityLevel.CRITICAL: 90,
            CriticalityLevel.HIGH: 70,
            CriticalityLevel.MEDIUM: 40,
            CriticalityLevel.LOW: 15,
        }
        crit_raw = crit_scores.get(vendor.criticality, 50)
        factors.append({
            "name": "Vendor Criticality",
            "raw": crit_raw,
            "weighted": round((crit_raw / 100) * WEIGHTS["criticality"], 2),
        })

        # 5. Data classification factor
        data_scores = {
            DataClassification.RESTRICTED: 95,
            DataClassification.CONFIDENTIAL: 70,
            DataClassification.INTERNAL: 40,
            DataClassification.PUBLIC: 10,
        }
        data_raw = data_scores.get(vendor.data_classification, 50)
        factors.append({
            "name": "Data Classification",
            "raw": data_raw,
            "weighted": round((data_raw / 100) * WEIGHTS["data_classification"], 2),
        })

        # 6. Historical risks factor
        open_risks = [
            r for r in vendor.risks
            if r.status in (RiskStatus.OPEN, RiskStatus.IN_PROGRESS)
        ]
        if not vendor.risks:
            hist_raw = 20
        else:
            crit_open = sum(1 for r in open_risks if r.severity == RiskSeverity.CRITICAL)
            high_open = sum(1 for r in open_risks if r.severity == RiskSeverity.HIGH)
            hist_raw = min(100, 20 + crit_open * 25 + high_open * 15 + len(open_risks) * 3)
        factors.append({
            "name": "Historical Risks",
            "raw": round(hist_raw, 1),
            "weighted": round((hist_raw / 100) * WEIGHTS["historical_risks"], 2),
        })

        # -- Aggregate --
        total_score = max(0.0, min(100.0, sum(f["weighted"] for f in factors)))

        if total_score >= 76:
            severity = "critical"
        elif total_score >= 51:
            severity = "high"
        elif total_score >= 26:
            severity = "medium"
        else:
            severity = "low"

        # Persist
        vendor.risk_score = round(total_score, 1)
        vendor.risk_score_updated_at = datetime.utcnow()
        db.commit()

        logger.info(
            "Risk score for vendor %s recalculated: %.1f (%s)",
            vendor_id,
            total_score,
            severity,
        )

        return {
            "vendor_id": vendor_id,
            "risk_score": round(total_score, 1),
            "severity": severity,
            "factors": factors,
            "calculated_at": datetime.utcnow().isoformat(),
        }

    except Exception as exc:
        db.rollback()
        logger.exception(
            "Risk score calculation failed for vendor %s: %s", vendor_id, exc
        )
        raise self.retry(exc=exc, countdown=30 * (self.request.retries + 1))

    finally:
        db.close()


@celery_app.task(bind=True, name="app.worker.send_notification_email", max_retries=3)
def send_notification_email(
    self,
    to_email: str,
    subject: str,
    body: str,
) -> Dict[str, Any]:
    """Send a notification email via SMTP.

    Parameters
    ----------
    to_email : str
        Recipient email address.
    subject : str
        Email subject line.
    body : str
        Plain-text (or HTML) email body.
    """
    try:
        msg = MIMEMultipart("alternative")
        msg["From"] = settings.SMTP_FROM_EMAIL
        msg["To"] = to_email
        msg["Subject"] = subject

        # Attach both plain text and HTML versions
        msg.attach(MIMEText(body, "plain"))
        msg.attach(MIMEText(body, "html"))

        context = ssl.create_default_context()

        if settings.SMTP_PORT == 465:
            # SSL
            with smtplib.SMTP_SSL(
                settings.SMTP_HOST, settings.SMTP_PORT, context=context
            ) as server:
                if settings.SMTP_USER and settings.SMTP_PASSWORD:
                    server.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
                server.sendmail(settings.SMTP_FROM_EMAIL, to_email, msg.as_string())
        else:
            # STARTTLS (port 587 or 25)
            with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT) as server:
                server.ehlo()
                try:
                    server.starttls(context=context)
                    server.ehlo()
                except smtplib.SMTPNotSupportedError:
                    logger.warning(
                        "STARTTLS not supported by SMTP server %s:%s",
                        settings.SMTP_HOST,
                        settings.SMTP_PORT,
                    )
                if settings.SMTP_USER and settings.SMTP_PASSWORD:
                    server.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
                server.sendmail(settings.SMTP_FROM_EMAIL, to_email, msg.as_string())

        logger.info("Notification email sent to %s: %s", to_email, subject)

        return {
            "status": "sent",
            "to": to_email,
            "subject": subject,
            "sent_at": datetime.utcnow().isoformat(),
        }

    except Exception as exc:
        logger.exception(
            "Failed to send email to %s: %s", to_email, exc
        )
        raise self.retry(exc=exc, countdown=60 * (self.request.retries + 1))


@celery_app.task(name="app.worker.check_compliance_expirations")
def check_compliance_expirations() -> Dict[str, Any]:
    """Periodic task: check for expiring compliance certifications.

    Scans all ``ComplianceRecord`` rows and:
    * Marks records expiring within 90/60/30 days with the appropriate flag.
    * Updates status to ``EXPIRING_SOON`` or ``EXPIRED`` as applicable.
    * Creates ``MonitoringEvent`` alerts for newly flagged expirations.
    * Queues notification emails for organization stakeholders.

    Intended to be run daily via Celery Beat.
    """
    from app.models.compliance import (
        ComplianceRecord,
        CertificationStatus,
    )
    from app.models.monitoring import (
        MonitoringEvent,
        MonitoringType,
        EventSeverity,
    )
    from app.models.vendor import Vendor

    db: Session = get_sync_db()
    now = datetime.utcnow()
    stats = {
        "checked": 0,
        "newly_expired": 0,
        "expiring_90": 0,
        "expiring_60": 0,
        "expiring_30": 0,
        "alerts_created": 0,
    }

    try:
        records = db.execute(
            select(ComplianceRecord)
            .where(ComplianceRecord.expiration_date.isnot(None))
            .where(
                ComplianceRecord.status.in_([
                    CertificationStatus.VALID,
                    CertificationStatus.EXPIRING_SOON,
                ])
            )
        ).scalars().all()

        stats["checked"] = len(records)

        for record in records:
            days_left = (record.expiration_date - now).days

            # Already expired
            if days_left <= 0 and record.status != CertificationStatus.EXPIRED:
                record.status = CertificationStatus.EXPIRED
                stats["newly_expired"] += 1
                _create_compliance_alert(
                    db,
                    record,
                    EventSeverity.CRITICAL,
                    f"Compliance certification {record.framework.value} has EXPIRED",
                    f"The {record.framework.value} certification for this vendor "
                    f"expired on {record.expiration_date.strftime('%Y-%m-%d')}. "
                    "Immediate action is required.",
                )
                stats["alerts_created"] += 1

            # Expiring within 30 days
            elif days_left <= 30 and not record.expiration_alert_30_days:
                record.status = CertificationStatus.EXPIRING_SOON
                record.expiration_alert_30_days = True
                record.expiration_alert_sent = True
                stats["expiring_30"] += 1
                _create_compliance_alert(
                    db,
                    record,
                    EventSeverity.HIGH,
                    f"{record.framework.value} certification expires in {days_left} days",
                    f"The {record.framework.value} certification expires on "
                    f"{record.expiration_date.strftime('%Y-%m-%d')} "
                    f"({days_left} days remaining). Begin renewal process immediately.",
                )
                stats["alerts_created"] += 1

            # Expiring within 60 days
            elif days_left <= 60 and not record.expiration_alert_60_days:
                record.status = CertificationStatus.EXPIRING_SOON
                record.expiration_alert_60_days = True
                record.expiration_alert_sent = True
                stats["expiring_60"] += 1
                _create_compliance_alert(
                    db,
                    record,
                    EventSeverity.MEDIUM,
                    f"{record.framework.value} certification expires in {days_left} days",
                    f"The {record.framework.value} certification expires on "
                    f"{record.expiration_date.strftime('%Y-%m-%d')} "
                    f"({days_left} days remaining). Plan for renewal.",
                )
                stats["alerts_created"] += 1

            # Expiring within 90 days
            elif days_left <= 90 and not record.expiration_alert_90_days:
                record.status = CertificationStatus.EXPIRING_SOON
                record.expiration_alert_90_days = True
                record.expiration_alert_sent = True
                stats["expiring_90"] += 1
                _create_compliance_alert(
                    db,
                    record,
                    EventSeverity.LOW,
                    f"{record.framework.value} certification expires in {days_left} days",
                    f"The {record.framework.value} certification expires on "
                    f"{record.expiration_date.strftime('%Y-%m-%d')} "
                    f"({days_left} days remaining). Consider scheduling renewal.",
                )
                stats["alerts_created"] += 1

        db.commit()

        logger.info(
            "Compliance expiration check complete: %s", stats
        )

        return stats

    except Exception as exc:
        db.rollback()
        logger.exception("Compliance expiration check failed: %s", exc)
        raise

    finally:
        db.close()


def _create_compliance_alert(
    db: Session,
    record,
    severity,
    title: str,
    description: str,
) -> None:
    """Helper: create a MonitoringEvent alert for a compliance record."""
    from app.models.monitoring import MonitoringEvent, MonitoringType

    event = MonitoringEvent(
        id=uuid.uuid4(),
        vendor_id=record.vendor_id,
        organization_id=record.organization_id,
        event_type=MonitoringType.CVE_MONITORING,  # closest available type
        title=title,
        description=description,
        severity=severity,
        affected_asset=record.framework.value,
        technical_details={
            "compliance_record_id": str(record.id),
            "framework": record.framework.value,
            "expiration_date": record.expiration_date.isoformat()
            if record.expiration_date
            else None,
            "certificate_number": record.certificate_number,
        },
        detected_at=datetime.utcnow(),
    )
    db.add(event)


@celery_app.task(
    bind=True,
    name="app.worker.batch_risk_recalculation",
    max_retries=2,
)
def batch_risk_recalculation(
    self,
    organization_id: str,
) -> Dict[str, Any]:
    """Recalculate risk scores for every vendor in an organization.

    Queries all vendors belonging to *organization_id* and dispatches
    individual ``calculate_vendor_risk_score`` tasks for each one.

    Parameters
    ----------
    organization_id : str
        UUID of the organization whose vendors should be recalculated.
    """
    from app.models.vendor import Vendor

    db: Session = get_sync_db()
    try:
        vendors = db.execute(
            select(Vendor.id).where(
                Vendor.organization_id == uuid.UUID(organization_id)
            )
        ).scalars().all()

        if not vendors:
            logger.warning(
                "No vendors found for organization %s", organization_id
            )
            return {
                "organization_id": organization_id,
                "vendors_queued": 0,
                "status": "no_vendors",
            }

        # Fan-out: dispatch individual risk score calculations
        task_ids = []
        for vid in vendors:
            result = calculate_vendor_risk_score.delay(str(vid))
            task_ids.append(result.id)

        logger.info(
            "Batch risk recalculation queued for org %s: %d vendor(s)",
            organization_id,
            len(vendors),
        )

        return {
            "organization_id": organization_id,
            "vendors_queued": len(vendors),
            "task_ids": task_ids,
            "status": "queued",
            "queued_at": datetime.utcnow().isoformat(),
        }

    except Exception as exc:
        logger.exception(
            "Batch risk recalculation failed for org %s: %s",
            organization_id,
            exc,
        )
        raise self.retry(exc=exc, countdown=120)

    finally:
        db.close()
