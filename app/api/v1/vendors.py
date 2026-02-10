"""Vendor management API routes."""
import csv
import io
from datetime import datetime
from typing import List, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status, Query, UploadFile, File
from sqlalchemy import select, func, or_
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.database import get_db
from app.models.user import User
from app.models.vendor import (
    Vendor, VendorContact, VendorDocument,
    VendorStatus, VendorCategory, CriticalityLevel
)
from app.schemas.vendor import (
    VendorCreate, VendorUpdate, VendorResponse, VendorListResponse,
    VendorContactCreate, VendorContactResponse,
    VendorDocumentCreate, VendorDocumentResponse
)
from app.api.deps import get_current_active_user, Pagination
from app.services.ai_risk_scoring import AIRiskScoringService
from app.services.compliance_mapping import ComplianceMappingService

router = APIRouter()


@router.get("", response_model=VendorListResponse)
async def list_vendors(
    pagination: Pagination = Depends(),
    status: Optional[VendorStatus] = None,
    category: Optional[VendorCategory] = None,
    criticality: Optional[CriticalityLevel] = None,
    search: Optional[str] = Query(None, description="Search by name or description"),
    min_risk_score: Optional[float] = Query(None, ge=0, le=100),
    max_risk_score: Optional[float] = Query(None, ge=0, le=100),
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """
    List all vendors for the organization.

    Supports filtering by status, category, criticality, and risk score.
    """
    query = select(Vendor).where(Vendor.organization_id == current_user.organization_id)

    if status:
        query = query.where(Vendor.status == status)
    if category:
        query = query.where(Vendor.category == category)
    if criticality:
        query = query.where(Vendor.criticality == criticality)
    if min_risk_score is not None:
        query = query.where(Vendor.risk_score >= min_risk_score)
    if max_risk_score is not None:
        query = query.where(Vendor.risk_score <= max_risk_score)
    if search:
        search_filter = f"%{search}%"
        query = query.where(
            or_(
                Vendor.name.ilike(search_filter),
                Vendor.description.ilike(search_filter),
                Vendor.legal_name.ilike(search_filter)
            )
        )

    # Get total count
    count_query = select(func.count()).select_from(query.subquery())
    total_result = await db.execute(count_query)
    total = total_result.scalar()

    # Get paginated results
    query = query.order_by(Vendor.created_at.desc())
    query = query.offset(pagination.offset).limit(pagination.limit)
    result = await db.execute(query)
    vendors = result.scalars().all()

    return VendorListResponse(
        items=vendors,
        total=total,
        page=pagination.page,
        page_size=pagination.page_size,
        total_pages=(total + pagination.page_size - 1) // pagination.page_size
    )


@router.post("", response_model=VendorResponse, status_code=status.HTTP_201_CREATED)
async def create_vendor(
    vendor_data: VendorCreate,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Create a new vendor.
    """
    vendor_dict = vendor_data.model_dump()
    # Set discovered_via to "manual" if not provided
    if not vendor_dict.get("discovered_via"):
        vendor_dict["discovered_via"] = "manual"
    # Set discovery_date to now if discovered manually
    if vendor_dict["discovered_via"] == "manual":
        vendor_dict["discovery_date"] = datetime.utcnow()

    vendor = Vendor(
        **vendor_dict,
        organization_id=current_user.organization_id
    )

    db.add(vendor)
    await db.commit()
    await db.refresh(vendor)

    return vendor


@router.get("/{vendor_id}", response_model=VendorResponse)
async def get_vendor(
    vendor_id: UUID,
    include_contacts: bool = Query(False, description="Include vendor contacts"),
    include_documents: bool = Query(False, description="Include vendor documents"),
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Get a specific vendor by ID.
    """
    query = select(Vendor).where(
        Vendor.id == vendor_id,
        Vendor.organization_id == current_user.organization_id
    )

    if include_contacts:
        query = query.options(selectinload(Vendor.contacts))
    if include_documents:
        query = query.options(selectinload(Vendor.documents))

    result = await db.execute(query)
    vendor = result.scalar_one_or_none()

    if not vendor:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Vendor not found"
        )

    return vendor


@router.patch("/{vendor_id}", response_model=VendorResponse)
async def update_vendor(
    vendor_id: UUID,
    vendor_data: VendorUpdate,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Update a vendor.
    """
    result = await db.execute(
        select(Vendor).where(
            Vendor.id == vendor_id,
            Vendor.organization_id == current_user.organization_id
        )
    )
    vendor = result.scalar_one_or_none()

    if not vendor:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Vendor not found"
        )

    update_data = vendor_data.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(vendor, field, value)

    await db.commit()
    await db.refresh(vendor)

    return vendor


@router.delete("/{vendor_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_vendor(
    vendor_id: UUID,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Delete a vendor (soft delete by changing status to offboarded).
    """
    result = await db.execute(
        select(Vendor).where(
            Vendor.id == vendor_id,
            Vendor.organization_id == current_user.organization_id
        )
    )
    vendor = result.scalar_one_or_none()

    if not vendor:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Vendor not found"
        )

    vendor.status = VendorStatus.OFFBOARDED
    await db.commit()


@router.post("/{vendor_id}/calculate-risk-score")
async def calculate_vendor_risk_score(
    vendor_id: UUID,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Calculate or recalculate AI risk score for a vendor.
    """
    # Verify vendor exists and belongs to organization
    result = await db.execute(
        select(Vendor).where(
            Vendor.id == vendor_id,
            Vendor.organization_id == current_user.organization_id
        )
    )
    vendor = result.scalar_one_or_none()

    if not vendor:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Vendor not found"
        )

    risk_service = AIRiskScoringService(db)
    score_result = await risk_service.calculate_risk_score(vendor_id)

    return score_result


# Vendor Contacts endpoints
@router.get("/{vendor_id}/contacts", response_model=List[VendorContactResponse])
async def list_vendor_contacts(
    vendor_id: UUID,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """
    List all contacts for a vendor.
    """
    # Verify vendor exists
    result = await db.execute(
        select(Vendor).where(
            Vendor.id == vendor_id,
            Vendor.organization_id == current_user.organization_id
        )
    )
    if not result.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="Vendor not found")

    result = await db.execute(
        select(VendorContact).where(VendorContact.vendor_id == vendor_id)
    )
    return result.scalars().all()


@router.post("/{vendor_id}/contacts", response_model=VendorContactResponse, status_code=status.HTTP_201_CREATED)
async def create_vendor_contact(
    vendor_id: UUID,
    contact_data: VendorContactCreate,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Add a contact to a vendor.
    """
    # Verify vendor exists
    result = await db.execute(
        select(Vendor).where(
            Vendor.id == vendor_id,
            Vendor.organization_id == current_user.organization_id
        )
    )
    if not result.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="Vendor not found")

    contact = VendorContact(
        **contact_data.model_dump(),
        vendor_id=vendor_id
    )
    db.add(contact)
    await db.commit()
    await db.refresh(contact)

    return contact


@router.delete("/{vendor_id}/contacts/{contact_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_vendor_contact(
    vendor_id: UUID,
    contact_id: UUID,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Delete a vendor contact.
    """
    result = await db.execute(
        select(VendorContact).where(
            VendorContact.id == contact_id,
            VendorContact.vendor_id == vendor_id
        )
    )
    contact = result.scalar_one_or_none()

    if not contact:
        raise HTTPException(status_code=404, detail="Contact not found")

    await db.delete(contact)
    await db.commit()


# Vendor Documents endpoints
@router.get("/{vendor_id}/documents", response_model=List[VendorDocumentResponse])
async def list_vendor_documents(
    vendor_id: UUID,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """
    List all documents for a vendor.
    """
    # Verify vendor exists
    result = await db.execute(
        select(Vendor).where(
            Vendor.id == vendor_id,
            Vendor.organization_id == current_user.organization_id
        )
    )
    if not result.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="Vendor not found")

    result = await db.execute(
        select(VendorDocument).where(VendorDocument.vendor_id == vendor_id)
    )
    return result.scalars().all()


@router.post("/{vendor_id}/documents", response_model=VendorDocumentResponse, status_code=status.HTTP_201_CREATED)
async def create_vendor_document(
    vendor_id: UUID,
    document_data: VendorDocumentCreate,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Add a document to a vendor.
    """
    # Verify vendor exists
    result = await db.execute(
        select(Vendor).where(
            Vendor.id == vendor_id,
            Vendor.organization_id == current_user.organization_id
        )
    )
    if not result.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="Vendor not found")

    document = VendorDocument(
        **document_data.model_dump(),
        vendor_id=vendor_id,
        uploaded_by=current_user.id
    )
    db.add(document)
    await db.commit()
    await db.refresh(document)

    return document


@router.delete("/{vendor_id}/documents/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_vendor_document(
    vendor_id: UUID,
    document_id: UUID,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Delete a vendor document.
    """
    result = await db.execute(
        select(VendorDocument).where(
            VendorDocument.id == document_id,
            VendorDocument.vendor_id == vendor_id
        )
    )
    document = result.scalar_one_or_none()

    if not document:
        raise HTTPException(status_code=404, detail="Document not found")

    await db.delete(document)
    await db.commit()


# CSV Import endpoint (FR-VD-004)
@router.post("/import/csv", status_code=status.HTTP_201_CREATED)
async def import_vendors_csv(
    file: UploadFile = File(..., description="CSV file with vendor data"),
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Bulk import vendors from a CSV file.

    Expected CSV columns: name, website, category, criticality, description, contact_email, contact_name

    The 'name' column is required. Other columns are optional.
    Duplicate vendors (same name in organization) are skipped.
    """
    if not file.filename or not file.filename.endswith('.csv'):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="File must be a CSV file"
        )

    content = await file.read()
    try:
        text = content.decode("utf-8")
    except UnicodeDecodeError:
        text = content.decode("latin-1")

    reader = csv.DictReader(io.StringIO(text))

    # Validate required columns
    if not reader.fieldnames or "name" not in [f.lower().strip() for f in reader.fieldnames]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="CSV must contain a 'name' column"
        )

    # Normalize field names
    field_map = {f.lower().strip(): f for f in reader.fieldnames}

    # Get existing vendor names for duplicate detection
    result = await db.execute(
        select(Vendor.name).where(
            Vendor.organization_id == current_user.organization_id
        )
    )
    existing_names = {row[0].lower() for row in result.all()}

    created = []
    skipped = []
    errors = []

    for row_num, row in enumerate(reader, start=2):
        # Normalize row keys
        normalized = {k.lower().strip(): v.strip() if v else "" for k, v in row.items()}

        name = normalized.get("name", "").strip()
        if not name:
            errors.append({"row": row_num, "error": "Missing vendor name"})
            continue

        # Duplicate detection
        if name.lower() in existing_names:
            skipped.append({"row": row_num, "name": name, "reason": "Duplicate vendor"})
            continue

        # Parse category
        category = VendorCategory.OTHER
        cat_str = normalized.get("category", "").upper().replace(" ", "_")
        try:
            if cat_str:
                category = VendorCategory(cat_str.lower())
        except ValueError:
            pass

        # Parse criticality
        criticality = CriticalityLevel.MEDIUM
        crit_str = normalized.get("criticality", "").upper()
        try:
            if crit_str:
                criticality = CriticalityLevel(crit_str.lower())
        except ValueError:
            pass

        vendor = Vendor(
            name=name,
            website=normalized.get("website", "") or None,
            description=normalized.get("description", "") or None,
            category=category,
            criticality=criticality,
            status=VendorStatus.PENDING,
            organization_id=current_user.organization_id,
            discovered_via="csv_import",
            discovery_date=datetime.utcnow(),
        )
        db.add(vendor)
        await db.flush()

        # Add contact if provided
        contact_email = normalized.get("contact_email", "").strip()
        contact_name = normalized.get("contact_name", "").strip()
        if contact_email:
            contact = VendorContact(
                vendor_id=vendor.id,
                name=contact_name or "Primary Contact",
                email=contact_email,
                is_primary=True,
                contact_type="business",
            )
            db.add(contact)

        existing_names.add(name.lower())
        created.append({"name": name, "id": str(vendor.id)})

    await db.commit()

    return {
        "message": f"Import complete: {len(created)} created, {len(skipped)} skipped, {len(errors)} errors",
        "created": created,
        "skipped": skipped,
        "errors": errors,
        "total_processed": len(created) + len(skipped) + len(errors),
    }


# Compliance control coverage (FR-CM-001, FR-CM-003)
@router.get("/{vendor_id}/compliance-coverage")
async def get_vendor_compliance_coverage(
    vendor_id: UUID,
    framework: str = Query("soc2", description="Compliance framework (soc2 or iso27001)"),
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Get compliance control coverage for a vendor based on assessment responses.

    Maps questionnaire responses to compliance framework controls (SOC 2, ISO 27001).
    """
    # Verify vendor exists
    result = await db.execute(
        select(Vendor).where(
            Vendor.id == vendor_id,
            Vendor.organization_id == current_user.organization_id
        )
    )
    if not result.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="Vendor not found")

    if framework not in ("soc2", "iso27001"):
        raise HTTPException(
            status_code=400, detail="Framework must be 'soc2' or 'iso27001'"
        )

    mapping_service = ComplianceMappingService(db)
    return await mapping_service.get_control_coverage(vendor_id, framework)
