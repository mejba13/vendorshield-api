"""Tests for notification endpoints."""
import pytest


@pytest.mark.asyncio
async def test_list_notifications(client, auth_headers):
    """Test listing notifications (empty initially)."""
    response = await client.get("/api/v1/notifications", headers=auth_headers)
    assert response.status_code == 200
    data = response.json()
    assert "items" in data
    assert data["total"] == 0


@pytest.mark.asyncio
async def test_unread_count(client, auth_headers):
    """Test getting unread notification count."""
    response = await client.get("/api/v1/notifications/unread-count", headers=auth_headers)
    assert response.status_code == 200
    data = response.json()
    assert "unread_count" in data


@pytest.mark.asyncio
async def test_mark_all_read(client, auth_headers):
    """Test marking all notifications as read."""
    response = await client.post("/api/v1/notifications/mark-all-read", headers=auth_headers)
    assert response.status_code == 200
