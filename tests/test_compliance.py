"""Tests for compliance management endpoints."""
import pytest
from datetime import datetime, timedelta


@pytest.fixture
async def vendor_id(client, auth_headers):
    """Create a vendor and return its ID."""
    resp = await client.post("/api/v1/vendors", json={
        "name": "Compliance Test Vendor",
    }, headers=auth_headers)
    return resp.json()["id"]


@pytest.mark.asyncio
async def test_create_compliance_record(client, auth_headers, vendor_id):
    """Test creating a compliance record."""
    expiry = (datetime.utcnow() + timedelta(days=365)).isoformat()
    response = await client.post("/api/v1/compliance", json={
        "vendor_id": vendor_id,
        "framework": "SOC2_TYPE2",
        "status": "valid",
        "certification_body": "AICPA",
        "expiration_date": expiry,
    }, headers=auth_headers)
    assert response.status_code == 201
    data = response.json()
    assert data["framework"] == "SOC2_TYPE2"


@pytest.mark.asyncio
async def test_list_compliance_records(client, auth_headers, vendor_id):
    """Test listing compliance records."""
    expiry = (datetime.utcnow() + timedelta(days=365)).isoformat()
    await client.post("/api/v1/compliance", json={
        "vendor_id": vendor_id,
        "framework": "ISO_27001",
        "status": "valid",
        "expiration_date": expiry,
    }, headers=auth_headers)

    response = await client.get("/api/v1/compliance", headers=auth_headers)
    assert response.status_code == 200
    assert response.json()["total"] >= 1


@pytest.mark.asyncio
async def test_compliance_summary(client, auth_headers):
    """Test compliance summary overview."""
    response = await client.get("/api/v1/compliance/summary/overview", headers=auth_headers)
    assert response.status_code == 200
    data = response.json()
    assert "total_records" in data
    assert "framework_coverage" in data
