"""HTTP integration tests for the Listings API (slice 1).

Tests use the dedicated test database and the ``client_factory`` / ``auth_client`` /
``seller_user`` / ``listing`` fixtures from ``conftest.py``, which override
``get_async_session`` on a fresh ``create_app()`` instance (same pattern as
``test_auth_http.py``).
"""

from uuid import uuid4

import pytest

from backend.app.modules.sellers.exceptions import SellerNotFoundError
from backend.app.modules.listings.exceptions import (
    ListingAccessDeniedError,
    ListingNotFoundError,
)


LISTINGS_BASE = "/listings"
SELLERS_BASE = "/sellers"

VALID_LISTING = {
    "title": "Test listing",
    "description": "A valid listing description with enough length",
    "price": "100.00",
    "discount_price": "90.00",
    "discount_percent": "10.00",
    "status": "active",
}


async def _require_auth_on(client, method, path, json=None):
    response = await client.request(method, path, json=json)
    assert response.status_code == 401
    assert response.json()["error_code"] == "INVALID_ACCESS_TOKEN"


@pytest.mark.asyncio
async def test_listings_endpoints_require_auth(client_factory) -> None:
    make_client = client_factory
    client = await make_client()

    endpoints = [
        ("POST", f"{LISTINGS_BASE}", VALID_LISTING),
        ("PATCH", f"{LISTINGS_BASE}/{uuid4()}", {"title": "New Title"}),
        ("GET", f"{LISTINGS_BASE}/me", None),
    ]
    for method, path, json in endpoints:
        await _require_auth_on(client, method, path, json)


@pytest.mark.asyncio
async def test_post_listings_without_cabinet_404(auth_client) -> None:
    client, _user_id = auth_client
    response = await client.post(f"{LISTINGS_BASE}", json=VALID_LISTING)
    assert response.status_code == 404
    assert response.json()["error_code"] == SellerNotFoundError().error_code


@pytest.mark.asyncio
async def test_patch_listing_not_found_404(seller_user) -> None:
    client, _user_id, _seller_id = seller_user
    response = await client.patch(f"{LISTINGS_BASE}/{uuid4()}", json={"title": "New Title"})
    assert response.status_code == 404
    assert response.json()["error_code"] == ListingNotFoundError().error_code


@pytest.mark.asyncio
async def test_patch_listing_foreign_403(listing, seller_user, other_user) -> None:
    _client_a, _user_a, _seller_a_id = seller_user
    client_b, _user_b = other_user

    # Give the other user a cabinet so ownership lookup succeeds, then target
    # seller_a's listing.
    response = await client_b.post(
        f"{SELLERS_BASE}",
        json={"brand_name": "Brand B", "description": "Another brand"},
    )
    assert response.status_code == 201, response.text

    response = await client_b.patch(f"{LISTINGS_BASE}/{listing}", json={"title": "Hacked"})
    assert response.status_code == 403, response.text
    assert response.json()["error_code"] == ListingAccessDeniedError().error_code


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "payload",
    [
        {**VALID_LISTING, "price": "0"},
        {**VALID_LISTING, "price": "-1.00"},
        {**VALID_LISTING, "description": "short"},
        {**VALID_LISTING, "discount_percent": "101.00"},
    ],
)
async def test_create_listing_422(seller_user, payload) -> None:
    client, _user_id, _seller_id = seller_user
    response = await client.post(f"{LISTINGS_BASE}", json=payload)
    assert response.status_code == 422, response.text


@pytest.mark.asyncio
async def test_patch_listing_non_uuid_422(seller_user) -> None:
    client, _user_id, _seller_id = seller_user
    response = await client.patch(f"{LISTINGS_BASE}/not-a-uuid", json={"title": "x"})
    assert response.status_code == 422, response.text


@pytest.mark.asyncio
async def test_get_listings_me_limit_over_max_422(seller_user) -> None:
    client, _user_id, _seller_id = seller_user
    response = await client.get(f"{LISTINGS_BASE}/me", params={"limit": 101})
    assert response.status_code == 422, response.text


@pytest.mark.asyncio
async def test_create_listing_201(seller_user) -> None:
    client, _user_id, seller_id = seller_user
    response = await client.post(f"{LISTINGS_BASE}", json=VALID_LISTING)
    assert response.status_code == 201, response.text
    data = response.json()
    assert data["seller_id"] == str(seller_id)
    assert data["title"] == VALID_LISTING["title"]
    assert isinstance(data["article_public"], int)


@pytest.mark.asyncio
async def test_patch_listing_owner_200(listing, seller_user) -> None:
    client, _user_id, _seller_id = seller_user
    response = await client.patch(f"{LISTINGS_BASE}/{listing}", json={"title": "Updated Title"})
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["id"] == str(listing)
    assert data["title"] == "Updated Title"


@pytest.mark.asyncio
async def test_get_listing_detail_200(listing, seller_user) -> None:
    client, _user_id, seller_id = seller_user
    response = await client.get(f"{LISTINGS_BASE}/{listing}")
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["id"] == str(listing)
    assert data["seller_id"] == str(seller_id)
    assert data["title"] == VALID_LISTING["title"]
    assert isinstance(data["article_public"], int)


@pytest.mark.asyncio
async def test_get_listing_not_found_404(seller_user) -> None:
    client, _user_id, _seller_id = seller_user
    response = await client.get(f"{LISTINGS_BASE}/{uuid4()}")
    assert response.status_code == 404
    assert response.json()["error_code"] == ListingNotFoundError().error_code
