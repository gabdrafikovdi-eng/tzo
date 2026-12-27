"""HTTP integration tests for the Sellers API (slice 1).

Tests use the dedicated test database and the ``client_factory`` / ``auth_client``
fixtures from ``conftest.py``, which override ``get_async_session`` on a fresh
``create_app()`` instance (same pattern as ``test_auth_http.py``).
"""

from uuid import uuid4

import pytest

from backend.app.modules.sellers.exceptions import SellerNotFoundError
from backend.app.modules.listings.exceptions import ListingNotFoundError


SELLERS_BASE = "/sellers"
LISTINGS_BASE = "/listings"


async def _require_auth_on(client, method, path, json=None):
    response = await client.request(method, path, json=json)
    assert response.status_code == 401
    assert response.json()["error_code"] == "INVALID_ACCESS_TOKEN"


@pytest.mark.asyncio
async def test_sellers_endpoints_require_auth(client_factory) -> None:
    make_client = client_factory
    client = await make_client()

    endpoints = [
        ("POST", f"{SELLERS_BASE}", {"brand_name": "Brand", "description": "desc"}),
        ("GET", f"{SELLERS_BASE}/me", None),
        ("PATCH", f"{SELLERS_BASE}/me", {"brand_name": "New Brand"}),
        ("POST", f"{LISTINGS_BASE}", {"title": "t", "description": "d", "price": "1"}),
        ("PATCH", f"{LISTINGS_BASE}/{uuid4()}", {"title": "New Title"}),
    ]
    for method, path, json in endpoints:
        await _require_auth_on(client, method, path, json)


@pytest.mark.asyncio
async def test_invalid_token_rejected(client_factory) -> None:
    make_client = client_factory
    client = await make_client()
    client.headers["Authorization"] = "Bearer invalid"

    response = await client.get(f"{SELLERS_BASE}/me")
    assert response.status_code == 401
    assert response.json()["error_code"] == "INVALID_ACCESS_TOKEN"

    response = await client.patch(f"{LISTINGS_BASE}/{uuid4()}", json={"title": "x"})
    assert response.status_code == 401
    assert response.json()["error_code"] == "INVALID_ACCESS_TOKEN"


@pytest.mark.asyncio
async def test_get_seller_me_without_cabinet_404(auth_client) -> None:
    client, _user_id = auth_client
    response = await client.get(f"{SELLERS_BASE}/me")
    assert response.status_code == 404
    assert response.json()["error_code"] == SellerNotFoundError().error_code


@pytest.mark.asyncio
async def test_post_listings_without_cabinet_404(auth_client) -> None:
    client, _user_id = auth_client
    response = await client.post(
        f"{LISTINGS_BASE}",
        json={
            "title": "Test listing",
            "description": "A valid listing description with enough length",
            "price": "100.00",
            "discount_price": "90.00",
            "status": "active",
        },
    )
    assert response.status_code == 404
    assert response.json()["error_code"] == SellerNotFoundError().error_code


@pytest.mark.asyncio
async def test_patch_listing_not_found_404(seller_user) -> None:
    client, _user_id, _seller_id = seller_user
    response = await client.patch(f"{LISTINGS_BASE}/{uuid4()}", json={"title": "New Title"})
    assert response.status_code == 404
    assert response.json()["error_code"] == ListingNotFoundError().error_code


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "payload",
    [
        {"brand_name": "ab"},
        {"brand_name": "x" * 51},
        {},
    ],
)
async def test_create_seller_422(auth_client, payload) -> None:
    client, _user_id = auth_client
    response = await client.post(f"{SELLERS_BASE}", json=payload)
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_create_seller_201(auth_client) -> None:
    client, user_id = auth_client
    response = await client.post(
        f"{SELLERS_BASE}",
        json={"brand_name": "Test Brand", "description": "A test brand description"},
    )
    assert response.status_code == 201, response.text
    data = response.json()
    assert data["owner_user_id"] == str(user_id)
    assert data["brand_name"] == "Test Brand"
    assert data["description"] == "A test brand description"


@pytest.mark.asyncio
async def test_get_seller_me_after_create_200(seller_user) -> None:
    client, _user_id, seller_id = seller_user
    response = await client.get(f"{SELLERS_BASE}/me")
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["id"] == str(seller_id)


@pytest.mark.asyncio
async def test_patch_seller_me_200(seller_user) -> None:
    client, _user_id, seller_id = seller_user
    response = await client.patch(
        f"{SELLERS_BASE}/me", json={"brand_name": "Updated Brand"}
    )
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["id"] == str(seller_id)
    assert data["brand_name"] == "Updated Brand"

    response = await client.get(f"{SELLERS_BASE}/me")
    assert response.status_code == 200
    assert response.json()["brand_name"] == "Updated Brand"
