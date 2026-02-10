"""Tests for authentication endpoints."""
import pytest


@pytest.mark.asyncio
async def test_register_user(client):
    """Test user registration."""
    response = await client.post("/api/v1/auth/register", json={
        "email": "newuser@test.com",
        "password": "SecurePass123!",
        "first_name": "New",
        "last_name": "User",
    })
    assert response.status_code == 201
    data = response.json()
    assert data["email"] == "newuser@test.com"


@pytest.mark.asyncio
async def test_login(client, test_user):
    """Test user login."""
    response = await client.post("/api/v1/auth/login", json={
        "email": "admin@test.com",
        "password": "testpassword123",
    })
    assert response.status_code == 200
    data = response.json()
    assert "access_token" in data
    assert data["token_type"] == "bearer"


@pytest.mark.asyncio
async def test_login_invalid_credentials(client, test_user):
    """Test login with wrong password."""
    response = await client.post("/api/v1/auth/login", json={
        "email": "admin@test.com",
        "password": "wrongpassword",
    })
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_get_current_user(client, auth_headers, test_user):
    """Test getting current user profile."""
    response = await client.get("/api/v1/auth/me", headers=auth_headers)
    assert response.status_code == 200
    data = response.json()
    assert data["email"] == "admin@test.com"


@pytest.mark.asyncio
async def test_unauthorized_access(client):
    """Test that protected endpoints require auth."""
    response = await client.get("/api/v1/vendors")
    assert response.status_code in (401, 403)
