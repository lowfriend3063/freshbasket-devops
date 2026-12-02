"""FreshBasket - Online Grocery Shopping System (Flask Application)."""

import os
import secrets
from functools import wraps

from dotenv import load_dotenv
from flask import (
    Flask,
    abort,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from werkzeug.security import check_password_hash, generate_password_hash

from db import get_backend, get_db, init_db

load_dotenv()

ORDER_STATUSES = ["Pending", "Confirmed", "Out for Delivery", "Delivered", "Cancelled"]
CATEGORIES = ["All", "Fruits", "Vegetables", "Dairy", "Bakery", "Staples", "Beverages"]


def create_app(test_config=None):
    """Create and configure the Flask application."""
    app = Flask(__name__)
    app.config["SECRET_KEY"] = os.getenv("SECRET_KEY", "dev-secret-key-change-in-prod")
    app.config["CSRF_ENABLED"] = True

    if test_config:
        app.config.update(test_config)

    init_db(app.config)

    def _get_csrf_token():
        if "csrf_token" not in session:
            session["csrf_token"] = secrets.token_hex(16)
        return session["csrf_token"]

    @app.context_processor
    def inject_globals():
        """Make user session info, cart count, and CSRF token available to all templates."""
        cart_count = 0
        user_id = session.get("user_id")
        if user_id:
            with get_db(app.config) as db:
                row = db.fetch_one(
                    "SELECT COALESCE(SUM(quantity), 0) AS total_qty FROM cart_items WHERE user_id = %s",
                    (user_id,),
                )
                cart_count = int(row["total_qty"]) if row else 0
        return {
            "current_user": {
                "id": session.get("user_id"),
                "name": session.get("user_name"),
                "email": session.get("user_email"),
                "role": session.get("user_role"),
            }
            if user_id
            else None,
            "cart_count": cart_count,
            "csrf_token": _get_csrf_token,
            "db_backend": get_backend(app.config),
        }

    @app.before_request
    def verify_csrf():
        """Validate anti-CSRF token on mutating requests."""
        if not app.config.get("CSRF_ENABLED", True):
            return
        if request.method in ("POST", "PUT", "DELETE"):
            expected = session.get("csrf_token")
            supplied = request.form.get("csrf_token") or request.headers.get("X-CSRF-Token")
            if not expected or not supplied or not secrets.compare_digest(expected, supplied):
                abort(400, description="Invalid or missing CSRF token.")

    def login_required(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            if not session.get("user_id"):
                flash("Please sign in to continue.", "warning")
                return redirect(url_for("login"))
            return view(*args, **kwargs)

        return wrapped

    def admin_required(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            if not session.get("user_id"):
                flash("Please sign in as admin to access the dashboard.", "warning")
                return redirect(url_for("login"))
            if session.get("user_role") != "admin":
                flash("Admin access required.", "danger")
                return redirect(url_for("index"))
            return view(*args, **kwargs)

        return wrapped

    def _is_json_request():
        return (
            request.headers.get("X-Requested-With") == "fetch"
            or request.accept_mimetypes.best == "application/json"
        )

    @app.route("/health")
    def health():
        """Health check endpoint for Docker, Render, and CI verification."""
        with get_db(app.config) as db:
            row = db.fetch_one("SELECT COUNT(*) AS cnt FROM products")
            product_count = int(row["cnt"]) if row else 0
        return jsonify(
            {
                "status": "healthy",
                "app": "FreshBasket",
                "database": get_backend(app.config),
                "products_count": product_count,
            }
        )

    @app.route("/")
    def index():
        """Home storefront with category filtering and search."""
        query = request.args.get("q", "").strip()
        selected_category = request.args.get("category", "All").strip()

        sql = "SELECT * FROM products WHERE 1=1"
        params = []

        if selected_category and selected_category != "All":
            sql += " AND category = %s"
            params.append(selected_category)

        if query:
            sql += " AND (LOWER(name) LIKE %s OR LOWER(description) LIKE %s)"
            like_term = f"%{query.lower()}%"
            params.extend([like_term, like_term])

        sql += " ORDER BY id ASC"

        with get_db(app.config) as db:
            products = db.fetch_all(sql, tuple(params))

        return render_template(
            "index.html",
            products=products,
            categories=CATEGORIES,
            selected_category=selected_category,
            search_query=query,
        )

    @app.route("/register", methods=["GET", "POST"])
    def register():
        """Customer registration."""
        if session.get("user_id"):
            return redirect(url_for("index"))

        if request.method == "POST":
            full_name = request.form.get("full_name", "").strip()
            email = request.form.get("email", "").strip().lower()
            password = request.form.get("password", "")
            address = request.form.get("address", "").strip()
            phone = request.form.get("phone", "").strip()

            if not full_name or not email or len(password) < 6 or not address:
                flash("Please fill all required fields (password min 6 characters).", "danger")
                return render_template("register.html"), 400

            with get_db(app.config) as db:
                existing = db.fetch_one("SELECT id FROM users WHERE email = %s", (email,))
                if existing:
                    flash("An account with this email already exists.", "warning")
                    return render_template("register.html"), 409

                user_id = db.execute(
                    """
                    INSERT INTO users (full_name, email, password_hash, role, address, phone)
                    VALUES (%s, %s, %s, 'customer', %s, %s)
                    """,
                    (full_name, email, generate_password_hash(password), address, phone),
                )

            session["user_id"] = user_id
            session["user_name"] = full_name
            session["user_email"] = email
            session["user_role"] = "customer"
            flash("Welcome to FreshBasket! Your account is ready.", "success")
            return redirect(url_for("index"))

        return render_template("register.html")

    @app.route("/login", methods=["GET", "POST"])
    def login():
        """User login for both customers and admin."""
        if session.get("user_id"):
            return redirect(url_for("index"))

        if request.method == "POST":
            email = request.form.get("email", "").strip().lower()
            password = request.form.get("password", "")

            with get_db(app.config) as db:
                user = db.fetch_one("SELECT * FROM users WHERE email = %s", (email,))

            if not user or not check_password_hash(user["password_hash"], password):
                flash("Invalid email or password.", "danger")
                return render_template("login.html"), 401

            session["user_id"] = user["id"]
            session["user_name"] = user["full_name"]
            session["user_email"] = user["email"]
            session["user_role"] = user["role"]
            flash(f"Signed in as {user['full_name']}.", "success")

            if user["role"] == "admin":
                return redirect(url_for("admin_dashboard"))
            return redirect(url_for("index"))

        return render_template("login.html")

    @app.route("/logout", methods=["POST"])
    def logout():
        """Clear current user session."""
        session.clear()
        flash("You have been signed out.", "info")
        return redirect(url_for("index"))

    @app.route("/cart")
    @login_required
    def cart():
        """Display shopping cart and checkout form."""
        user_id = session["user_id"]
        with get_db(app.config) as db:
            items = db.fetch_all(
                """
                SELECT c.id AS cart_item_id, c.quantity, p.id AS product_id, p.name,
                       p.category, p.price, p.unit, p.stock, p.image_url
                FROM cart_items c
                JOIN products p ON p.id = c.product_id
                WHERE c.user_id = %s
                ORDER BY c.id ASC
                """,
                (user_id,),
            )
            user = db.fetch_one("SELECT address, phone FROM users WHERE id = %s", (user_id,))

        subtotal = sum(float(item["price"]) * item["quantity"] for item in items)
        delivery_fee = 0.0 if subtotal == 0 or subtotal >= 499 else 30.0
        grand_total = subtotal + delivery_fee

        return render_template(
            "cart.html",
            items=items,
            subtotal=subtotal,
            delivery_fee=delivery_fee,
            grand_total=grand_total,
            default_address=(user or {}).get("address", ""),
        )

    @app.route("/cart/add", methods=["POST"])
    def add_to_cart():
        """Add a grocery item to the user's cart."""
        if not session.get("user_id"):
            if _is_json_request():
                return jsonify(
                    {
                        "ok": False,
                        "redirect": url_for("login"),
                        "message": "Please sign in to add items.",
                    }
                ), 401
            flash("Please sign in to add items to your cart.", "warning")
            return redirect(url_for("login"))

        product_id = request.form.get("product_id", type=int)
        qty = request.form.get("quantity", default=1, type=int)
        if not product_id or qty < 1:
            if _is_json_request():
                return jsonify({"ok": False, "message": "Invalid product or quantity."}), 400
            flash("Invalid product or quantity.", "danger")
            return redirect(url_for("index"))

        user_id = session["user_id"]
        with get_db(app.config) as db:
            product = db.fetch_one("SELECT id, name, stock FROM products WHERE id = %s", (product_id,))
            if not product:
                if _is_json_request():
                    return jsonify({"ok": False, "message": "Product not found."}), 404
                flash("Product not found.", "danger")
                return redirect(url_for("index"))

            existing = db.fetch_one(
                "SELECT id, quantity FROM cart_items WHERE user_id = %s AND product_id = %s",
                (user_id, product_id),
            )
            new_qty = (existing["quantity"] if existing else 0) + qty
            if new_qty > product["stock"]:
                msg = f"Only {product['stock']} unit(s) of {product['name']} available in stock."
                if _is_json_request():
                    return jsonify({"ok": False, "message": msg}), 400
                flash(msg, "warning")
                return redirect(request.referrer or url_for("index"))

            if existing:
                db.execute("UPDATE cart_items SET quantity = %s WHERE id = %s", (new_qty, existing["id"]))
            else:
                db.execute(
                    "INSERT INTO cart_items (user_id, product_id, quantity) VALUES (%s, %s, %s)",
                    (user_id, product_id, qty),
                )

            count_row = db.fetch_one(
                "SELECT COALESCE(SUM(quantity), 0) AS total_qty FROM cart_items WHERE user_id = %s",
                (user_id,),
            )
            cart_count = int(count_row["total_qty"]) if count_row else 0

        if _is_json_request():
            return jsonify(
                {
                    "ok": True,
                    "message": f"Added {product['name']} to your basket.",
                    "cart_count": cart_count,
                }
            )

        flash(f"Added {product['name']} to your basket.", "success")
        return redirect(request.referrer or url_for("index"))

    @app.route("/cart/update", methods=["POST"])
    @login_required
    def update_cart():
        """Update item quantity or remove when set to 0."""
        cart_item_id = request.form.get("cart_item_id", type=int)
        quantity = request.form.get("quantity", type=int)
        user_id = session["user_id"]

        with get_db(app.config) as db:
            item = db.fetch_one(
                """
                SELECT c.id, p.name, p.stock
                FROM cart_items c
                JOIN products p ON p.id = c.product_id
                WHERE c.id = %s AND c.user_id = %s
                """,
                (cart_item_id, user_id),
            )
            if not item:
                flash("Cart item not found.", "danger")
                return redirect(url_for("cart"))

            if quantity is None or quantity <= 0:
                db.execute("DELETE FROM cart_items WHERE id = %s AND user_id = %s", (cart_item_id, user_id))
                flash(f"Removed {item['name']} from cart.", "info")
            elif quantity > item["stock"]:
                flash(f"Only {item['stock']} unit(s) of {item['name']} available.", "warning")
            else:
                db.execute("UPDATE cart_items SET quantity = %s WHERE id = %s", (quantity, cart_item_id))
                flash(f"Updated {item['name']} quantity to {quantity}.", "success")

        return redirect(url_for("cart"))

    @app.route("/cart/remove", methods=["POST"])
    @login_required
    def remove_from_cart():
        """Remove an item from the cart."""
        cart_item_id = request.form.get("cart_item_id", type=int)
        with get_db(app.config) as db:
            db.execute(
                "DELETE FROM cart_items WHERE id = %s AND user_id = %s",
                (cart_item_id, session["user_id"]),
            )
        flash("Item removed from basket.", "info")
        return redirect(url_for("cart"))

    @app.route("/checkout", methods=["POST"])
    @login_required
    def checkout():
        """Place order, decrement product stock, and clear cart."""
        delivery_address = request.form.get("delivery_address", "").strip()
        payment_method = request.form.get("payment_method", "Cash on Delivery").strip()
        user_id = session["user_id"]

        if not delivery_address:
            flash("Delivery address is required to place an order.", "danger")
            return redirect(url_for("cart"))

        with get_db(app.config) as db:
            items = db.fetch_all(
                """
                SELECT c.product_id, c.quantity, p.name, p.price, p.stock
                FROM cart_items c
                JOIN products p ON p.id = c.product_id
                WHERE c.user_id = %s
                """,
                (user_id,),
            )
            if not items:
                flash("Your basket is empty.", "warning")
                return redirect(url_for("index"))

            for item in items:
                if item["quantity"] > item["stock"]:
                    flash(
                        f"Insufficient stock for {item['name']} (available: {item['stock']}).",
                        "danger",
                    )
                    return redirect(url_for("cart"))

            subtotal = sum(float(item["price"]) * item["quantity"] for item in items)
            delivery_fee = 0.0 if subtotal >= 499 else 30.0
            total_amount = round(subtotal + delivery_fee, 2)

            order_id = db.execute(
                """
                INSERT INTO orders (user_id, total_amount, delivery_address, payment_method, status)
                VALUES (%s, %s, %s, %s, 'Pending')
                """,
                (user_id, total_amount, delivery_address, payment_method),
            )

            for item in items:
                db.execute(
                    """
                    INSERT INTO order_items (order_id, product_id, product_name, quantity, unit_price)
                    VALUES (%s, %s, %s, %s, %s)
                    """,
                    (order_id, item["product_id"], item["name"], item["quantity"], item["price"]),
                )
                db.execute(
                    "UPDATE products SET stock = stock - %s WHERE id = %s",
                    (item["quantity"], item["product_id"]),
                )

            db.execute("DELETE FROM cart_items WHERE user_id = %s", (user_id,))

        flash(f"Order #{order_id} placed successfully! Total: ₹{total_amount:.2f}", "success")
        return redirect(url_for("orders"))

    @app.route("/orders")
    @login_required
    def orders():
        """List orders placed by the signed-in user."""
        user_id = session["user_id"]
        with get_db(app.config) as db:
            user_orders = db.fetch_all(
                "SELECT * FROM orders WHERE user_id = %s ORDER BY id DESC",
                (user_id,),
            )
            for order in user_orders:
                order["items"] = db.fetch_all(
                    "SELECT * FROM order_items WHERE order_id = %s",
                    (order["id"],),
                )
        return render_template("orders.html", orders=user_orders)

    @app.route("/admin")
    @admin_required
    def admin_dashboard():
        """Admin dashboard for inventory and order management."""
        with get_db(app.config) as db:
            products = db.fetch_all("SELECT * FROM products ORDER BY id DESC")
            all_orders = db.fetch_all(
                """
                SELECT o.*, u.full_name AS customer_name, u.email AS customer_email
                FROM orders o
                JOIN users u ON u.id = o.user_id
                ORDER BY o.id DESC
                """
            )
            for order in all_orders:
                order["items"] = db.fetch_all(
                    "SELECT * FROM order_items WHERE order_id = %s",
                    (order["id"],),
                )

        stats = {
            "total_products": len(products),
            "low_stock": sum(1 for p in products if p["stock"] <= 10),
            "total_orders": len(all_orders),
            "total_revenue": sum(
                float(o["total_amount"]) for o in all_orders if o["status"] != "Cancelled"
            ),
        }
        return render_template(
            "admin.html",
            products=products,
            orders=all_orders,
            stats=stats,
            categories=[c for c in CATEGORIES if c != "All"],
            statuses=ORDER_STATUSES,
        )

    @app.route("/admin/products/add", methods=["POST"])
    @admin_required
    def admin_add_product():
        """Add a new grocery product."""
        name = request.form.get("name", "").strip()
        category = request.form.get("category", "Staples").strip()
        price = request.form.get("price", type=float)
        unit = request.form.get("unit", "1 unit").strip()
        stock = request.form.get("stock", default=0, type=int)
        image_url = request.form.get("image_url", "/static/images/products/rice.svg").strip()
        description = request.form.get("description", "").strip()

        if not name or price is None or price <= 0 or stock < 0 or not description:
            flash("Please provide valid product details.", "danger")
            return redirect(url_for("admin_dashboard"))

        with get_db(app.config) as db:
            db.execute(
                """
                INSERT INTO products (name, category, price, unit, stock, image_url, description)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                """,
                (name, category, price, unit, stock, image_url, description),
            )
        flash(f"Product '{name}' added.", "success")
        return redirect(url_for("admin_dashboard"))

    @app.route("/admin/products/<int:product_id>/update", methods=["POST"])
    @admin_required
    def admin_update_product(product_id):
        """Update product price and stock."""
        price = request.form.get("price", type=float)
        stock = request.form.get("stock", type=int)
        if price is None or price <= 0 or stock is None or stock < 0:
            flash("Price must be positive and stock cannot be negative.", "danger")
            return redirect(url_for("admin_dashboard"))

        with get_db(app.config) as db:
            db.execute(
                "UPDATE products SET price = %s, stock = %s WHERE id = %s",
                (price, stock, product_id),
            )
        flash("Product updated.", "success")
        return redirect(url_for("admin_dashboard"))

    @app.route("/admin/products/<int:product_id>/delete", methods=["POST"])
    @admin_required
    def admin_delete_product(product_id):
        """Delete a grocery product."""
        with get_db(app.config) as db:
            db.execute("DELETE FROM products WHERE id = %s", (product_id,))
        flash("Product removed from catalog.", "info")
        return redirect(url_for("admin_dashboard"))

    @app.route("/admin/orders/<int:order_id>/status", methods=["POST"])
    @admin_required
    def admin_update_order_status(order_id):
        """Update order delivery status."""
        new_status = request.form.get("status", "").strip()
        if new_status not in ORDER_STATUSES:
            flash("Invalid order status.", "danger")
            return redirect(url_for("admin_dashboard"))

        with get_db(app.config) as db:
            db.execute("UPDATE orders SET status = %s WHERE id = %s", (new_status, order_id))
        flash(f"Order #{order_id} marked as '{new_status}'.", "success")
        return redirect(url_for("admin_dashboard"))

    return app


app = create_app()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", "5000")), debug=True)
