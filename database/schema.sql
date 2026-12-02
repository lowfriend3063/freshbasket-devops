-- FreshBasket: Online Grocery Shopping System
-- MySQL 8.0 Schema and Seed Data

CREATE DATABASE IF NOT EXISTS grocery_db;
USE grocery_db;

CREATE TABLE IF NOT EXISTS users (
    id INT AUTO_INCREMENT PRIMARY KEY,
    full_name VARCHAR(100) NOT NULL,
    email VARCHAR(120) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    role ENUM('customer', 'admin') NOT NULL DEFAULT 'customer',
    address TEXT,
    phone VARCHAR(20),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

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
);

CREATE TABLE IF NOT EXISTS cart_items (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    product_id INT NOT NULL,
    quantity INT NOT NULL DEFAULT 1,
    UNIQUE KEY unique_user_product (user_id, product_id),
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS orders (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    total_amount DECIMAL(10, 2) NOT NULL,
    delivery_address TEXT NOT NULL,
    payment_method VARCHAR(40) NOT NULL DEFAULT 'Cash on Delivery',
    status ENUM('Pending', 'Confirmed', 'Out for Delivery', 'Delivered', 'Cancelled') NOT NULL DEFAULT 'Pending',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS order_items (
    id INT AUTO_INCREMENT PRIMARY KEY,
    order_id INT NOT NULL,
    product_id INT NOT NULL,
    product_name VARCHAR(120) NOT NULL,
    quantity INT NOT NULL,
    unit_price DECIMAL(10, 2) NOT NULL,
    FOREIGN KEY (order_id) REFERENCES orders(id) ON DELETE CASCADE,
    FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE CASCADE
);

-- Seed grocery products (idempotent insert)
INSERT INTO products (id, name, category, price, unit, stock, image_url, description) VALUES
(1, 'Fresh Red Apples', 'Fruits', 140.00, '1 kg', 45, '/static/images/products/apples.svg', 'Crisp, naturally sweet farm-fresh apples.'),
(2, 'Organic Bananas', 'Fruits', 55.00, '1 dozen', 60, '/static/images/products/bananas.svg', 'Ripe yellow bananas rich in potassium.'),
(3, 'Farm Tomatoes', 'Vegetables', 40.00, '1 kg', 80, '/static/images/products/tomatoes.svg', 'Juicy vine-ripened red tomatoes for daily cooking.'),
(4, 'Fresh Baby Spinach', 'Vegetables', 35.00, '250 g', 35, '/static/images/products/spinach.svg', 'Washed green spinach leaves packed with iron.'),
(5, 'Full Cream Milk', 'Dairy', 64.00, '1 litre', 50, '/static/images/products/milk.svg', 'Pasteurized farm milk for tea, coffee, and breakfast.'),
(6, 'Fresh Malai Paneer', 'Dairy', 95.00, '200 g', 30, '/static/images/products/paneer.svg', 'Soft cottage cheese cubes made from pure milk.'),
(7, 'Farm Brown Eggs', 'Dairy', 85.00, '6 pcs', 40, '/static/images/products/eggs.svg', 'Protein-rich cage-free brown eggs.'),
(8, 'Whole Wheat Bread', 'Bakery', 48.00, '400 g', 28, '/static/images/products/bread.svg', 'Soft freshly baked 100% whole wheat sandwich loaf.'),
(9, 'Basmati Rice', 'Staples', 135.00, '1 kg', 55, '/static/images/products/rice.svg', 'Long-grain aromatic aged basmati rice.'),
(10, 'Rolled Oats', 'Staples', 160.00, '500 g', 25, '/static/images/products/oats.svg', 'High-fiber wholegrain oats for quick healthy meals.'),
(11, 'Extra Virgin Olive Oil', 'Staples', 490.00, '500 ml', 18, '/static/images/products/olive_oil.svg', 'Cold-pressed olive oil for cooking and salads.'),
(12, 'Filter Coffee Powder', 'Beverages', 220.00, '250 g', 22, '/static/images/products/coffee.svg', 'Rich South Indian roasted coffee blend.')
ON DUPLICATE KEY UPDATE
    name = VALUES(name),
    category = VALUES(category),
    price = VALUES(price),
    unit = VALUES(unit);
