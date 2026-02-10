"""Pre-built questionnaire templates for vendor assessments.

Implements FR-QM-001: SIG Lite, SIG Core, CAIQ, and VendorShield Standard templates.
"""

# VendorShield Standard - 20 questions (already in assessments.py, canonical copy here)
VENDORSHIELD_STANDARD_QUESTIONS = [
    {"section": "Security Governance", "category": "Policies", "question_text": "Does your organization have a formal information security policy?", "question_type": "boolean", "weight": 3, "compliance_frameworks": ["soc2:CC1.1", "iso27001:A.5.1"]},
    {"section": "Security Governance", "category": "Policies", "question_text": "How often are security policies reviewed and updated?", "question_type": "single_choice", "options": ["Annually", "Bi-annually", "Quarterly", "Never"], "weight": 2, "compliance_frameworks": ["soc2:CC1.2"]},
    {"section": "Security Governance", "category": "Risk Management", "question_text": "Do you have a formal risk assessment process?", "question_type": "boolean", "weight": 3, "compliance_frameworks": ["soc2:CC3.1", "iso27001:A.8.2"]},
    {"section": "Access Control", "category": "Authentication", "question_text": "Is multi-factor authentication (MFA) required for all users?", "question_type": "boolean", "weight": 3, "compliance_frameworks": ["soc2:CC6.1", "iso27001:A.9.4"]},
    {"section": "Access Control", "category": "Authentication", "question_text": "Describe your password policy requirements.", "question_type": "text", "weight": 2, "compliance_frameworks": ["soc2:CC6.1"]},
    {"section": "Access Control", "category": "Authorization", "question_text": "Do you implement role-based access control (RBAC)?", "question_type": "boolean", "weight": 2, "compliance_frameworks": ["soc2:CC6.3", "iso27001:A.9.2"]},
    {"section": "Data Protection", "category": "Encryption", "question_text": "Is data encrypted at rest?", "question_type": "boolean", "weight": 3, "requires_evidence": True, "compliance_frameworks": ["soc2:CC6.7", "iso27001:A.10.1", "hipaa:164.312(a)(2)(iv)", "pci_dss:3.4"]},
    {"section": "Data Protection", "category": "Encryption", "question_text": "Is data encrypted in transit using TLS 1.2 or higher?", "question_type": "boolean", "weight": 3, "compliance_frameworks": ["soc2:CC6.7", "iso27001:A.10.1", "pci_dss:4.1"]},
    {"section": "Data Protection", "category": "Data Handling", "question_text": "Do you have a data classification policy?", "question_type": "boolean", "weight": 2, "compliance_frameworks": ["soc2:CC6.5", "iso27001:A.8.2"]},
    {"section": "Data Protection", "category": "Data Handling", "question_text": "What is your data retention policy?", "question_type": "text", "weight": 2, "compliance_frameworks": ["soc2:CC6.5"]},
    {"section": "Incident Response", "category": "Planning", "question_text": "Do you have a documented incident response plan?", "question_type": "boolean", "weight": 3, "requires_evidence": True, "compliance_frameworks": ["soc2:CC7.3", "iso27001:A.16.1", "hipaa:164.308(a)(6)"]},
    {"section": "Incident Response", "category": "Planning", "question_text": "How quickly can you notify customers of a security incident?", "question_type": "single_choice", "options": ["Within 24 hours", "Within 48 hours", "Within 72 hours", "More than 72 hours"], "weight": 3, "compliance_frameworks": ["soc2:CC7.4"]},
    {"section": "Business Continuity", "category": "Backup", "question_text": "Are backups performed regularly and tested?", "question_type": "boolean", "weight": 2, "compliance_frameworks": ["soc2:A1.2", "iso27001:A.12.3"]},
    {"section": "Business Continuity", "category": "Disaster Recovery", "question_text": "Do you have a disaster recovery plan?", "question_type": "boolean", "weight": 2, "requires_evidence": True, "compliance_frameworks": ["soc2:A1.2", "iso27001:A.17.1"]},
    {"section": "Compliance", "category": "Certifications", "question_text": "What security certifications does your organization hold?", "question_type": "multi_choice", "options": ["SOC 2 Type II", "ISO 27001", "PCI DSS", "HIPAA", "None"], "weight": 3, "compliance_frameworks": ["soc2", "iso27001", "pci_dss", "hipaa"]},
    {"section": "Compliance", "category": "Audits", "question_text": "When was your last third-party security audit?", "question_type": "text", "weight": 2, "compliance_frameworks": ["soc2:CC4.1"]},
    {"section": "Vendor Management", "category": "Third Parties", "question_text": "Do you assess the security of your subcontractors and vendors?", "question_type": "boolean", "weight": 2, "compliance_frameworks": ["soc2:CC9.2", "iso27001:A.15.1"]},
    {"section": "Physical Security", "category": "Data Centers", "question_text": "Where is your data hosted and what physical security controls are in place?", "question_type": "text", "weight": 2, "compliance_frameworks": ["soc2:CC6.4", "iso27001:A.11.1"]},
    {"section": "Employee Security", "category": "Training", "question_text": "Do employees receive regular security awareness training?", "question_type": "boolean", "weight": 2, "compliance_frameworks": ["soc2:CC1.4", "iso27001:A.7.2"]},
    {"section": "Employee Security", "category": "Background Checks", "question_text": "Are background checks performed on employees with access to customer data?", "question_type": "boolean", "weight": 2, "compliance_frameworks": ["soc2:CC1.4", "iso27001:A.7.1"]},
]

# SIG Lite - Standardized Information Gathering (Lite version - ~30 key questions)
SIG_LITE_QUESTIONS = [
    # Enterprise Risk Management
    {"section": "Enterprise Risk Management", "category": "Risk Program", "question_text": "Does your organization have a documented enterprise risk management program?", "question_type": "boolean", "weight": 3, "compliance_frameworks": ["soc2:CC3.1"]},
    {"section": "Enterprise Risk Management", "category": "Risk Program", "question_text": "Is there a designated individual responsible for information security?", "question_type": "boolean", "weight": 3, "compliance_frameworks": ["soc2:CC1.2", "iso27001:A.6.1"]},
    {"section": "Enterprise Risk Management", "category": "Risk Assessment", "question_text": "Are risk assessments performed at least annually?", "question_type": "boolean", "weight": 2, "compliance_frameworks": ["soc2:CC3.2", "iso27001:A.8.2"]},
    # Security Policy
    {"section": "Security Policy", "category": "Policies", "question_text": "Do you maintain a comprehensive set of information security policies?", "question_type": "boolean", "weight": 3, "compliance_frameworks": ["soc2:CC1.1", "iso27001:A.5.1"]},
    {"section": "Security Policy", "category": "Policies", "question_text": "Are security policies communicated to all employees and contractors?", "question_type": "boolean", "weight": 2, "compliance_frameworks": ["soc2:CC1.4"]},
    # Organizational Security
    {"section": "Organizational Security", "category": "Organization", "question_text": "Is there a separation of duties for critical security functions?", "question_type": "boolean", "weight": 2, "compliance_frameworks": ["soc2:CC6.3"]},
    {"section": "Organizational Security", "category": "Organization", "question_text": "Are security roles and responsibilities formally defined?", "question_type": "boolean", "weight": 2, "compliance_frameworks": ["iso27001:A.6.1"]},
    # Asset and Info Management
    {"section": "Asset Management", "category": "Data Classification", "question_text": "Is there an asset inventory maintained for information assets?", "question_type": "boolean", "weight": 2, "compliance_frameworks": ["iso27001:A.8.1"]},
    {"section": "Asset Management", "category": "Data Classification", "question_text": "Is data classified based on sensitivity and criticality?", "question_type": "boolean", "weight": 3, "compliance_frameworks": ["soc2:CC6.5", "iso27001:A.8.2"]},
    # Human Resource Security
    {"section": "Human Resource Security", "category": "Personnel", "question_text": "Are background checks performed prior to employment?", "question_type": "boolean", "weight": 2, "compliance_frameworks": ["soc2:CC1.4", "iso27001:A.7.1"]},
    {"section": "Human Resource Security", "category": "Personnel", "question_text": "Is security awareness training mandatory for all employees?", "question_type": "boolean", "weight": 2, "compliance_frameworks": ["soc2:CC1.4", "iso27001:A.7.2"]},
    {"section": "Human Resource Security", "category": "Termination", "question_text": "Is access revoked immediately upon employee termination?", "question_type": "boolean", "weight": 3, "compliance_frameworks": ["soc2:CC6.2", "iso27001:A.7.3"]},
    # Physical and Environmental
    {"section": "Physical Security", "category": "Facilities", "question_text": "Are physical access controls implemented for data processing facilities?", "question_type": "boolean", "weight": 2, "compliance_frameworks": ["soc2:CC6.4", "iso27001:A.11.1"]},
    # IT Operations Management
    {"section": "IT Operations", "category": "Change Management", "question_text": "Is there a formal change management process?", "question_type": "boolean", "weight": 2, "compliance_frameworks": ["soc2:CC8.1", "iso27001:A.12.1"]},
    {"section": "IT Operations", "category": "Malware", "question_text": "Is anti-malware software deployed and kept current?", "question_type": "boolean", "weight": 2, "compliance_frameworks": ["iso27001:A.12.2"]},
    {"section": "IT Operations", "category": "Logging", "question_text": "Are security events logged and monitored?", "question_type": "boolean", "weight": 3, "compliance_frameworks": ["soc2:CC7.1", "iso27001:A.12.4"]},
    # Access Control
    {"section": "Access Control", "category": "Authentication", "question_text": "Is multi-factor authentication required for remote access?", "question_type": "boolean", "weight": 3, "compliance_frameworks": ["soc2:CC6.1", "iso27001:A.9.4"]},
    {"section": "Access Control", "category": "Access Review", "question_text": "Are user access rights reviewed periodically?", "question_type": "boolean", "weight": 2, "compliance_frameworks": ["soc2:CC6.2", "iso27001:A.9.2"]},
    {"section": "Access Control", "category": "Privileged Access", "question_text": "Is privileged access managed and monitored separately?", "question_type": "boolean", "weight": 3, "compliance_frameworks": ["soc2:CC6.3"]},
    # Application Security
    {"section": "Application Security", "category": "SDLC", "question_text": "Is a secure software development lifecycle (SDLC) followed?", "question_type": "boolean", "weight": 2, "compliance_frameworks": ["soc2:CC8.1", "iso27001:A.14.2"]},
    {"section": "Application Security", "category": "Testing", "question_text": "Are applications tested for vulnerabilities before deployment?", "question_type": "boolean", "weight": 3, "compliance_frameworks": ["soc2:CC8.1"]},
    # Encryption
    {"section": "Cryptography", "category": "Encryption", "question_text": "Is sensitive data encrypted at rest and in transit?", "question_type": "boolean", "weight": 3, "requires_evidence": True, "compliance_frameworks": ["soc2:CC6.7", "iso27001:A.10.1", "pci_dss:3.4"]},
    {"section": "Cryptography", "category": "Key Management", "question_text": "Are encryption keys managed in accordance with industry standards?", "question_type": "boolean", "weight": 2, "compliance_frameworks": ["pci_dss:3.5"]},
    # Incident Management
    {"section": "Incident Management", "category": "Response", "question_text": "Is there a documented incident response plan?", "question_type": "boolean", "weight": 3, "requires_evidence": True, "compliance_frameworks": ["soc2:CC7.3", "iso27001:A.16.1"]},
    {"section": "Incident Management", "category": "Notification", "question_text": "Can you notify affected parties within 72 hours of a confirmed breach?", "question_type": "boolean", "weight": 3, "compliance_frameworks": ["soc2:CC7.4"]},
    # Business Continuity
    {"section": "Business Continuity", "category": "BCP", "question_text": "Is there a business continuity plan that is tested annually?", "question_type": "boolean", "weight": 2, "requires_evidence": True, "compliance_frameworks": ["soc2:A1.2", "iso27001:A.17.1"]},
    {"section": "Business Continuity", "category": "Backup", "question_text": "Are backups performed, encrypted, and tested regularly?", "question_type": "boolean", "weight": 2, "compliance_frameworks": ["soc2:A1.2", "iso27001:A.12.3"]},
    # Compliance
    {"section": "Compliance", "category": "Legal", "question_text": "Are there processes to comply with applicable legal and regulatory requirements?", "question_type": "boolean", "weight": 2, "compliance_frameworks": ["iso27001:A.18.1"]},
    {"section": "Compliance", "category": "Privacy", "question_text": "Is there a privacy policy that addresses the handling of personal data?", "question_type": "boolean", "weight": 3, "compliance_frameworks": ["hipaa:164.530"]},
    # Third Party Management
    {"section": "Third Party Management", "category": "Vendors", "question_text": "Do you perform security assessments of your subcontractors and third parties?", "question_type": "boolean", "weight": 2, "compliance_frameworks": ["soc2:CC9.2", "iso27001:A.15.1"]},
]

# CAIQ - Consensus Assessments Initiative Questionnaire (Cloud Security Alliance)
CAIQ_QUESTIONS = [
    # Application & Interface Security
    {"section": "Application & Interface Security", "category": "AIS", "question_text": "Do you use industry standards (e.g., OWASP) to build secure applications?", "question_type": "boolean", "weight": 3, "compliance_frameworks": ["soc2:CC8.1"]},
    {"section": "Application & Interface Security", "category": "AIS", "question_text": "Do you perform application security testing (SAST/DAST) prior to deployment?", "question_type": "boolean", "weight": 3, "compliance_frameworks": ["soc2:CC8.1"]},
    {"section": "Application & Interface Security", "category": "AIS", "question_text": "Are APIs secured with authentication, authorization, and input validation?", "question_type": "boolean", "weight": 3, "compliance_frameworks": ["soc2:CC6.1"]},
    # Audit Assurance & Compliance
    {"section": "Audit Assurance & Compliance", "category": "AAC", "question_text": "Are independent security audits conducted at least annually?", "question_type": "boolean", "weight": 2, "requires_evidence": True, "compliance_frameworks": ["soc2:CC4.1"]},
    {"section": "Audit Assurance & Compliance", "category": "AAC", "question_text": "Do you provide audit reports (e.g., SOC 2) to customers upon request?", "question_type": "boolean", "weight": 2, "compliance_frameworks": ["soc2:CC4.1"]},
    # Business Continuity Management
    {"section": "Business Continuity", "category": "BCR", "question_text": "Is a business continuity plan in place and tested at least annually?", "question_type": "boolean", "weight": 2, "requires_evidence": True, "compliance_frameworks": ["soc2:A1.2", "iso27001:A.17.1"]},
    {"section": "Business Continuity", "category": "BCR", "question_text": "Are RTOs and RPOs defined for critical services?", "question_type": "boolean", "weight": 2, "compliance_frameworks": ["soc2:A1.2"]},
    # Change Control & Configuration
    {"section": "Change Control", "category": "CCC", "question_text": "Is there a formal change management process for production systems?", "question_type": "boolean", "weight": 2, "compliance_frameworks": ["soc2:CC8.1"]},
    {"section": "Change Control", "category": "CCC", "question_text": "Are production changes tested in a separate environment before deployment?", "question_type": "boolean", "weight": 2, "compliance_frameworks": ["soc2:CC8.1"]},
    # Data Security & Information Lifecycle
    {"section": "Data Security", "category": "DSI", "question_text": "Is customer data classified and handled according to classification levels?", "question_type": "boolean", "weight": 3, "compliance_frameworks": ["soc2:CC6.5", "iso27001:A.8.2"]},
    {"section": "Data Security", "category": "DSI", "question_text": "Is data encrypted at rest using AES-256 or equivalent?", "question_type": "boolean", "weight": 3, "requires_evidence": True, "compliance_frameworks": ["soc2:CC6.7", "pci_dss:3.4"]},
    {"section": "Data Security", "category": "DSI", "question_text": "Is data encrypted in transit using TLS 1.2+?", "question_type": "boolean", "weight": 3, "compliance_frameworks": ["soc2:CC6.7", "pci_dss:4.1"]},
    {"section": "Data Security", "category": "DSI", "question_text": "Are there processes for secure data disposal/deletion?", "question_type": "boolean", "weight": 2, "compliance_frameworks": ["iso27001:A.8.3"]},
    # Datacenter Security
    {"section": "Datacenter Security", "category": "DCS", "question_text": "Are data centers protected by physical access controls (biometric, key card)?", "question_type": "boolean", "weight": 2, "compliance_frameworks": ["soc2:CC6.4", "iso27001:A.11.1"]},
    {"section": "Datacenter Security", "category": "DCS", "question_text": "Are environmental controls (fire suppression, HVAC, UPS) in place?", "question_type": "boolean", "weight": 2, "compliance_frameworks": ["iso27001:A.11.2"]},
    # Encryption & Key Management
    {"section": "Encryption & Key Management", "category": "EKM", "question_text": "Are encryption keys stored separately from encrypted data?", "question_type": "boolean", "weight": 3, "compliance_frameworks": ["pci_dss:3.5"]},
    {"section": "Encryption & Key Management", "category": "EKM", "question_text": "Is there a key rotation policy enforced regularly?", "question_type": "boolean", "weight": 2, "compliance_frameworks": ["pci_dss:3.6"]},
    # Governance and Risk Management
    {"section": "Governance & Risk", "category": "GRM", "question_text": "Is there a dedicated information security team or function?", "question_type": "boolean", "weight": 2, "compliance_frameworks": ["soc2:CC1.2", "iso27001:A.6.1"]},
    {"section": "Governance & Risk", "category": "GRM", "question_text": "Are risk assessments performed regularly and tracked to remediation?", "question_type": "boolean", "weight": 3, "compliance_frameworks": ["soc2:CC3.2"]},
    # Human Resources
    {"section": "Human Resources", "category": "HRS", "question_text": "Are all employees required to complete security awareness training?", "question_type": "boolean", "weight": 2, "compliance_frameworks": ["soc2:CC1.4", "iso27001:A.7.2"]},
    {"section": "Human Resources", "category": "HRS", "question_text": "Are background checks conducted for employees with access to customer data?", "question_type": "boolean", "weight": 2, "compliance_frameworks": ["soc2:CC1.4"]},
    # Identity & Access Management
    {"section": "Identity & Access Management", "category": "IAM", "question_text": "Is multi-factor authentication enforced for all administrative access?", "question_type": "boolean", "weight": 3, "compliance_frameworks": ["soc2:CC6.1", "iso27001:A.9.4"]},
    {"section": "Identity & Access Management", "category": "IAM", "question_text": "Are access rights based on the principle of least privilege?", "question_type": "boolean", "weight": 3, "compliance_frameworks": ["soc2:CC6.3", "iso27001:A.9.1"]},
    {"section": "Identity & Access Management", "category": "IAM", "question_text": "Are user access reviews conducted at least quarterly?", "question_type": "boolean", "weight": 2, "compliance_frameworks": ["soc2:CC6.2"]},
    # Infrastructure & Virtualization
    {"section": "Infrastructure Security", "category": "IVS", "question_text": "Are network environments segmented to isolate customer data?", "question_type": "boolean", "weight": 3, "compliance_frameworks": ["pci_dss:1.3"]},
    {"section": "Infrastructure Security", "category": "IVS", "question_text": "Are intrusion detection/prevention systems (IDS/IPS) deployed?", "question_type": "boolean", "weight": 2, "compliance_frameworks": ["soc2:CC7.1"]},
    {"section": "Infrastructure Security", "category": "IVS", "question_text": "Are vulnerability scans performed at least quarterly?", "question_type": "boolean", "weight": 2, "compliance_frameworks": ["pci_dss:11.2"]},
    # Security Incident Management
    {"section": "Security Incident Management", "category": "SEF", "question_text": "Is there a documented security incident response plan?", "question_type": "boolean", "weight": 3, "requires_evidence": True, "compliance_frameworks": ["soc2:CC7.3", "iso27001:A.16.1"]},
    {"section": "Security Incident Management", "category": "SEF", "question_text": "Are customers notified of breaches affecting their data within contractual timeframes?", "question_type": "boolean", "weight": 3, "compliance_frameworks": ["soc2:CC7.4"]},
    # Supply Chain Management
    {"section": "Supply Chain", "category": "STA", "question_text": "Do you assess the security posture of your sub-processors and suppliers?", "question_type": "boolean", "weight": 2, "compliance_frameworks": ["soc2:CC9.2", "iso27001:A.15.1"]},
    {"section": "Supply Chain", "category": "STA", "question_text": "Are third-party agreements reviewed to ensure adequate security requirements?", "question_type": "boolean", "weight": 2, "compliance_frameworks": ["iso27001:A.15.2"]},
]

# SIG Core - Extended version with more detailed questions
SIG_CORE_QUESTIONS = SIG_LITE_QUESTIONS + [
    # Additional detailed questions for SIG Core
    {"section": "Network Security", "category": "Network", "question_text": "Are firewalls and network segmentation used to protect sensitive environments?", "question_type": "boolean", "weight": 3, "compliance_frameworks": ["soc2:CC6.6", "pci_dss:1.3"]},
    {"section": "Network Security", "category": "Network", "question_text": "Is network traffic monitored and analyzed for anomalies?", "question_type": "boolean", "weight": 2, "compliance_frameworks": ["soc2:CC7.1"]},
    {"section": "Network Security", "category": "Wireless", "question_text": "Are wireless networks secured with WPA3 or equivalent encryption?", "question_type": "boolean", "weight": 2, "compliance_frameworks": ["pci_dss:4.1"]},
    {"section": "Vulnerability Management", "category": "Scanning", "question_text": "Are vulnerability scans performed at least quarterly on all internet-facing systems?", "question_type": "boolean", "weight": 3, "compliance_frameworks": ["pci_dss:11.2"]},
    {"section": "Vulnerability Management", "category": "Patching", "question_text": "Are critical security patches applied within 30 days of release?", "question_type": "boolean", "weight": 3, "compliance_frameworks": ["soc2:CC7.1"]},
    {"section": "Vulnerability Management", "category": "Pen Testing", "question_text": "Are penetration tests conducted at least annually by qualified third parties?", "question_type": "boolean", "weight": 3, "requires_evidence": True, "compliance_frameworks": ["pci_dss:11.3"]},
    {"section": "Cloud Security", "category": "Cloud", "question_text": "Is cloud infrastructure configured per CIS Benchmarks or equivalent?", "question_type": "boolean", "weight": 2, "compliance_frameworks": ["soc2:CC6.6"]},
    {"section": "Cloud Security", "category": "Cloud", "question_text": "Are cloud workloads monitored for misconfigurations?", "question_type": "boolean", "weight": 2, "compliance_frameworks": ["soc2:CC7.1"]},
    {"section": "Cloud Security", "category": "Multi-tenancy", "question_text": "Is customer data logically separated in multi-tenant environments?", "question_type": "boolean", "weight": 3, "compliance_frameworks": ["soc2:CC6.4"]},
    {"section": "Data Privacy", "category": "GDPR", "question_text": "Do you have a Data Protection Officer (DPO) or equivalent role?", "question_type": "boolean", "weight": 2, "compliance_frameworks": ["hipaa:164.530"]},
    {"section": "Data Privacy", "category": "GDPR", "question_text": "Can you comply with data subject access requests (DSARs)?", "question_type": "boolean", "weight": 2, "compliance_frameworks": ["hipaa:164.524"]},
    {"section": "Data Privacy", "category": "Data Processing", "question_text": "Is there a data processing agreement (DPA) available for customers?", "question_type": "boolean", "weight": 2},
    {"section": "Endpoint Security", "category": "Endpoints", "question_text": "Is endpoint detection and response (EDR) deployed on all endpoints?", "question_type": "boolean", "weight": 2, "compliance_frameworks": ["soc2:CC6.8"]},
    {"section": "Endpoint Security", "category": "Mobile", "question_text": "Is mobile device management (MDM) used for devices accessing company data?", "question_type": "boolean", "weight": 2, "compliance_frameworks": ["iso27001:A.6.2"]},
    {"section": "Logging & Monitoring", "category": "SIEM", "question_text": "Is a SIEM or centralized log management solution in use?", "question_type": "boolean", "weight": 3, "compliance_frameworks": ["soc2:CC7.1", "pci_dss:10.5"]},
    {"section": "Logging & Monitoring", "category": "Retention", "question_text": "Are security logs retained for at least 12 months?", "question_type": "boolean", "weight": 2, "compliance_frameworks": ["pci_dss:10.7"]},
    {"section": "Logging & Monitoring", "category": "Alerting", "question_text": "Are automated alerts configured for critical security events?", "question_type": "boolean", "weight": 2, "compliance_frameworks": ["soc2:CC7.2"]},
    {"section": "Email Security", "category": "Email", "question_text": "Are SPF, DKIM, and DMARC records configured for your email domains?", "question_type": "boolean", "weight": 2},
    {"section": "Email Security", "category": "Phishing", "question_text": "Do you conduct phishing simulation exercises for employees?", "question_type": "boolean", "weight": 2, "compliance_frameworks": ["soc2:CC1.4"]},
    {"section": "Insurance", "category": "Cyber Insurance", "question_text": "Does your organization maintain cyber liability insurance?", "question_type": "boolean", "weight": 1},
]


def get_template_questions(template_name: str) -> list:
    """Get questions for a given template name.

    Args:
        template_name: One of 'VENDORSHIELD_STANDARD', 'SIG_LITE', 'SIG_CORE', 'CAIQ', 'CUSTOM'

    Returns:
        List of question dictionaries
    """
    templates = {
        "VENDORSHIELD_STANDARD": VENDORSHIELD_STANDARD_QUESTIONS,
        "SIG_LITE": SIG_LITE_QUESTIONS,
        "SIG_CORE": SIG_CORE_QUESTIONS,
        "CAIQ": CAIQ_QUESTIONS,
        "CUSTOM": [],
    }
    return templates.get(template_name, [])
