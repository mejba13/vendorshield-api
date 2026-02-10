"""Tests for risk management endpoints."""
import pytest


@pytest.fixture
async def vendor_id(client, auth_headers):
    """Create a vendor and return its ID."""
    resp = await client.post("/api/v1/vendors", json={
        "name": "Risk Test Vendor",
    }, headers=auth_headers)
    return resp.json()["id"]


@pytest.mark.asyncio
async def test_create_risk(client, auth_headers, vendor_id):
    """Test creating a risk."""
    response = await client.post("/api/v1/risks", json={
        "vendor_id": vendor_id,
        "title": "Missing MFA",
        "description": "Vendor does not enforce MFA",
        "severity": "high",
        "category": "access_control",
        "likelihood": 4,
        "impact": 4,
    }, headers=auth_headers)
    assert response.status_code == 201
    data = response.json()
    assert data["title"] == "Missing MFA"
    assert data["severity"] == "high"


@pytest.mark.asyncio
async def test_list_risks(client, auth_headers, vendor_id):
    """Test listing risks."""
    await client.post("/api/v1/risks", json={
        "vendor_id": vendor_id,
        "title": "Test Risk",
        "severity": "medium",
        "category": "data_security",
    }, headers=auth_headers)

    response = await client.get("/api/v1/risks", headers=auth_headers)
    assert response.status_code == 200
    data = response.json()
    assert data["total"] >= 1


@pytest.mark.asyncio
async def test_update_risk_status(client, auth_headers, vendor_id):
    """Test updating risk status to mitigated."""
    create_resp = await client.post("/api/v1/risks", json={
        "vendor_id": vendor_id,
        "title": "To Mitigate",
        "severity": "low",
        "category": "compliance",
    }, headers=auth_headers)
    risk_id = create_resp.json()["id"]

    response = await client.patch(f"/api/v1/risks/{risk_id}", json={
        "status": "mitigated",
        "mitigation_plan": "MFA was enabled",
    }, headers=auth_headers)
    assert response.status_code == 200
    assert response.json()["status"] == "mitigated"


@pytest.mark.asyncio
async def test_get_vendor_risk_score(client, auth_headers, vendor_id):
    """Test getting vendor risk score."""
    response = await client.get(
        f"/api/v1/risks/vendor/{vendor_id}/score?recalculate=true",
        headers=auth_headers,
    )
    assert response.status_code == 200
    data = response.json()
    assert "risk_score" in data
    assert "severity" in data
