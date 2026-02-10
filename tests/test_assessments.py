"""Tests for assessment endpoints."""
import pytest


@pytest.fixture
async def vendor_id(client, auth_headers):
    """Create a vendor and return its ID."""
    resp = await client.post("/api/v1/vendors", json={
        "name": "Assessment Test Vendor",
    }, headers=auth_headers)
    return resp.json()["id"]


@pytest.mark.asyncio
async def test_create_assessment(client, auth_headers, vendor_id):
    """Test creating an assessment."""
    response = await client.post("/api/v1/assessments", json={
        "name": "Initial Security Assessment",
        "vendor_id": vendor_id,
        "assessment_type": "initial",
        "template": "vendorshield_standard",
    }, headers=auth_headers)
    assert response.status_code == 201
    data = response.json()
    assert data["name"] == "Initial Security Assessment"
    assert data["total_questions"] > 0
    assert data["status"] == "draft"


@pytest.mark.asyncio
async def test_list_assessments(client, auth_headers, vendor_id):
    """Test listing assessments."""
    # Create one
    await client.post("/api/v1/assessments", json={
        "name": "Test Assessment",
        "vendor_id": vendor_id,
        "template": "vendorshield_standard",
    }, headers=auth_headers)

    response = await client.get("/api/v1/assessments", headers=auth_headers)
    assert response.status_code == 200
    data = response.json()
    assert data["total"] >= 1


@pytest.mark.asyncio
async def test_get_assessment_with_questions(client, auth_headers, vendor_id):
    """Test getting an assessment with its questions."""
    create_resp = await client.post("/api/v1/assessments", json={
        "name": "Detailed Assessment",
        "vendor_id": vendor_id,
        "template": "vendorshield_standard",
    }, headers=auth_headers)
    assessment_id = create_resp.json()["id"]

    response = await client.get(
        f"/api/v1/assessments/{assessment_id}?include_questions=true",
        headers=auth_headers,
    )
    assert response.status_code == 200


@pytest.mark.asyncio
async def test_update_assessment_status(client, auth_headers, vendor_id):
    """Test updating assessment status."""
    create_resp = await client.post("/api/v1/assessments", json={
        "name": "Status Test",
        "vendor_id": vendor_id,
        "template": "vendorshield_standard",
    }, headers=auth_headers)
    assessment_id = create_resp.json()["id"]

    response = await client.patch(f"/api/v1/assessments/{assessment_id}", json={
        "status": "submitted",
    }, headers=auth_headers)
    assert response.status_code == 200
    assert response.json()["status"] == "submitted"


@pytest.mark.asyncio
async def test_send_assessment_to_vendor(client, auth_headers, vendor_id):
    """Test sending an assessment to a vendor."""
    create_resp = await client.post("/api/v1/assessments", json={
        "name": "Send Test",
        "vendor_id": vendor_id,
        "template": "vendorshield_standard",
    }, headers=auth_headers)
    assessment_id = create_resp.json()["id"]

    response = await client.post(f"/api/v1/assessments/{assessment_id}/send", json={
        "vendor_contact_email": "vendor@example.com",
        "expires_in_days": 30,
    }, headers=auth_headers)
    assert response.status_code == 200
    data = response.json()
    assert "access_token" in data
    assert "portal_url" in data
