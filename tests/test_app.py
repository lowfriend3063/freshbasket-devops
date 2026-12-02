"""Automated tests for FreshBasket Online Grocery Shopping System."""

import pytest

from app import create_app


@pytest.fixture
def client(tmp_path):
    """Create an isolated test client backed by a temporary SQLite database."""
    db_file = tmp_path / "test_grocery.db"
    app = create_app(
        {
            "TESTING": True,
            "CSRF_ENABLED": False,
            "DB_BACKEND": "sqlite",
            "SQLITE_PATH": str(db_file),
            "SECRET_KEY": "test-secret",
        }
    )
    with app.test_client() as test_client:
        yield test_client


def test_home_and_health(client):
    """Storefront and /health endpoint return seeded grocery products."""
    res = client.get("/")
    assert res.status_code == 200
    assert b"Fresh Red Apples" in res.data
    assert b"Basmati Rice" in res.data

    health = client.get("/health")
    assert health.status_code == 200
    data = health.get_json()
    assert data["status"] == "healthy"
    assert data["products_count"] >= 12


def test_category_and_search_filter(client):
    """Storefront supports category and keyword filtering."""
    cat_res = client.get("/?category=Dairy")
    assert cat_res.status_code == 200
    assert b"Full Cream Milk" in cat_res.data
    assert b"Basmati Rice" not in cat_res.data

    search_res = client.get("/?q=spinach")
    assert search_res.status_code == 200
    assert b"Fresh Baby Spinach" in search_res.data


def test_register_cart_and_checkout_flow(client):
    """Customer can register, add groceries to basket, and place an order."""
    reg = client.post(
        "/register",
        data={
            "full_name": "Priya Nair",
            "email": "priya@snpsu.edu",
            "phone": "9988776655",
            "address": "Room 204, Girls Hostel, SNPSU",
            "password": "Password123",
        },
        follow_redirects=True,
    )
    assert reg.status_code == 200
    assert b"Welcome to FreshBasket" in reg.data

    # Add product #1 via AJAX fetch header
    add_res = client.post(
        "/cart/add",
        data={"product_id": "1", "quantity": "2"},
        headers={"X-Requested-With": "fetch"},
    )
    assert add_res.status_code == 200
    payload = add_res.get_json()
    assert payload["ok"] is True
    assert payload["cart_count"] == 2

    cart_page = client.get("/cart")
    assert cart_page.status_code == 200
    assert b"Fresh Red Apples" in cart_page.data

    # Place order
    order_res = client.post(
        "/checkout",
        data={
            "delivery_address": "Room 204, Girls Hostel, SNPSU",
            "payment_method": "Cash on Delivery",
        },
        follow_redirects=True,
    )
    assert order_res.status_code == 200
    assert b"Order #1 placed successfully" in order_res.data
    assert b"Pending" in order_res.data


def test_admin_access_and_inventory_management(client):
    """Customers cannot open /admin; admin can add items and update order status."""
    # Demo customer places an order, and is blocked from /admin
    client.post(
        "/login",
        data={"email": "student@snpsu.edu", "password": "Student@123"},
        follow_redirects=True,
    )
    client.post("/cart/add", data={"product_id": "1", "quantity": "1"})
    client.post(
        "/checkout",
        data={"delivery_address": "Hostel 2", "payment_method": "Cash on Delivery"},
    )
    blocked = client.get("/admin", follow_redirects=True)
    assert b"Admin access required" in blocked.data
    client.post("/logout", follow_redirects=True)

    # Admin login (with existing order in DB)
    login_res = client.post(
        "/login",
        data={"email": "admin@freshbasket.com", "password": "Admin@123"},
        follow_redirects=True,
    )
    assert login_res.status_code == 200
    assert b"Admin Dashboard" in login_res.data
    assert b"1 item(s)" in login_res.data

    # Update order status
    status_res = client.post(
        "/admin/orders/1/status",
        data={"status": "Confirmed"},
        follow_redirects=True,
    )
    assert status_res.status_code == 200
    assert b"Confirmed" in status_res.data

    # Add new product
    add_prod = client.post(
        "/admin/products/add",
        data={
            "name": "Organic Honey",
            "category": "Staples",
            "unit": "250 g",
            "price": "199.00",
            "stock": "15",
            "image_url": "/static/images/products/oats.svg",
            "description": "Pure forest honey.",
        },
        follow_redirects=True,
    )
    assert add_prod.status_code == 200
    assert b"Organic Honey" in add_prod.data
