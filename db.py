"""Database connection and initialization helpers for FreshBasket.

Supports MySQL (primary, used in Docker and production) and SQLite
(optional lightweight fallback for quick local demos and automated tests).
"""

import os
import sqlite3
import time
from contextlib import contextmanager

import pymysql
from pymysql.cursors import DictCursor
from werkzeug.security import generate_password_hash


SEED_PRODUCTS = [
    (
        "Fresh Red Apples",
        "Fruits",
        140.00,
        "1 kg",
        45,
        "/static/images/products/apples.svg",
        "Crisp, naturally sweet farm-fresh apples.",
    ),
    (
        "Organic Bananas",
        "Fruits",
        55.00,
        "1 dozen",
        60,
        "/static/images/products/bananas.svg",
        "Ripe yellow bananas rich in potassium.",
    ),
    (
        "Farm Tomatoes",
        "Vegetables",
        40.00,
        "1 kg",
        80,
        "/static/images/products/tomatoes.svg",
        "Juicy vine-ripened red tomatoes for daily cooking.",
    ),
    (
        "Fresh Baby Spinach",
        "Vegetables",
        35.00,
        "250 g",
        35,
        "/static/images/products/spinach.svg",
        "Washed green spinach leaves packed with iron.",
    ),
    (
        "Full Cream Milk",
        "Dairy",
        64.00,
        "1 litre",
        50,
        "/static/images/products/milk.svg",
        "Pasteurized farm milk for tea, coffee, and breakfast.",
    ),
    (
        "Fresh Malai Paneer",
        "Dairy",
        95.00,
        "200 g",
        30,
        "/static/images/products/paneer.svg",
        "Soft cottage cheese cubes made from pure milk.",
    ),
    (
        "Farm Brown Eggs",
        "Dairy",
        85.00,
        "6 pcs",
        40,
        "/static/images/products/eggs.svg",
        "Protein-rich cage-free brown eggs.",
    ),
    (
        "Whole Wheat Bread",
        "Bakery",
        48.00,
        "400 g",
        28,
        "/static/images/products/bread.svg",
        "Soft freshly baked 100% whole wheat sandwich loaf.",
    ),
    (
        "Basmati Rice",
        "Staples",
        135.00,
        "1 kg",
        55,
        "/static/images/products/rice.svg",
        "Long-grain aromatic aged basmati rice.",
    ),
    (
        "Rolled Oats",
        "Staples",
        160.00,
        "500 g",
        25,
        "/static/images/products/oats.svg",
        "High-fiber wholegrain oats for quick healthy meals.",
    ),
    (
        "Extra Virgin Olive Oil",
        "Staples",
        490.00,
        "500 ml",
        18,
        "/static/images/products/olive_oil.svg",
        "Cold-pressed olive oil for cooking and salads.",
    ),
    (
        "Filter Coffee Powder",
        "Beverages",
        220.00,
        "250 g",
        22,
        "/static/images/products/coffee.svg",
        "Rich South Indian roasted coffee blend.",
    ),
]


def get_backend(config=None):
    """Return active database backend ('mysql' or 'sqlite')."""
    if config and config.get("DB_BACKEND"):
        return config["DB_BACKEND"].lower()
    env_backend = os.getenv("DB_BACKEND", "").strip().lower()
    if env_backend in ("mysql", "sqlite"):
        return env_backend
    # Default to mysql if MYSQL_HOST is explicitly provided, else sqlite for zero-setup run
    return "mysql" if os.getenv("MYSQL_HOST") else "sqlite"


def _connect(config=None):
    """Create a raw database connection based on configuration."""
    backend = get_backend(config)
    if backend == "mysql":
        return pymysql.connect(
            host=(config or {}).get("MYSQL_HOST") or os.getenv("MYSQL_HOST", "localhost"),
            port=int((config or {}).get("MYSQL_PORT") or os.getenv("MYSQL_PORT", "3306")),
            user=(config or {}).get("MYSQL_USER") or os.getenv("MYSQL_USER", "grocery_user"),
            password=(config or {}).get("MYSQL_PASSWORD") or os.getenv("MYSQL_PASSWORD", "grocery_pass"),
            database=(config or {}).get("MYSQL_DATABASE") or os.getenv("MYSQL_DATABASE", "grocery_db"),
            cursorclass=DictCursor,
            autocommit=False,
        )

    db_path = (config or {}).get("SQLITE_PATH") or os.getenv("SQLITE_PATH", "grocery.db")
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def _adapt_query(sql, backend):
    """Adapt %s placeholders to ? when running against SQLite."""
    if backend == "sqlite":
        return sql.replace("%s", "?")
    return sql


class DBWrapper:
    """Thin wrapper giving uniform query methods across MySQL and SQLite."""

    def __init__(self, conn, backend):
        self.conn = conn
        self.backend = backend

    def fetch_all(self, sql, params=()):
        cur = self.conn.cursor()
        cur.execute(_adapt_query(sql, self.backend), params)
        rows = cur.fetchall()
        cur.close()
        return [dict(r) for r in rows]

    def fetch_one(self, sql, params=()):
        cur = self.conn.cursor()
        cur.execute(_adapt_query(sql, self.backend), params)
        row = cur.fetchone()
        cur.close()
        return dict(row) if row else None

    def execute(self, sql, params=()):
        cur = self.conn.cursor()
        cur.execute(_adapt_query(sql, self.backend), params)
        last_id = cur.lastrowid
        cur.close()
        return last_id

    def commit(self):
        self.conn.commit()

    def rollback(self):
        self.conn.rollback()


@contextmanager
def get_db(config=None):
    """Context manager yielding a DBWrapper with automatic commit/rollback."""
    backend = get_backend(config)
    conn = _connect(config)
    db = DBWrapper(conn, backend)
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        conn.close()


def _create_sqlite_tables(db):
    """Create schema in SQLite when running in local fallback or test mode."""
    statements = [
        """
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            full_name TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'customer',
            address TEXT,
            phone TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS products (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            category TEXT NOT NULL,
            price REAL NOT NULL,
            unit TEXT NOT NULL DEFAULT '1 unit',
            stock INTEGER NOT NULL DEFAULT 0,
            image_url TEXT NOT NULL,
            description TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS cart_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            product_id INTEGER NOT NULL,
            quantity INTEGER NOT NULL DEFAULT 1,
            UNIQUE (user_id, product_id),
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
            FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE CASCADE
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            total_amount REAL NOT NULL,
            delivery_address TEXT NOT NULL,
            payment_method TEXT NOT NULL DEFAULT 'Cash on Delivery',
            status TEXT NOT NULL DEFAULT 'Pending',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS order_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            order_id INTEGER NOT NULL,
            product_id INTEGER NOT NULL,
            product_name TEXT NOT NULL,
            quantity INTEGER NOT NULL,
            unit_price REAL NOT NULL,
            FOREIGN KEY (order_id) REFERENCES orders(id) ON DELETE CASCADE,
            FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE CASCADE
        )
        """,
    ]
    for stmt in statements:
        db.execute(stmt)


def _create_mysql_tables(db):
    """Create schema in MySQL if not already initialized via schema.sql."""
    statements = [
        """
        CREATE TABLE IF NOT EXISTS users (
            id INT AUTO_INCREMENT PRIMARY KEY,
            full_name VARCHAR(100) NOT NULL,
            email VARCHAR(120) NOT NULL UNIQUE,
            password_hash VARCHAR(255) NOT NULL,
            role ENUM('customer', 'admin') NOT NULL DEFAULT 'customer',
            address TEXT,
            phone VARCHAR(20),
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS products (
            id INT AUTO_INCREMENT PRIMARY KEY,
            name VARCHAR(120) NOT NULL,
            category VARCHAR(60) NOT NULL,
            price DECIMAL(10, 2) NOT NULL,
            unit VARCHAR(30) NOT NULL DEFAULT '1 unit',
            stock INT NOT NULL DEFAULT 0,
            image_url VARCHAR(255) NOT NULL,
            description VARCHAR(255) NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS cart_items (
            id INT AUTO_INCREMENT PRIMARY KEY,
            user_id INT NOT NULL,
            product_id INT NOT NULL,
            quantity INT NOT NULL DEFAULT 1,
            UNIQUE KEY unique_user_product (user_id, product_id),
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
            FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE CASCADE
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS orders (
            id INT AUTO_INCREMENT PRIMARY KEY,
            user_id INT NOT NULL,
            total_amount DECIMAL(10, 2) NOT NULL,
            delivery_address TEXT NOT NULL,
            payment_method VARCHAR(40) NOT NULL DEFAULT 'Cash on Delivery',
            status ENUM('Pending', 'Confirmed', 'Out for Delivery', 'Delivered', 'Cancelled')
                NOT NULL DEFAULT 'Pending',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS order_items (
            id INT AUTO_INCREMENT PRIMARY KEY,
            order_id INT NOT NULL,
            product_id INT NOT NULL,
            product_name VARCHAR(120) NOT NULL,
            quantity INT NOT NULL,
            unit_price DECIMAL(10, 2) NOT NULL,
            FOREIGN KEY (order_id) REFERENCES orders(id) ON DELETE CASCADE,
            FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE CASCADE
        )
        """,
    ]
    for stmt in statements:
        db.execute(stmt)


def _seed_defaults(db):
    """Seed sample grocery items and demo accounts if tables are empty."""
    product_count = db.fetch_one("SELECT COUNT(*) AS cnt FROM products")["cnt"]
    if product_count == 0:
        for item in SEED_PRODUCTS:
            db.execute(
                """
                INSERT INTO products (name, category, price, unit, stock, image_url, description)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                """,
                item,
            )

    demo_accounts = [
        (
            "Store Admin",
            "admin@freshbasket.com",
            generate_password_hash("Admin@123"),
            "admin",
            "SNPSU Campus Store, Bengaluru",
            "9876543210",
        ),
        (
            "Aarav Sharma",
            "student@snpsu.edu",
            generate_password_hash("Student@123"),
            "customer",
            "Block B, Hostel 2, SNPSU Campus",
            "9123456780",
        ),
    ]
    for full_name, email, pw_hash, role, address, phone in demo_accounts:
        existing = db.fetch_one("SELECT id FROM users WHERE email = %s", (email,))
        if not existing:
            db.execute(
                """
                INSERT INTO users (full_name, email, password_hash, role, address, phone)
                VALUES (%s, %s, %s, %s, %s, %s)
                """,
                (full_name, email, pw_hash, role, address, phone),
            )


def init_db(config=None, retries=10, delay=2):
    """Initialize database tables and seed starter data, retrying for MySQL startup."""
    backend = get_backend(config)
    last_error = None

    for attempt in range(1, retries + 1):
        try:
            with get_db(config) as db:
                if backend == "mysql":
                    _create_mysql_tables(db)
                else:
                    _create_sqlite_tables(db)
                _seed_defaults(db)
            return
        except Exception as exc:
            last_error = exc
            if backend == "sqlite" or attempt == retries:
                raise
            time.sleep(delay)

    if last_error:
        raise last_error
