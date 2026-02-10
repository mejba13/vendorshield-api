"""Tests for vendor management endpoints."""
import pytest


@pytest.mark.asyncio
async def test_create_vendor(client, auth_headers):
    """Test creating a new vendor."""
    response = await client.post("/api/v1/vendors", json={
        "name": "Test Vendor Inc",
        "website": "https://testvendor.com",
        "category": "cloud_infrastructure",
        "criticality": "high",
    }, headers=auth_headers)
    assert response.status_code == 201
    data = response.json()
    assert data["name"] == "Test Vendor Inc"
    assert data["category"] == "cloud_infrastructure"
    return data


@pytest.mark.asyncio
async def test_list_vendors(client, auth_headers):
    """Test listing vendors."""
    # Create a vendor first
    await client.post("/api/v1/vendors", json={
        "name": "Vendor A",
        "category": "cloud_infrastructure",
    }, headers=auth_headers)

    response = await client.get("/api/v1/vendors", headers=auth_headers)
    assert response.status_code == 200
    data = response.json()
    assert "items" in data
    assert data["total"] >= 1


@pytest.mark.asyncio
async def test_get_vendor(client, auth_headers):
    """Test getting a specific vendor."""
    # Create
    create_resp = await client.post("/api/v1/vendors", json={
        "name": "Specific Vendor",
    }, headers=auth_headers)
    vendor_id = create_resp.json()["id"]

    # Get
    response = await client.get(f"/api/v1/vendors/{vendor_id}", headers=auth_headers)
    assert response.status_code == 200
    assert response.json()["name"] == "Specific Vendor"


@pytest.mark.asyncio
async def test_update_vendor(client, auth_headers):
    """Test updating a vendor."""
    create_resp = await client.post("/api/v1/vendors", json={
        "name": "Old Name",
    }, headers=auth_headers)
    vendor_id = create_resp.json()["id"]

    response = await client.patch(f"/api/v1/vendors/{vendor_id}", json={
        "name": "New Name",
        "criticality": "critical",
    }, headers=auth_headers)
    assert response.status_code == 200
    assert response.json()["name"] == "New Name"


@pytest.mark.asyncio
async def test_delete_vendor(client, auth_headers):
    """Test deleting a vendor."""
    create_resp = await client.post("/api/v1/vendors", json={
        "name": "To Delete",
    }, headers=auth_headers)
    vendor_id = create_resp.json()["id"]

    response = await client.delete(f"/api/v1/vendors/{vendor_id}", headers=auth_headers)
    assert response.status_code == 204


@pytest.mark.asyncio
async def test_vendor_not_found(client, auth_headers):
    """Test getting a non-existent vendor."""
    response = await client.get(
        "/api/v1/vendors/00000000-0000-0000-0000-000000000000",
        headers=auth_headers,
    )
    assert response.status_code == 404
