"""Tests for health check endpoints."""
import pytest


@pytest.mark.asyncio
async def test_root_endpoint(client):
    """Test root endpoint returns API info."""
    response = await client.get("/")
    assert response.status_code == 200
    data = response.json()
    assert data["name"] == "VendorShield AI"
    assert data["status"] == "running"


@pytest.mark.asyncio
async def test_health_endpoint(client):
    """Test health check endpoint."""
    response = await client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"


@pytest.mark.asyncio
async def test_api_v1_root(client):
    """Test API v1 root lists all endpoints."""
    response = await client.get("/api/v1")
    assert response.status_code == 200
    data = response.json()
    assert data["version"] == "v1"
    endpoints = data["endpoints"]
    assert "auth" in endpoints
    assert "vendors" in endpoints
    assert "assessments" in endpoints
    assert "risks" in endpoints
    assert "compliance" in endpoints
    assert "notifications" in endpoints
    assert "vendor_portal" in endpoints
    assert "reports" in endpoints
